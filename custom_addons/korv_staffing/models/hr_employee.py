from odoo import _, api, fields, models
from odoo.exceptions import UserError

STAFFING_STATUS = [
    ('on_mission', 'En mission'),
    ('starting', 'Démarrage prévu'),
    ('bench', 'Intercontrat'),
    ('internal', 'Non facturable'),
]


class HrEmployee(models.Model):
    _inherit = 'hr.employee'

    korv_is_consultant = fields.Boolean("Consultant facturable", tracking=True,
                                        help="Le collaborateur est positionné en mission chez les clients (IT ou staffing).")
    korv_daily_cost = fields.Monetary("Coût journalier chargé", currency_field='currency_id',
                                      groups='korv_base.group_korv_user',
                                      help="Salaire + charges patronales ramenés au jour ouvré. Sert au calcul de marge.")
    korv_target_rate = fields.Monetary("TJM cible", currency_field='currency_id', groups='korv_base.group_korv_user')
    korv_availability_date = fields.Date("Disponible à partir du")
    korv_assignment_ids = fields.One2many('korv.assignment', 'employee_id', "Missions")
    korv_assignment_count = fields.Integer(compute='_compute_korv_staffing')
    korv_current_assignment_id = fields.Many2one('korv.assignment', "Mission en cours", compute='_compute_korv_staffing')
    korv_current_client_id = fields.Many2one('res.partner', "Client actuel", compute='_compute_korv_staffing')
    korv_staffing_status = fields.Selection(STAFFING_STATUS, "Statut staffing", compute='_compute_korv_staffing',
                                            search='_search_korv_staffing_status')
    korv_bench_since = fields.Date("En intercontrat depuis", compute='_compute_korv_staffing')

    def _compute_korv_staffing(self):
        today = fields.Date.context_today(self)
        for emp in self:
            missions = emp.korv_assignment_ids.filtered(lambda m: m.state in ('confirmed', 'in_progress', 'done'))
            current = missions.filtered(
                lambda m: m.state != 'done' and m.date_start <= today and (not m.date_end or m.date_end >= today))[:1]
            upcoming = missions.filtered(lambda m: m.state == 'confirmed' and m.date_start > today)[:1]
            emp.korv_assignment_count = len(emp.korv_assignment_ids)
            emp.korv_current_assignment_id = current
            emp.korv_current_client_id = current.partner_id
            if not emp.korv_is_consultant:
                emp.korv_staffing_status = 'internal'
            elif current:
                emp.korv_staffing_status = 'on_mission'
            elif upcoming:
                emp.korv_staffing_status = 'starting'
            else:
                emp.korv_staffing_status = 'bench'
            bench_since = False
            if emp.korv_staffing_status == 'bench':
                past = missions.filtered(lambda m: m.date_end and m.date_end < today)
                if past:
                    bench_since = max(past.mapped('date_end'))
                elif 'joining_date' in emp._fields:
                    bench_since = emp.joining_date
            emp.korv_bench_since = bench_since

    def _search_korv_staffing_status(self, operator, value):
        if operator not in ('=', '!=', 'in', 'not in'):
            raise UserError(_("Opération non supportée."))
        values = [value] if isinstance(value, str) else list(value)
        employees = self.search([])
        ids = employees.filtered(lambda e: e.korv_staffing_status in values).ids
        return [('id', 'in' if operator in ('=', 'in') else 'not in', ids)]

    def action_view_korv_assignments(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('korv_staffing.action_korv_assignment')
        action['domain'] = [('employee_id', '=', self.id)]
        action['context'] = {'default_employee_id': self.id}
        return action
