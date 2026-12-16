from odoo import api, fields, models, _, Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.addons.korv_pilotage.models.business import SERVICES

class QuickDocument(models.TransientModel):
    _name='korv.quick.document'
    _description='Assistant de document commercial KORV'
    _check_company_auto=True
    company_id=fields.Many2one('res.company',required=True,default=lambda s:s.env.company,string='Société')
    currency_id=fields.Many2one(related='company_id.currency_id')
    kind=fields.Selection([('quote','Devis'),('proposal','Proposition commerciale'),('proforma','Proforma (sans comptabilité)'),('invoice','Facture directe (brouillon)')],required=True,default='quote',string='Document')
    partner_id=fields.Many2one('res.partner',required=True,check_company=True,string='Client / prospect',domain="[('is_company','=',True)]")
    opportunity_id=fields.Many2one('crm.lead',check_company=True,string='Opportunité',domain="[('type','=','opportunity'),('partner_id','child_of',partner_id)]",groups='sales_team.group_sale_salesman')
    service=fields.Selection(SERVICES,string='Activité',required=True,default='hr')
    subject=fields.Char('Objet',required=True)
    payment_term_id=fields.Many2one('account.payment.term',check_company=True,string='Conditions de règlement')
    line_ids=fields.One2many('korv.quick.document.line','wizard_id',string='Prestations')
    amount=fields.Monetary('Total indicatif HT',compute='_compute_total')
    proposal_context=fields.Text('Contexte et besoin')
    proposal_scope=fields.Text('Périmètre et méthodologie')
    proposal_deliverables=fields.Text('Livrables et calendrier')
    notes=fields.Text('Conditions / observations')
    direct_confirm=fields.Boolean('Je confirme : prestation hors circuit CRA, non déjà facturée ni issue d’une commande à facturer.')

    @api.depends('line_ids.quantity','line_ids.price_unit')
    def _compute_total(self):
        for r in self:r.amount=sum(l.quantity*l.price_unit for l in r.line_ids)
    @api.onchange('partner_id','company_id')
    def _onchange_partner(self):
        if self.partner_id:self.payment_term_id=self.partner_id.with_company(self.company_id or self.env.company).property_payment_term_id
    @api.onchange('opportunity_id')
    def _onchange_opportunity(self):
        if self.opportunity_id:
            self.partner_id=self.opportunity_id.partner_id
            self.subject=self.opportunity_id.name
            if self.opportunity_id.korv_service:self.service=self.opportunity_id.korv_service

    def action_generate(self):
        self.ensure_one();self.check_access_rights('read');self.check_access_rule('read')
        if self.company_id not in self.env.companies or not self.line_ids:raise UserError(_('Société autorisée et au moins une prestation requises.'))
        company=self.company_id
        if self.kind=='invoice':
            if not self.env.user.has_group('account.group_account_invoice'):raise AccessError(_('Profil Finance / Facturation requis. Créez un devis pour demander la facturation.'))
            if not self.direct_confirm or self.service=='mad':raise UserError(_('La MAD doit suivre la commande et le CRA. Pour une facture directe hors MAD, confirmez l’absence de doublon.'))
            journal=self.env['account.journal'].search([('company_id','=',company.id),('type','=','sale'),('active','=',True)],limit=1)
            if not journal:raise UserError(_('Configurez le plan comptable et le journal de ventes de cette société.'))
            values={'move_type':'out_invoice','company_id':company.id,'journal_id':journal.id,'partner_id':self.partner_id.id,'currency_id':company.currency_id.id,'invoice_title':self.subject,'invoice_subject':self.subject,
                    'invoice_payment_term_id':self.payment_term_id.id,'invoice_line_ids':[Command.create({'product_id':l.product_id.id,'name':l.description or l.product_id.name,'quantity':l.quantity,'price_unit':l.price_unit}) for l in self.line_ids]}
            if self.notes:values['narration']=self.notes
            rec=self.env['account.move'].with_company(company).create(values)
        else:
            if not self.env.user.has_group('sales_team.group_sale_salesman'):raise AccessError(_('Profil Commercial requis.'))
            if self.opportunity_id and self.opportunity_id.partner_id.commercial_partner_id!=self.partner_id.commercial_partner_id:raise UserError(_('Opportunité et client différents.'))
            # Le devis reste natif. Le tarif saisi est explicite ; Odoo calcule taxes et fiscalité.
            pricelist=self.partner_id.with_company(company).property_product_pricelist
            if pricelist and pricelist.currency_id!=company.currency_id:raise UserError(_('Utilisez la fiche Ventes native pour une cotation en devise étrangère.'))
            values={'company_id':company.id,'partner_id':self.partner_id.id,'user_id':self.env.uid,'opportunity_id':self.opportunity_id.id,'korv_service':self.service,
                    'client_order_ref':self.subject,'korv_document_kind':self.kind,'payment_term_id':self.payment_term_id.id,'korv_proposal_context':self.proposal_context,'korv_proposal_scope':self.proposal_scope,
                    'korv_proposal_deliverables':self.proposal_deliverables,'korv_proposal_terms':self.notes,
                    'order_line':[Command.create({'product_id':l.product_id.id,'name':l.description or l.product_id.name,'product_uom_qty':l.quantity,'product_uom':l.product_id.uom_id.id,'price_unit':l.price_unit}) for l in self.line_ids]}
            rec=self.env['sale.order'].with_company(company).create(values)
        return {'type':'ir.actions.act_window','name':_('Document créé — à contrôler'),'res_model':rec._name,'res_id':rec.id,'view_mode':'form','views':[(False,'form')]}

class QuickLine(models.TransientModel):
    _name='korv.quick.document.line'
    _description='Ligne de prestation rapide'
    _check_company_auto=True
    wizard_id=fields.Many2one('korv.quick.document',required=True,ondelete='cascade')
    company_id=fields.Many2one(related='wizard_id.company_id')
    product_id=fields.Many2one('product.product',required=True,check_company=True,domain="[('sale_ok','=',True)]",string='Prestation')
    description=fields.Char('Libellé')
    quantity=fields.Float('Quantité',default=1,required=True)
    price_unit=fields.Float('Prix unitaire HT',required=True)
    @api.onchange('product_id')
    def _onchange_product(self):
        if self.product_id:
            self.description=self.product_id.display_name
            self.price_unit=self.product_id.with_company(self.company_id or self.env.company).list_price
    @api.constrains('quantity','price_unit','product_id')
    def _check_line(self):
        for l in self:
            if l.quantity<=0 or l.price_unit<0 or not l.product_id.sale_ok:raise ValidationError(_('Quantité positive et prix non négatif requis.'))
