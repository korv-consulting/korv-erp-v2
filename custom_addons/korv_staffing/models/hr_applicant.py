from odoo import _, api, fields, models
from odoo.exceptions import UserError


class HrApplicant(models.Model):
    _inherit = 'hr.applicant'

    korv_client_id = fields.Many2one(related='job_id.korv_client_id', store=True, string="Client")
    korv_mandate_type = fields.Selection(related='job_id.korv_mandate_type', store=True, string="Type de mandat")
    korv_annual_salary = fields.Monetary("Salaire annuel brut retenu", currency_field='korv_currency_id',
                                         help="Base de calcul des honoraires de placement.")
    korv_currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
    korv_fee = fields.Monetary("Honoraires de placement", compute='_compute_korv_fee', store=True,
                               currency_field='korv_currency_id')
    korv_fee_invoice_id = fields.Many2one('account.move', "Facture d'honoraires", readonly=True, copy=False)
    korv_assignment_id = fields.Many2one('korv.assignment', "Mission créée", readonly=True, copy=False)

    @api.depends('job_id.korv_fee_type', 'job_id.korv_fee_rate', 'job_id.korv_fee_amount', 'korv_annual_salary')
    def _compute_korv_fee(self):
        for app in self:
            job = app.job_id
            if not job or job.korv_mandate_type != 'placement':
                app.korv_fee = 0.0
            elif job.korv_fee_type == 'fixed':
                app.korv_fee = job.korv_fee_amount
            else:
                app.korv_fee = app.korv_annual_salary * job.korv_fee_rate / 100.0

    def action_korv_invoice_fee(self):
        self.ensure_one()
        order=self.job_id.korv_sale_order_id
        if self.korv_fee_invoice_id:
            return {'type':'ir.actions.act_window','res_model':'account.move','view_mode':'form','res_id':self.korv_fee_invoice_id.id}
        if not order or order.korv_billing_mode != 'standard' or order.partner_id.commercial_partner_id != self.korv_client_id.commercial_partner_id:
            raise UserError(_('Rattachez un devis/une commande standard au mandat, puis facturez les honoraires via Ventes.'))
        order.check_access_rights('read'); order.check_access_rule('read')
        return {'type':'ir.actions.act_window','res_model':'sale.order','view_mode':'form','res_id':order.id}

    def action_korv_create_assignment(self):
        """Crée (si besoin) l'employé puis ouvre une mission pré-remplie."""
        self.ensure_one()
        if self.korv_assignment_id:
            return {'type':'ir.actions.act_window','res_model':'korv.assignment','view_mode':'form','res_id':self.korv_assignment_id.id}
        if not self.emp_id:
            self.create_employee_from_applicant()
            self.invalidate_recordset(['emp_id'])
        if not self.emp_id:
            raise UserError(_("Impossible de créer l'employé pour ce candidat."))
        self.emp_id.korv_is_consultant = True
        return {
            'type': 'ir.actions.act_window',
            'name': _("Nouvelle mission"),
            'res_model': 'korv.assignment',
            'view_mode': 'form',
            'target': 'current',
            'context': {
                'default_employee_id': self.emp_id.id,
                'default_partner_id': self.korv_client_id.id,
                'default_job_title': self.job_id.name,
                'default_assignment_type': 'interim' if self.korv_mandate_type == 'staffing' else 'regie',
                'default_sale_order_id': self.job_id.korv_sale_order_id.id,
                'korv_applicant_id': self.id,
            },
        }
