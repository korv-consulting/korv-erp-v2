from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from dateutil.relativedelta import relativedelta
from datetime import datetime,time

class SalesTarget(models.Model):
    _name='korv.sales.target'
    _description='Objectif commercial mensuel KORV'
    _order='month desc,user_id'
    _check_company_auto=True
    company_id=fields.Many2one('res.company',required=True,default=lambda s:s.env.company,index=True)
    currency_id=fields.Many2one(related='company_id.currency_id',store=True)
    user_id=fields.Many2one('res.users',required=True,index=True,domain="[('share','=',False)]")
    month=fields.Date(required=True,default=lambda s:fields.Date.context_today(s).replace(day=1),index=True)
    target=fields.Monetary(required=True,string='Objectif commandes HT')
    actual=fields.Monetary(compute='_compute_actual',string='Commandes confirmées HT')
    attainment=fields.Float(compute='_compute_actual',string='Réalisation (%)')
    _sql_constraints=[('one_target','unique(company_id,user_id,month)','Un seul objectif par commercial, société et mois.'),('positive','CHECK(target>0)','L’objectif doit être positif.')]

    @api.constrains('month','user_id','company_id')
    def _check_target(self):
        for t in self:
            if t.month.day!=1 or t.company_id not in t.user_id.company_ids:
                raise ValidationError(_('Mois au 1er et société autorisée pour le commercial requis.'))

    def _compute_actual(self):
        for t in self:
            start=datetime.combine(t.month,time.min); end=start+relativedelta(months=1)
            orders=self.env['sale.order'].with_company(t.company_id).search([('company_id','=',t.company_id.id),('user_id','=',t.user_id.id),('state','=','sale'),('date_order','>=',start),('date_order','<',end)]) if self.env['sale.order'].check_access_rights('read',raise_exception=False) else self.env['sale.order']
            t.actual=sum(o.currency_id._convert(o.amount_untaxed,t.currency_id,t.company_id,fields.Date.to_date(o.date_order)) for o in orders)
            t.attainment=100*t.actual/t.target if t.target else 0
