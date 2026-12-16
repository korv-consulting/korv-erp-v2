from odoo import api, fields, models, _, Command
from odoo.exceptions import AccessError, UserError, ValidationError
from ..models.purchase import CATEGORIES


class CollectivePurchase(models.TransientModel):
    _name = 'korv.mad.collective.purchase'
    _description = 'Préparation collective des achats MAD'
    _check_company_auto = True

    company_id = fields.Many2one('res.company', required=True, default=lambda s: s.env.company, string='Société')
    currency_id = fields.Many2one(related='company_id.currency_id')
    partner_id = fields.Many2one('res.partner', required=True, check_company=True, string='Client', domain="[('is_company','=',True)]")
    supplier_id = fields.Many2one('res.partner', required=True, check_company=True, string='Fournisseur')
    product_id = fields.Many2one('product.product', required=True, check_company=True, string='Article acheté', domain="[('purchase_ok','=',True)]")
    category = fields.Selection(CATEGORIES, required=True, default='health', string='Nature')
    treatment = fields.Selection([('included','Inclus dans coût / tarif'),('separate','À refacturer séparément'),('internal','Charge interne')], required=True, default='included', string='Traitement contractuel')
    all_active = fields.Boolean('Toutes les affectations actives du client', default=True)
    assignment_ids = fields.Many2many('korv.assignment', string='Affectations à inclure', check_company=True)
    quantity = fields.Float('Quantité par affectation', required=True, default=1)
    unit_price = fields.Monetary('Prix unitaire HT (devise société)', required=True)
    start_date = fields.Date('Date prévue', required=True, default=fields.Date.context_today)
    expiry_date = fields.Date('Échéance prévue')
    renewal_months=fields.Selection([('1','Mensuel'),('12','Annuel')],string='Renouvellement')
    auto_prepare_renewal=fields.Boolean('Préparation automatique du prochain renouvellement',default=False)
    generated_order_id=fields.Many2one('purchase.order',readonly=True,copy=False)
    renewal_of_id=fields.Many2one('korv.mad.requirement',string='Fiche à renouveler',check_company=True,readonly=True)
    make_requirements = fields.Boolean('Préparer les fiches de suivi liées (à prévoir)', default=True)
    count = fields.Integer('Affectations retenues', compute='_compute_preview')
    amount = fields.Monetary('Total indicatif HT', compute='_compute_preview')

    def _active_domain(self):
        self.ensure_one()
        return [('company_id','=',self.company_id.id),('partner_id','=',self.partner_id.id),('state','=','in_progress'),('active','=',True),('date_start','<=',self.start_date), '|',('date_end','=',False),('date_end','>=',self.start_date)]

    def _eligible(self):
        self.ensure_one()
        if not (self.company_id and self.partner_id and self.start_date):
            return self.env['korv.assignment']
        found = self.env['korv.assignment'].search(self._active_domain())
        return found if self.all_active else (found & self.assignment_ids)

    @api.depends('company_id','partner_id','start_date','all_active','assignment_ids','quantity','unit_price')
    def _compute_preview(self):
        for r in self:
            r.count = len(r._eligible()) if r.env['korv.assignment'].check_access_rights('read', raise_exception=False) else 0
            r.amount = r.count * r.quantity * r.unit_price

    @api.onchange('company_id','partner_id','start_date')
    def _onchange_scope(self):
        self.assignment_ids = [Command.clear()]

    def action_generate(self):
        self.ensure_one()
        self.check_access_rights('read'); self.check_access_rule('read')
        if not self.env.user.has_group('purchase.group_purchase_user') or self.company_id not in self.env.companies:
            raise AccessError(_('Profil Achats et société autorisée requis.'))
        self.env.cr.execute('SELECT id FROM korv_mad_collective_purchase WHERE id=%s FOR UPDATE',[self.id]);self.invalidate_recordset()
        if self.generated_order_id:
            self.generated_order_id.check_access_rule('read')
            return {'type':'ir.actions.act_window','res_model':'purchase.order','res_id':self.generated_order_id.id,'view_mode':'form'}
        if self.quantity <= 0 or self.unit_price < 0 or not self.product_id.purchase_ok:
            raise ValidationError(_('Quantité positive, prix non négatif et article achetable requis.'))
        if self.auto_prepare_renewal and (not self.expiry_date or not self.renewal_months or not self.make_requirements):
            raise ValidationError(_('Échéance, fréquence et fiche de suivi nécessaires au renouvellement automatique.'))
        if self.expiry_date and self.expiry_date < self.start_date:
            raise ValidationError(_('Échéance antérieure à la date prévue.'))
        assignments = self._eligible()
        if not assignments or (not self.all_active and assignments != self.assignment_ids):
            raise UserError(_('Sélectionnez des affectations actives pour ce client et cette date.'))
        if len(assignments.mapped('employee_id')) != len(assignments):
            raise UserError(_('Un MAD a plusieurs affectations actives. Sélectionnez une seule affectation par bénéficiaire.'))
        source=self.renewal_of_id
        if source:
            source.check_access_rule('write')
            self.env.cr.execute('SELECT id FROM korv_mad_requirement WHERE id=%s FOR UPDATE',[source.id]);source.invalidate_recordset()
            if source.renewal_order_id or source.assignment_id!=assignments or source.company_id!=self.company_id or source.category!=self.category or not self.make_requirements:
                raise UserError(_('Renouvellement déjà préparé ou incohérent.'))
        # Un devis fournisseur natif, une ligne par bénéficiaire. Pas de confirmation ni paiement automatique.
        company = self.company_id
        order = self.env['purchase.order'].with_company(company).create({
            'partner_id':self.supplier_id.id, 'company_id':company.id, 'currency_id':company.currency_id.id,
            'order_line':[Command.create({
                'product_id':self.product_id.id,'name':self.product_id.display_name+' — '+m.employee_id.name,
                'product_qty':self.quantity,'product_uom':self.product_id.uom_po_id.id,'price_unit':self.unit_price,
                'date_planned':fields.Datetime.to_datetime(self.start_date),'korv_assignment_id':m.id,
                'korv_mad_category':self.category,'korv_cost_treatment':self.treatment,'korv_coverage_start':self.start_date,'korv_coverage_expiry':self.expiry_date,'korv_renewal_months':self.renewal_months,
            }) for m in assignments],
        })
        if order.currency_id != company.currency_id:
            raise UserError(_('Vérifiez la devise du fournisseur ; utilisez les achats natifs en devise étrangère.'))
        if self.make_requirements:
            self.env['korv.mad.requirement'].with_company(company).create([{
                'name':self.product_id.display_name, 'company_id':company.id, 'assignment_id':line.korv_assignment_id.id,
                'category':self.category,'supplier_id':self.supplier_id.id,'purchase_line_id':line.id,
                'start_date':self.start_date,'expiry_date':self.expiry_date,'quantity':self.quantity,'state':'planned','renewal_months':self.renewal_months,'renewal_of_id':source.id or False,'renewal_responsible_id':self.env.uid,'auto_prepare_renewal':self.auto_prepare_renewal,
            } for line in order.order_line])
        if source:source.write({'renewal_order_id':order.id})
        self.generated_order_id=order.id
        return {'type':'ir.actions.act_window','name':_('Achat collectif à contrôler'),'res_model':'purchase.order','res_id':order.id,'view_mode':'form','views':[(False,'form')]}
