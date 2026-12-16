from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, AccessError


class AccountMove(models.Model):
    _inherit = 'account.move'

    korv_cra_order_id = fields.Many2one('sale.order', string='Commande CRA', readonly=True, copy=False, check_company=True)
    korv_timesheet_ids = fields.One2many('korv.timesheet', 'invoice_id', "Relevés d'activité")
    korv_timesheet_count = fields.Integer(compute='_compute_korv_timesheet_count')

    def _compute_korv_timesheet_count(self):
        for move in self:
            move.korv_timesheet_count = len(move.korv_timesheet_ids)

    @api.model_create_multi
    def create(self, vals_list):
        if any(v.get('korv_cra_order_id') for v in vals_list):
            raise AccessError(_('Utilisez la facturation depuis le CRA.'))
        return super().create(vals_list)

    @api.model
    def _korv_create_cra_invoice(self, vals):
        # Private entrypoint; ORM ACLs stay in effect. Only called by the checked CRA action.
        if not self.env.user.has_group('account.group_account_invoice'):
            raise AccessError(_('Facturation réservée à la finance.'))
        return super(AccountMove,self).create([vals])

    def write(self, vals):
        if 'korv_cra_order_id' in vals:
            raise AccessError(_('La commande source CRA ne peut pas être modifiée.'))
        if vals.get('state') in ('draft','posted') and any(m.korv_cra_order_id and m.state=='cancel' for m in self):
            raise UserError(_('Une facture CRA annulée ne peut être réutilisée. Refacturez depuis les CRA libérés.'))
        result=super().write(vals)
        if vals.get('state')=='cancel':
            sheets=self.env['korv.timesheet'].sudo().search([('invoice_id','in',self.ids)])
            sheets._lock_records(); sheets._release_invoice()
        return result

    def _post(self, soft=True):
        for move in self.filtered(lambda m:m.korv_cra_order_id and m.move_type=='out_invoice'):
            sheets=self.env['korv.timesheet'].sudo().search([('invoice_id','=',move.id)])
            sheets._lock_records()
            if not sheets or any(s.state!='invoiced' or s.assignment_id.sale_order_id!=move.korv_cra_order_id or s.currency_id!=move.currency_id or s.company_id!=move.company_id or s.partner_id.commercial_partner_id!=move.partner_id.commercial_partner_id for s in sheets):
                raise UserError(_('Le lien facture / CRA est incohérent.'))
            if move.currency_id.compare_amounts(move.amount_untaxed,sum(sheets.mapped('amount_total'))) != 0:
                raise UserError(_('Le total HT diffère des CRA. Annulez puis corrigez les CRA avant de recréer la facture.'))
        return super()._post(soft=soft)

    def unlink(self):
        self.check_access_rights('unlink'); self.check_access_rule('unlink')
        sheets = self.env['korv.timesheet'].sudo().search([('invoice_id','in',self.ids)])
        if sheets:
            raise UserError(_('Annulez la facture CRA avant de la supprimer.'))
        return super().unlink()

    def action_view_korv_timesheets(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('korv_staffing.action_korv_timesheet')
        action['domain'] = [('invoice_id', '=', self.id)]
        return action

    @api.model
    def _cron_korv_overdue_reminders(self):
        # Legacy scheduler is disabled; only Pilotage handles collection activities.
        return True
