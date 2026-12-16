from odoo import api, fields, models

LEVELS = [('1', 'Faible'), ('2', 'Moyen'), ('3', 'Élevé')]


class ProjectProject(models.Model):
    _inherit = 'project.project'

    korv_delivery_model = fields.Selection([
        ('forfait', 'Forfait (engagement de résultat)'),
        ('regie', 'Régie / assistance technique'),
        ('tma', 'TMA / maintenance'),
        ('staffing', 'Staffing / mise à disposition'),
        ('internal', 'Interne'),
    ], string="Mode de delivery", default='forfait', tracking=True)
    korv_budget_amount = fields.Monetary("Budget vendu (HT)", tracking=True, groups="project.group_project_manager")
    korv_cost_to_date = fields.Monetary("Coût consommé", compute='_compute_korv_financials', groups="project.group_project_manager",
                                        help="Coût des feuilles de temps saisies (heures × coût horaire des collaborateurs).")
    korv_budget_consumed = fields.Float("Budget consommé (%)", compute='_compute_korv_financials', groups="project.group_project_manager")
    korv_hours_consumed = fields.Float("Heures consommées (%)", compute='_compute_korv_financials', groups="project.group_project_manager")
    korv_forecast_margin = fields.Monetary("Marge à date", compute='_compute_korv_financials', groups="project.group_project_manager")
    korv_risk_ids = fields.One2many('korv.project.risk', 'project_id', "Risques")
    korv_open_risk_count = fields.Integer("Risques ouverts", compute='_compute_korv_risks')
    korv_critical_risk = fields.Boolean("Risque critique", compute='_compute_korv_risks')
    korv_assignment_ids = fields.One2many('korv.assignment', 'project_id', "Missions consultants")
    korv_assignment_count = fields.Integer(compute='_compute_korv_assignment_count')

    @api.depends('timesheet_ids.amount', 'timesheet_ids.unit_amount', 'allocated_hours', 'korv_budget_amount')
    def _compute_korv_financials(self):
        for project in self:
            sheets = project.timesheet_ids
            cost = -sum(sheets.mapped('amount'))
            hours = sum(sheets.mapped('unit_amount'))
            project.korv_cost_to_date = cost
            project.korv_budget_consumed = (cost / project.korv_budget_amount * 100.0) if project.korv_budget_amount else 0.0
            project.korv_hours_consumed = (hours / project.allocated_hours * 100.0) if project.allocated_hours else 0.0
            project.korv_forecast_margin = project.korv_budget_amount - cost

    @api.depends('korv_risk_ids.state', 'korv_risk_ids.severity')
    def _compute_korv_risks(self):
        for project in self:
            open_risks = project.korv_risk_ids.filtered(lambda r: r.state == 'open')
            project.korv_open_risk_count = len(open_risks)
            project.korv_critical_risk = any(r.severity >= 6 for r in open_risks)

    def _compute_korv_assignment_count(self):
        for project in self:
            project.korv_assignment_count = len(project.korv_assignment_ids)

    def action_korv_view_risks(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('korv_project.action_korv_project_risk')
        action['domain'] = [('project_id', '=', self.id)]
        action['context'] = {'default_project_id': self.id}
        return action

    def action_korv_view_assignments(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('korv_staffing.action_korv_assignment')
        action['domain'] = [('project_id', '=', self.id)]
        action['context'] = {'default_project_id': self.id, 'default_partner_id': self.partner_id.id}
        return action


class KorvProjectRisk(models.Model):
    _name = 'korv.project.risk'
    _description = 'Risque projet'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'severity desc, due_date'

    name = fields.Char("Risque", required=True, tracking=True)
    project_id = fields.Many2one('project.project', "Projet", required=True, ondelete='cascade', index=True)
    partner_id = fields.Many2one(related='project_id.partner_id', store=True, string="Client")
    company_id = fields.Many2one(related="project_id.company_id", store=True)
    category = fields.Selection([
        ('scope', 'Périmètre'),
        ('planning', 'Planning'),
        ('budget', 'Budget'),
        ('staffing', 'Ressources / staffing'),
        ('technical', 'Technique'),
        ('client', 'Client / gouvernance'),
        ('security', 'Sécurité / conformité'),
    ], string="Catégorie", default='planning')
    probability = fields.Selection(LEVELS, "Probabilité", default='2', required=True)
    impact = fields.Selection(LEVELS, "Impact", default='2', required=True)
    severity = fields.Integer("Criticité", compute='_compute_severity', store=True,
                              help="Probabilité × impact (1 à 9). 6 et plus = critique.")
    owner_id = fields.Many2one('res.users', "Porteur", default=lambda s: s.env.user)
    mitigation = fields.Text("Plan de mitigation")
    due_date = fields.Date("Échéance")
    state = fields.Selection([('open', 'Ouvert'), ('mitigated', 'Maîtrisé'), ('closed', 'Clos')],
                             default='open', required=True, tracking=True, string="Statut")

    @api.depends('probability', 'impact')
    def _compute_severity(self):
        for risk in self:
            risk.severity = int(risk.probability or 0) * int(risk.impact or 0)
