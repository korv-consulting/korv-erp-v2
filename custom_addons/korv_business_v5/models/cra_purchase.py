from odoo import api, fields, models, _
from odoo.exceptions import AccessError, UserError, ValidationError
from .advance import FINANCE_GROUP, require


class CraPurchaseCost(models.Model):
    _name = 'korv.cra.purchase.cost'
    _description = 'Imputation unique de coûts fournisseurs MAD'
    _check_company_auto = True
    _order = 'id desc'

    cra_id = fields.Many2one('korv.timesheet', required=True, ondelete='restrict', check_company=True, string='CRA')
    company_id = fields.Many2one(related='cra_id.company_id', store=True, index=True)
    currency_id = fields.Many2one(related='cra_id.currency_id', store=True)
    assignment_id = fields.Many2one(related='cra_id.assignment_id', store=True)
    employee_id = fields.Many2one(related='cra_id.employee_id', store=True, string='MAD')
    partner_id = fields.Many2one(related='cra_id.partner_id', store=True, string='Client')
    source_line_id = fields.Many2one('account.move.line', required=True, ondelete='restrict', check_company=True, string='Ligne de facture fournisseur')
    purchase_line_id = fields.Many2one('purchase.order.line', readonly=True, ondelete='restrict', check_company=True, string='Achat MAD')
    label = fields.Char('Désignation', readonly=True)
    cost = fields.Monetary('Coût HT imputé', readonly=True)
    treatment = fields.Selection([('included','Inclus dans le tarif'),('separate','À refacturer'),('internal','Charge interne')], readonly=True, string='Traitement')
    invoice_id = fields.Many2one(related='cra_id.invoice_id', string='Facture client')
    confirmation = fields.Boolean('Coût non déjà compris dans le coût unitaire ou les frais du CRA', required=True)
    _sql_constraints = [('unique_supplier_line', 'unique(source_line_id)', 'Cette ligne fournisseur est déjà imputée à un CRA.')]

    @api.model_create_multi
    def create(self, vals_list):
        require(self.env, FINANCE_GROUP)
        cleaned = []
        # Lock parent CRA before checking state; lock vendor document before its line.
        for vals in vals_list:
            if set(vals)-{'cra_id','source_line_id','confirmation'}:
                raise AccessError(_('Les montants et références sont calculés depuis la facture fournisseur.'))
            cra = self.env['korv.timesheet'].browse(vals.get('cra_id')).exists()
            source = self.env['account.move.line'].browse(vals.get('source_line_id')).exists()
            if not cra or not source or not vals.get('confirmation'):
                raise ValidationError(_('Sélectionnez un CRA, une ligne fournisseur et confirmez l’absence de double imputation.'))
            cra.check_access_rights('read'); cra.check_access_rule('read')
            source.check_access_rights('read'); source.check_access_rule('read')
            cra._lock_records()
            self.env.cr.execute('SELECT id FROM account_move WHERE id=%s FOR UPDATE',[source.move_id.id])
            self.env.cr.execute('SELECT id FROM account_move_line WHERE id=%s FOR UPDATE',[source.id])
            source.invalidate_recordset(); source.move_id.invalidate_recordset()
            # Native source is readable to Finance; purchase metadata is consulted internally.
            purchase=source.sudo().purchase_line_id
            if cra.state!='draft' or cra.company_id not in self.env.companies:
                raise UserError(_('L’imputation est réservée aux CRA en brouillon de la société autorisée.'))
            if source.move_id.move_type!='in_invoice' or source.move_id.state!='posted' or source.display_type!='product' or source.price_subtotal<=0:
                raise ValidationError(_('Choisissez une ligne positive d’une facture fournisseur comptabilisée.'))
            if not purchase or purchase.korv_assignment_id!=cra.assignment_id or not purchase.korv_mad_category or not purchase.korv_cost_treatment or purchase.state not in ('purchase','done'):
                raise ValidationError(_('Cette facture doit provenir d’un achat confirmé affecté au même MAD / à la même mission.'))
            if source.company_id!=cra.company_id or source.currency_id!=cra.currency_id or cra.currency_id!=cra.company_id.currency_id:
                raise ValidationError(_('Imputation directe uniquement dans la devise société ; les écarts de change nécessitent une régularisation.'))
            day=source.move_id.invoice_date
            if not day or not cra.period_start<=day<=cra.period_end:
                raise ValidationError(_('La date de facture fournisseur doit appartenir à la période du CRA.'))
            if purchase.korv_cost_treatment=='separate' and cra.assignment_id.sale_order_id.korv_billing_mode!='cra':
                raise ValidationError(_('La refacturation par ce circuit nécessite une commande client en mode CRA.'))
            cleaned.append(dict(vals,purchase_line_id=purchase.id,label=source.name or purchase.product_id.display_name,cost=source.price_subtotal,treatment=purchase.korv_cost_treatment))
        return super().create(cleaned)

    def write(self, vals):
        raise AccessError(_('Imputation figée : retirez-la puis recréez-la en brouillon.'))

    def unlink(self):
        require(self.env, FINANCE_GROUP)
        self.check_access_rights('unlink'); self.check_access_rule('unlink')
        self.cra_id._lock_records()
        if any(r.cra_id.state!='draft' for r in self):
            raise UserError(_('Une imputation d’un CRA soumis, validé ou facturé ne peut pas être retirée. Réouvrez le CRA selon le circuit autorisé.'))
        return super().unlink()


class Cra(models.Model):
    _inherit='korv.timesheet'
    korv_purchase_cost_ids=fields.One2many('korv.cra.purchase.cost','cra_id',copy=False,string='Coûts fournisseurs imputés',groups='korv_business_v5.group_treasury_finance,korv_base.group_korv_manager')
    korv_purchase_cost=fields.Monetary('Achats MAD (coût HT additionnel)',compute='_compute_purchase_cost',store=True,compute_sudo=True,groups='korv_business_v5.group_treasury_finance,korv_base.group_korv_manager')
    korv_purchase_rebill=fields.Monetary('Achats à refacturer HT',compute='_compute_purchase_cost',store=True,compute_sudo=True)

    @api.depends('korv_purchase_cost_ids.cost','korv_purchase_cost_ids.treatment')
    def _compute_purchase_cost(self):
        for r in self:
            items=r.sudo().korv_purchase_cost_ids
            r.korv_purchase_cost=sum(items.mapped('cost'))
            r.korv_purchase_rebill=sum(items.filtered(lambda l:l.treatment=='separate').mapped('cost'))

    @api.depends('quantity','price_unit','cost_unit','extra_amount','korv_purchase_cost','korv_purchase_rebill')
    def _compute_amounts(self):
        for r in self:
            # Explicitly approved additive cost: never fold back into cost_unit or extra_amount.
            rr=r.sudo()
            r.amount_total=r.quantity*r.price_unit+r.extra_amount+rr.korv_purchase_rebill
            r.cost_total=r.quantity*r.cost_unit+rr.korv_purchase_cost
            r.margin=r.amount_total-r.cost_total

    def write(self, vals):
        if {'period_start','period_end','assignment_id'} & set(vals) and any(r.sudo().korv_purchase_cost_ids for r in self):
            raise UserError(_('Retirez les imputations fournisseurs avant de changer la mission ou la période.'))
        return super().write(vals)

    def action_korv_purchase_costs(self):
        self.ensure_one();self.check_access_rights('read');self.check_access_rule('read')
        require(self.env, FINANCE_GROUP)
        return {'type':'ir.actions.act_window','name':_('Imputations fournisseurs MAD'),'res_model':'korv.cra.purchase.cost','view_mode':'tree,form','domain':[('cra_id','=',self.id)],'context':{'default_cra_id':self.id}}

    def action_korv_import_purchase_costs(self):
        self.ensure_one();self.check_access_rights('read');self.check_access_rule('read');require(self.env,FINANCE_GROUP)
        self._lock_records()
        if self.state!='draft':raise UserError(_('Import uniquement dans un CRA en brouillon.'))
        candidates=self.env['account.move.line'].sudo().search([('company_id','=',self.company_id.id),('move_id.move_type','=','in_invoice'),('move_id.state','=','posted'),('move_id.invoice_date','>=',self.period_start),('move_id.invoice_date','<=',self.period_end),('purchase_line_id.korv_assignment_id','=',self.assignment_id.id),('purchase_line_id.korv_mad_category','!=',False),('display_type','=','product'),('price_subtotal','>',0)])
        linked=self.env['korv.cra.purchase.cost'].sudo().search([('source_line_id','in',candidates.ids)]).mapped('source_line_id')
        source=self.env['account.move.line'].search([('id','in',(candidates-linked).ids)])
        if not source:raise UserError(_('Aucune nouvelle ligne fournisseur éligible sur la période.'))
        self.env['korv.cra.purchase.cost'].create([{'cra_id':self.id,'source_line_id':l.id,'confirmation':True} for l in source])
        return self.action_korv_purchase_costs()

    def _prepare_invoice_lines(self):
        self.ensure_one()
        lines=super()._prepare_invoice_lines()
        for cost in self.sudo().korv_purchase_cost_ids.filtered(lambda l:l.treatment=='separate'):
            if cost.source_line_id.move_id.state!='posted':
                raise UserError(_('La facture fournisseur imputée doit rester comptabilisée.'))
            # Use a configured service product and Odoo customer tax / fiscal position.
            product=self.company_id.sudo().korv_rebill_product_id
            if not product or not product.sale_ok or product.detailed_type!='service' or (product.company_id and product.company_id!=self.company_id):
                raise UserError(_('Configurez l’article de refacturation de la société (service vendable).'))
            lines.append((0,0,{'product_id':product.id,'name':_('Frais MAD – %(item)s – %(employee)s – %(period)s',item=cost.label,employee=self.employee_id.name,period=self.period_label),'quantity':1,'price_unit':cost.cost}))
        return lines


class VendorMove(models.Model):
    _inherit='account.move'

    def write(self, vals):
        if {'state','invoice_date','company_id','currency_id','move_type','invoice_line_ids','line_ids'} & set(vals) and self:
            self.flush_recordset()
            self.env.cr.execute('SELECT id FROM account_move WHERE id IN %s ORDER BY id FOR UPDATE',[tuple(self.ids)])
            if self.env['korv.cra.purchase.cost'].sudo().search_count([('source_line_id.move_id','in',self.ids)]):
                raise UserError(_('Facture fournisseur imputée à un CRA. Retirez d’abord l’imputation si le CRA est en brouillon ; sinon utilisez une régularisation contrôlée.'))
        return super().write(vals)


class VendorMoveLine(models.Model):
    _inherit='account.move.line'

    def write(self, vals):
        if {'price_unit','quantity','discount','tax_ids','product_id','currency_id','company_id','purchase_line_id','move_id','balance','amount_currency','name','display_type'} & set(vals) and self:
            self.flush_recordset()
            self.env.cr.execute('SELECT id FROM account_move_line WHERE id IN %s ORDER BY id FOR UPDATE',[tuple(self.ids)])
            if self.env['korv.cra.purchase.cost'].sudo().search_count([('source_line_id','in',self.ids)]):
                raise UserError(_('Ligne fournisseur imputée : corrigez via le circuit de régularisation.'))
        return super().write(vals)
