from dateutil.relativedelta import relativedelta

from odoo import _, fields, models


def _default_month(self):
    return fields.Date.context_today(self).replace(day=1) - relativedelta(months=1)


class KorvTimesheetGenerate(models.TransientModel):
    _name = 'korv.timesheet.generate'
    _description = "Génération des relevés d'activité du mois"

    period_start = fields.Date("Mois concerné", required=True, default=_default_month,
                               help="N'importe quel jour du mois : le relevé couvre le mois complet.")
    assignment_ids = fields.Many2many('korv.assignment', string="Missions (vide = toutes les missions actives)")

    def action_generate(self):
        self.ensure_one()
        assignments = self.assignment_ids or None
        new = self.env['korv.timesheet']._generate_for_period(self.period_start, assignments)
        action = self.env['ir.actions.act_window']._for_xml_id('korv_staffing.action_korv_timesheet')
        start = self.period_start.replace(day=1)
        action['domain'] = [('period_start', '=', start)]
        action['context'] = {'search_default_group_partner': 1}
        if not new:
            action['help'] = _("<p>Tous les relevés de cette période existaient déjà.</p>")
        return action
