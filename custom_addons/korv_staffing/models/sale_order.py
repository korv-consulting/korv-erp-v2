from odoo import api, fields, models, _
from odoo.exceptions import UserError, AccessError

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    korv_billing_mode = fields.Selection([('standard','Commande Odoo'),('cra','Relevés d’activité (CRA)')], default='standard', required=True, tracking=True, copy=False, string='Mode de facturation')
    korv_assignment_ids = fields.One2many('korv.assignment','sale_order_id')

    def _korv_lock_billing(self):
        if self.ids:
            self.flush_recordset(['korv_billing_mode'])
            self.env.cr.execute('SELECT id FROM sale_order WHERE id IN %s ORDER BY id FOR UPDATE', [tuple(self.ids)])
            self.invalidate_recordset(['korv_billing_mode','invoice_ids','state'])

    @api.model_create_multi
    def create(self, vals_list):
        if any(v.get('korv_billing_mode',self.env.context.get('default_korv_billing_mode','standard')) == 'cra' for v in vals_list) and not self.env.user.has_group('sales_team.group_sale_manager'):
            raise AccessError(_('Seul un responsable commercial peut sélectionner le circuit CRA.'))
        return super().create(vals_list)

    def write(self, vals):
        if 'korv_billing_mode' in vals:
            self.check_access_rights('write'); self.check_access_rule('write')
            if not self.env.user.has_group('sales_team.group_sale_manager'):
                raise AccessError(_('Seul un responsable commercial peut modifier le circuit.'))
            self._korv_lock_billing()
            for order in self:
                if order.korv_billing_mode != vals['korv_billing_mode'] and (order.invoice_ids or self.env['account.move'].sudo().search_count([('korv_cra_order_id','=',order.id),('state','!=','cancel')]) or self.env['korv.timesheet'].sudo().search_count([('assignment_id.sale_order_id','=',order.id),('invoice_id','!=',False)])):
                    raise UserError(_('Circuit verrouillé : des factures existent déjà.'))
        return super().write(vals)

    def _create_invoices(self, grouped=False, final=False, date=None):
        self.check_access_rights('read'); self.check_access_rule('read')
        self._korv_lock_billing()
        if any(o.korv_billing_mode == 'cra' for o in self):
            raise UserError(_('Facturez les commandes CRA depuis les relevés validés, jamais depuis la commande.'))
        return super()._create_invoices(grouped=grouped, final=final, date=date)

    def action_korv_cra_invoices(self):
        self.ensure_one(); self.check_access_rule('read')
        self.env['account.move'].check_access_rights('read')
        return {'type':'ir.actions.act_window','name':_('Factures CRA'),'res_model':'account.move','view_mode':'tree,form','domain':[('korv_cra_order_id','=',self.id)],'context':{'default_move_type':'out_invoice'}}

    def action_korv_cra(self):
        self.ensure_one(); self.check_access_rule('read')
        self.env['korv.timesheet'].check_access_rights('read')
        return {'type':'ir.actions.act_window','name':_('Relevés liés à la commande'),'res_model':'korv.timesheet','view_mode':'tree,form','domain':[('assignment_id.sale_order_id','=',self.id)]}

class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    @api.constrains('sale_line_ids','move_id')
    def _korv_check_sale_route(self):
        self.mapped('sale_line_ids.order_id')._korv_lock_billing()
        for line in self:
            if line.move_id.move_type in ('out_invoice','out_refund') and any(o.korv_billing_mode == 'cra' for o in line.sale_line_ids.order_id):
                raise UserError(_('Une ligne de commande CRA ne peut pas être facturée par le circuit standard.'))
