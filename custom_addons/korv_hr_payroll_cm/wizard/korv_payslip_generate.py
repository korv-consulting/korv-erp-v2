
from odoo import fields, models


class KorvPayslipGenerate(models.TransientModel):
    _name = 'korv.payslip.generate'
    _description = 'Génération des bulletins du mois'

    period_start = fields.Date("Mois de paie", required=True,
                               default=lambda s: fields.Date.context_today(s).replace(day=1))
    employee_ids = fields.Many2many('hr.employee', string="Employés (vide = tous les contrats en cours)")

    def action_generate(self):
        self.ensure_one()
        self.env['korv.payslip']._generate_for_period(self.period_start, self.employee_ids or None)
        action = self.env['ir.actions.act_window']._for_xml_id('korv_hr_payroll_cm.action_korv_payslip')
        action['domain'] = [('date_from', '=', self.period_start.replace(day=1))]
        return action
