from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

ASSIGNMENT_TYPES = [
    ('regie', 'Assistance technique (régie)'),
    ('interim', 'Intérim / mise à disposition'),
    ('portage', 'Portage salarial'),
    ('forfait', 'Projet au forfait'),
]
BILLING_UNITS = [
    ('day', 'Jour'),
    ('hour', 'Heure'),
    ('month', 'Mois'),
]


class KorvAssignment(models.Model):
    _name = 'korv.assignment'
    _description = 'Mission consultant'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_start desc, id desc'
    _check_company_auto = True

    name = fields.Char("Référence", required=True, copy=False, readonly=True, default=lambda s: _('Nouveau'))
    active = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', "Société", required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one('res.currency', "Devise", required=True,
                                  default=lambda s: s.env.company.currency_id)
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('confirmed', 'Confirmée'),
        ('in_progress', 'En cours'),
        ('done', 'Terminée'),
        ('cancel', 'Annulée'),
    ], string="Statut", default='draft', required=True, tracking=True, group_expand='_group_expand_states')

    # --- Parties prenantes
    partner_id = fields.Many2one('res.partner', "Client", required=True, tracking=True, check_company=True,
                                 domain="[('is_company', '=', True)]")
    client_contact_id = fields.Many2one('res.partner', "Responsable côté client",
                                        domain="[('parent_id', '=', partner_id)]")
    employee_id = fields.Many2one('hr.employee', "Consultant", required=True, tracking=True, check_company=True,
                                  domain="[('company_id', 'in', (company_id, False))]")
    user_id = fields.Many2one('res.users', "Chargé d'affaires", default=lambda s: s.env.user, tracking=True)
    job_title = fields.Char("Poste occupé chez le client")
    work_location = fields.Char("Lieu d'exécution")

    # --- Cadre contractuel
    assignment_type = fields.Selection(ASSIGNMENT_TYPES, "Type de mission", required=True, default='regie', tracking=True)
    sale_order_id = fields.Many2one('sale.order', "Commande / contrat client", check_company=True,
                                    domain="[('partner_id', 'child_of', partner_id)]")
    project_id = fields.Many2one('project.project', "Projet", check_company=True)
    client_po_ref = fields.Char("Réf. bon de commande client")
    date_start = fields.Date("Début", required=True, default=fields.Date.context_today, tracking=True)
    date_end = fields.Date("Fin prévue", tracking=True)
    renewal_count = fields.Integer("Nombre de renouvellements", readonly=True)

    # --- Conditions financières
    billing_unit = fields.Selection(BILLING_UNITS, "Unité de facturation", required=True, default='day')
    sale_rate = fields.Monetary("Prix de vente unitaire", required=True, tracking=True,
                                help="TJM / taux horaire / forfait mensuel facturé au client (HT).")
    cost_rate = fields.Monetary("Coût unitaire", tracking=True,
                                help="Coût chargé pour KORV (salaire + charges) par unité de facturation.")
    unit_margin = fields.Monetary("Marge unitaire", compute='_compute_margin', store=True)
    margin_rate = fields.Float("Taux de marge (%)", compute='_compute_margin', store=True, group_operator='avg')
    product_id = fields.Many2one('product.product', "Article facturé", required=True,
                                 domain="[('type', '=', 'service'), ('sale_ok', '=', True)]",
                                 default=lambda s: s.env.ref('korv_staffing.product_consultant_day',
                                                             raise_if_not_found=False))
    estimated_quantity = fields.Float("Volume prévu (unités)", help="Ex. nombre de jours prévus au contrat.")
    estimated_revenue = fields.Monetary("CA prévu", compute='_compute_estimated', store=True)

    # --- Suivi
    timesheet_ids = fields.One2many('korv.timesheet', 'assignment_id', "Relevés d'activité")
    timesheet_count = fields.Integer(compute='_compute_totals')
    invoiced_amount = fields.Monetary("CA facturé", compute='_compute_totals')
    consumed_quantity = fields.Float("Volume consommé", compute='_compute_totals')
    realized_margin = fields.Monetary("Marge réalisée", compute='_compute_totals')
    days_to_end = fields.Integer("Jours avant la fin", compute='_compute_days_to_end')
    ending_soon = fields.Boolean("Fin proche", compute='_compute_days_to_end', search='_search_ending_soon')
    note = fields.Html("Notes internes")

    _sql_constraints = [
        ('dates_check', 'CHECK (date_end IS NULL OR date_end >= date_start)',
         "La date de fin doit être postérieure à la date de début."),
        ('rate_positive', 'CHECK (sale_rate >= 0 AND cost_rate >= 0)', "Les tarifs doivent être positifs."),
    ]

    @api.model
    def _group_expand_states(self, states, domain, order):
        return [key for key, _label in self._fields['state'].selection if key != 'cancel']

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('name') or vals['name'] == _('Nouveau'):
                vals['name'] = self.env['ir.sequence'].next_by_code('korv.assignment') or _('Nouveau')
        records = super().create(vals_list)
        applicant_id = self.env.context.get('korv_applicant_id')
        if applicant_id and len(records) == 1:
            applicant=self.env['hr.applicant'].browse(applicant_id).exists()
            applicant.check_access_rights('write'); applicant.check_access_rule('write')
            if not applicant or applicant.emp_id != records.employee_id or applicant.korv_assignment_id:
                raise UserError(_('Le candidat n’est pas compatible ou a déjà une mission liée.'))
            applicant.korv_assignment_id = records
        return records

    @api.depends('sale_rate', 'cost_rate')
    def _compute_margin(self):
        for rec in self:
            rec.unit_margin = rec.sale_rate - rec.cost_rate
            rec.margin_rate = (rec.unit_margin / rec.sale_rate * 100.0) if rec.sale_rate else 0.0

    @api.depends('sale_rate', 'estimated_quantity')
    def _compute_estimated(self):
        for rec in self:
            rec.estimated_revenue = rec.sale_rate * rec.estimated_quantity

    @api.depends('timesheet_ids.state', 'timesheet_ids.amount_total', 'timesheet_ids.margin')
    def _compute_totals(self):
        for rec in self:
            sheets = rec.timesheet_ids.filtered(lambda t: t.state != 'cancel')
            billed = sheets.filtered(lambda t: t.state in ('validated', 'invoiced'))
            rec.timesheet_count = len(sheets)
            rec.consumed_quantity = sum(billed.mapped('quantity'))
            rec.invoiced_amount = sum(sheets.filtered(lambda t: t.state == 'invoiced').mapped('amount_total'))
            rec.realized_margin = sum(billed.mapped('margin'))

    @api.depends('date_end', 'state', 'company_id.korv_mission_alert_days')
    def _compute_days_to_end(self):
        today = fields.Date.context_today(self)
        for rec in self:
            alert = rec.company_id.korv_mission_alert_days or 30
            if rec.date_end and rec.state in ('confirmed', 'in_progress'):
                rec.days_to_end = (rec.date_end - today).days
                rec.ending_soon = 0 <= rec.days_to_end <= alert
            else:
                rec.days_to_end = 0
                rec.ending_soon = False

    def _search_ending_soon(self, operator, value):
        if operator not in ('=', '!=') or not isinstance(value, bool):
            raise UserError(_("Opération non supportée."))
        today = fields.Date.context_today(self)
        limit = today + relativedelta(days=self.env.company.korv_mission_alert_days or 30)
        domain = [('state', 'in', ('confirmed', 'in_progress')), ('date_end', '>=', today), ('date_end', '<=', limit)]
        positive = (operator == '=') == value
        return domain if positive else ['!', '&', '&'] + domain

    @api.onchange('employee_id')
    def _onchange_employee_id(self):
        if self.employee_id:
            self.job_title = self.job_title or self.employee_id.job_title
            if not self.cost_rate and self.employee_id.korv_daily_cost and self.billing_unit == 'day':
                self.cost_rate = self.employee_id.korv_daily_cost

    @api.onchange('billing_unit')
    def _onchange_billing_unit(self):
        xmlid = {
            'day': 'korv_staffing.product_consultant_day',
            'hour': 'korv_staffing.product_consultant_hour',
            'month': 'korv_staffing.product_staffing_month',
        }.get(self.billing_unit)
        product = self.env.ref(xmlid, raise_if_not_found=False) if xmlid else False
        if product:
            self.product_id = product

    @api.onchange('sale_order_id')
    def _onchange_sale_order_id(self):
        if self.sale_order_id:
            self.partner_id = self.sale_order_id.partner_id.commercial_partner_id
            self.client_po_ref = self.client_po_ref or self.sale_order_id.client_order_ref
            self.currency_id = self.sale_order_id.currency_id

    @api.constrains('sale_order_id', 'partner_id', 'currency_id', 'company_id', 'employee_id')
    def _check_billing_reference(self):
        for rec in self:
            if rec.employee_id.company_id != rec.company_id:
                raise ValidationError(_('Le consultant doit appartenir à la société de la mission.'))
            order = rec.sale_order_id
            if order and (order.company_id != rec.company_id or order.currency_id != rec.currency_id or order.partner_id.commercial_partner_id != rec.partner_id.commercial_partner_id):
                raise ValidationError(_('Client, société et devise doivent correspondre à la commande.'))

    def write(self, vals):
        protected = {'company_id', 'currency_id', 'sale_order_id', 'partner_id', 'employee_id', 'billing_unit', 'product_id'}
        if protected.intersection(vals) and any(r.timesheet_ids.filtered(lambda t: t.state in ('validated', 'invoiced')) for r in self):
            raise UserError(_('Références gelées après validation d’un CRA.'))
        return super().write(vals)

    @api.constrains('employee_id', 'date_start', 'date_end', 'state')
    def _check_overlap(self):
        """Alerte si le consultant est déjà en mission sur la même période (hors temps partiel assumé)."""
        for emp in self.mapped('employee_id').sorted('id'):
            self.env.cr.execute('SELECT id FROM hr_employee WHERE id=%s FOR UPDATE',[emp.id])
        for rec in self.filtered(lambda r: r.state in ('confirmed', 'in_progress')):
            domain = [
                ('id', '!=', rec.id),
                ('employee_id', '=', rec.employee_id.id),
                ('state', 'in', ('confirmed', 'in_progress')),
                '|', ('date_end', '=', False), ('date_end', '>=', rec.date_start),
            ]
            if rec.date_end:
                domain.append(('date_start', '<=', rec.date_end))
            other = self.sudo().search(domain, limit=1)
            if other :
                raise ValidationError(_("Ce consultant est déjà affecté sur cette période."))

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def action_confirm(self):
        for rec in self:
            if rec.sale_rate <= 0:
                raise UserError(_("Renseignez le prix de vente avant de confirmer la mission %s.", rec.name))
        self.write({'state': 'confirmed'})
        self._update_state_from_dates()

    def action_start(self):
        self.write({'state': 'in_progress'})

    def action_done(self):
        self.write({'state': 'done'})

    def action_cancel(self):
        if self.timesheet_ids.filtered(lambda t: t.state == 'invoiced'):
            raise UserError(_("Impossible d'annuler une mission ayant des relevés déjà facturés."))
        self.write({'state': 'cancel'})

    def action_draft(self):
        self.write({'state': 'draft'})

    def action_open_renew_wizard(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window',
            'name': _("Renouveler la mission"),
            'res_model': 'korv.assignment.renew',
            'view_mode': 'form',
            'target': 'new',
            'context': {'default_assignment_id': self.id,
                        'default_new_date_end': (self.date_end or fields.Date.today()) + relativedelta(months=3),
                        'default_new_sale_rate': self.sale_rate},
        }

    def action_view_timesheets(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('korv_staffing.action_korv_timesheet')
        action['domain'] = [('assignment_id', '=', self.id)]
        action['context'] = {'default_assignment_id': self.id}
        return action

    def _update_state_from_dates(self):
        today = fields.Date.context_today(self)
        for rec in self:
            if rec.state == 'confirmed' and rec.date_start <= today:
                rec.state = 'in_progress'
            elif rec.state == 'in_progress' and rec.date_end and rec.date_end < today:
                rec.state = 'done'

    # ------------------------------------------------------------------
    # Tâches planifiées
    # ------------------------------------------------------------------
    @api.model
    def _cron_daily(self):
        """Démarre / termine les missions selon les dates et alerte avant leur fin."""
        missions = self.search([('state', 'in', ('confirmed', 'in_progress'))])
        missions._update_state_from_dates()
        todo = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
        for rec in self.search([('ending_soon', '=', True)]):
            already = rec.activity_ids.filtered(
                lambda a: a.activity_type_id == todo and a.summary and 'Fin de mission' in a.summary)
            if not already:
                rec.activity_schedule(
                    'mail.mail_activity_data_todo',
                    date_deadline=rec.date_end - relativedelta(days=15) if rec.date_end else None,
                    summary=_("Fin de mission le %s : renouvellement ou repositionnement du consultant",
                              rec.date_end),
                    user_id=(rec.user_id or self.env.user).id,
                )
        # Génération automatique des relevés du mois précédent (idempotent)
        if fields.Date.context_today(self).day <= 5:
            first = fields.Date.context_today(self).replace(day=1) - relativedelta(months=1)
            self.env['korv.timesheet']._generate_for_period(first)


class KorvAssignmentRenew(models.TransientModel):
    _name = 'korv.assignment.renew'
    _description = 'Renouvellement de mission'

    assignment_id = fields.Many2one('korv.assignment', required=True)
    currency_id = fields.Many2one(related='assignment_id.currency_id')
    new_date_end = fields.Date("Nouvelle date de fin", required=True)
    new_sale_rate = fields.Monetary("Nouveau prix de vente")
    note = fields.Char("Commentaire")

    def action_apply(self):
        self.ensure_one()
        mission = self.assignment_id
        if mission.date_end and self.new_date_end <= mission.date_end:
            raise UserError(_("La nouvelle date de fin doit être postérieure à la date actuelle (%s).", mission.date_end))
        old_end, old_rate = mission.date_end, mission.sale_rate
        vals = {'date_end': self.new_date_end, 'renewal_count': mission.renewal_count + 1}
        if self.new_sale_rate:
            vals['sale_rate'] = self.new_sale_rate
        if mission.state == 'done':
            vals['state'] = 'in_progress'
        mission.write(vals)
        mission.message_post(body=_(
            "Mission renouvelée : fin %(old)s → %(new)s, tarif %(r1)s → %(r2)s. %(note)s",
            old=old_end or '-', new=self.new_date_end, r1=old_rate, r2=mission.sale_rate, note=self.note or ''))
        return {'type': 'ir.actions.act_window_close'}
