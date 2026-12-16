from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, ValidationError

from .payroll_engine import PayrollParams, compute_payslip

MONTHS_FR = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet',
             'août', 'septembre', 'octobre', 'novembre', 'décembre']

RESULT_FIELDS = [
    'gross', 'taxable_gross', 'cnps_base', 'cnps_employee', 'irpp', 'cac', 'cfc_employee', 'rav', 'tdl',
    'total_deductions', 'net', 'employer_contributions', 'employer_cost',
]


class KorvPayslip(models.Model):
    _name = 'korv.payslip'
    _description = 'Bulletin de paie (Cameroun)'
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_from desc, employee_id'

    name = fields.Char("Libellé", compute='_compute_name', store=True)
    number = fields.Char("Numéro", readonly=True, copy=False)
    employee_id = fields.Many2one('hr.employee', "Employé", required=True, tracking=True, index=True)
    contract_id = fields.Many2one('hr.contract', "Contrat", required=True,
                                  domain="[('employee_id', '=', employee_id), ('state', 'in', ('open', 'close'))]")
    company_id = fields.Many2one('res.company', "Société", required=True, default=lambda s: s.env.company)
    currency_id = fields.Many2one(related='company_id.currency_id', store=True)
    department_id = fields.Many2one(related='employee_id.department_id', store=True)
    job_id = fields.Many2one(related='contract_id.job_id', store=True, string="Poste")
    date_from = fields.Date("Du", required=True)
    date_to = fields.Date("Au", required=True)
    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('done', 'Validé'),
        ('paid', 'Payé'),
        ('cancel', 'Annulé'),
    ], default='draft', required=True, tracking=True, string="Statut")

    base_salary = fields.Monetary("Salaire de base", required=True)
    unpaid_days = fields.Float("Absences non payées (jours)")
    advances = fields.Monetary("Avances / acomptes à retenir")
    input_ids = fields.One2many('korv.payslip.input', 'payslip_id', "Primes, indemnités, heures sup.")
    line_ids = fields.One2many('korv.payslip.line', 'payslip_id', "Détail du calcul", readonly=True)

    gross = fields.Monetary("Salaire brut", readonly=True)
    taxable_gross = fields.Monetary("Brut imposable", readonly=True)
    cnps_base = fields.Monetary("Base CNPS", readonly=True)
    cnps_employee = fields.Monetary("CNPS salarié", readonly=True)
    irpp = fields.Monetary("IRPP", readonly=True)
    cac = fields.Monetary("CAC", readonly=True)
    cfc_employee = fields.Monetary("CFC salarié", readonly=True)
    rav = fields.Monetary("RAV", readonly=True)
    tdl = fields.Monetary("TDL", readonly=True)
    total_deductions = fields.Monetary("Total retenues", readonly=True)
    net = fields.Monetary("Net à payer", readonly=True, tracking=True)
    employer_contributions = fields.Monetary("Charges patronales", readonly=True)
    employer_cost = fields.Monetary("Coût employeur", readonly=True)
    payment_date = fields.Date("Date de paiement")
    note = fields.Text("Note")

    _sql_constraints = [
        ('unique_period', 'unique(employee_id, date_from, company_id)',
         "Un bulletin existe déjà pour cet employé sur cette période."),
    ]

    @api.constrains('company_id','employee_id','contract_id','date_from','date_to','base_salary')
    def _check_korv_scope(self):
        for r in self:
            if not r.company_id.sudo().korv_payroll_enabled:
                raise ValidationError(_('Activez d’abord la paie de recette dans les paramètres société après validation.'))
            if r.company_id.country_id.code != 'CM' or r.currency_id.name != 'XAF':
                raise ValidationError(_('Module de paie réservé aux sociétés camerounaises en XAF.'))
            if r.employee_id.company_id != r.company_id or r.contract_id.company_id != r.company_id or r.contract_id.employee_id != r.employee_id:
                raise ValidationError(_('Contrat, employé et société incohérents.'))
            if r.date_to < r.date_from or r.base_salary <= 0 or r.contract_id.korv_base_gross <= 0:
                raise ValidationError(_('Période ou salaire brut confirmé invalide.'))

    @api.depends('employee_id', 'date_from')
    def _compute_name(self):
        for slip in self:
            period = "%s %s" % (MONTHS_FR[slip.date_from.month - 1], slip.date_from.year) if slip.date_from else ''
            slip.name = _("Bulletin %s - %s", slip.employee_id.name or '', period)

    @api.onchange('employee_id', 'date_from')
    def _onchange_employee(self):
        if self.date_from:
            self.date_from = self.date_from.replace(day=1)
            self.date_to = self.date_from + relativedelta(months=1, days=-1)
        if self.employee_id:
            contract = self.employee_id.contract_id
            if contract:
                self.contract_id = contract

    @api.onchange('contract_id')
    def _onchange_contract(self):
        if self.contract_id:
            self.base_salary = self.contract_id.korv_base_gross
            self.company_id = self.contract_id.company_id or self.company_id
            self.input_ids = [(5, 0, 0)] + [
                (0, 0, dict(a._as_input(), from_contract=True)) for a in self.contract_id.korv_allowance_ids]

    # ------------------------------------------------------------------
    # Calcul
    # ------------------------------------------------------------------
    @api.model
    def _korv_params(self, company):
        Bracket = self.env['korv.payroll.bracket'].sudo()
        c = company
        return PayrollParams(
            cnps_ceiling=c.korv_pay_cnps_ceiling,
            cnps_employee_rate=c.korv_pay_cnps_employee_rate,
            cnps_pvid_employer_rate=c.korv_pay_cnps_pvid_employer_rate,
            cnps_pf_rate=c.korv_pay_cnps_pf_rate,
            cnps_at_rate=c.korv_pay_cnps_at_rate,
            cfc_employee_rate=c.korv_pay_cfc_employee_rate,
            cfc_employer_rate=c.korv_pay_cfc_employer_rate,
            fne_rate=c.korv_pay_fne_rate,
            irpp_threshold=c.korv_pay_irpp_threshold,
            professional_abatement=c.korv_pay_professional_abatement,
            annual_abatement=c.korv_pay_annual_abatement,
            cac_rate=c.korv_pay_cac_rate,
            irpp_brackets=Bracket._get_brackets('irpp', c) or PayrollParams().irpp_brackets,
            rav_grid=Bracket._get_brackets('rav', c),
            tdl_grid=Bracket._get_brackets('tdl', c),
        )

    @api.model
    def _korv_run_engine(self, company, base_salary, inputs=(), unpaid_days=0.0, advances=0.0):
        return compute_payslip(self._korv_params(company), base_salary, inputs, unpaid_days=unpaid_days,
                               month_days=company.korv_pay_month_days or 30.0, advances=advances)

    def action_compute(self):
        self._check_korv_scope()
        for slip in self:
            if slip.state != 'draft':
                raise UserError(_("Seuls les bulletins brouillon peuvent être recalculés."))
            inputs = [{'name': i.name, 'amount': i.amount, 'taxable': i.taxable, 'cnps': i.cnps}
                      for i in slip.input_ids]
            result = self._korv_run_engine(slip.company_id, slip.base_salary, inputs,
                                           unpaid_days=slip.unpaid_days, advances=slip.advances)
            vals = {f: result[f] for f in RESULT_FIELDS}
            vals['line_ids'] = [(5, 0, 0)] + [(0, 0, line) for line in result['lines']]
            slip.write(vals)
        return True

    def action_validate(self):
        drafts = self.filtered(lambda s: s.state == 'draft')
        drafts.action_compute()
        for slip in drafts:
            if not slip.number:
                slip.number = self.env['ir.sequence'].next_by_code('korv.payslip')
        drafts.write({'state': 'done'})
        # No automatic update of staffing costs from an unverified payroll engine.

    def action_mark_paid(self):
        self.filtered(lambda s: s.state == 'done').write({
            'state': 'paid', 'payment_date': fields.Date.context_today(self)})

    def action_cancel(self):
        self.write({'state': 'cancel'})

    def action_draft(self):
        self.filtered(lambda s: s.state == 'cancel').write({'state': 'draft'})

    def unlink(self):
        if self.filtered(lambda s: s.state in ('done', 'paid')):
            raise UserError(_("Un bulletin validé ne peut pas être supprimé : annulez-le."))
        return super().unlink()

    def _korv_update_daily_cost(self):
        """Alimente le coût journalier du consultant (calcul de marge des missions)."""
        Employee = self.env['hr.employee']
        if 'korv_daily_cost' not in Employee._fields:
            return
        for slip in self:
            days = slip.company_id.korv_pay_working_days or 22.0
            slip.employee_id.sudo().korv_daily_cost = round(slip.employer_cost / days)

    def action_print(self):
        return self.env.ref('korv_hr_payroll_cm.action_report_korv_payslip').report_action(self)

    @api.model
    def _generate_for_period(self, period_start, employees=None):
        period_start = period_start.replace(day=1)
        period_end = period_start + relativedelta(months=1, days=-1)
        domain = [
            ('state', 'in', ('open', 'close')),
            ('date_start', '<=', period_end),
            '|', ('date_end', '=', False), ('date_end', '>=', period_start),
        ]
        if employees:
            domain.append(('employee_id', 'in', employees.ids))
        contracts = self.env['hr.contract'].search(domain)
        existing = self.search([('date_from', '=', period_start), ('employee_id', 'in', contracts.employee_id.ids)])
        todo = contracts.filtered(lambda c: c.employee_id not in existing.employee_id)
        slips = self.create([{
            'employee_id': c.employee_id.id,
            'contract_id': c.id,
            'company_id': (c.company_id or self.env.company).id,
            'date_from': period_start,
            'date_to': period_end,
            'base_salary': c.korv_base_gross,
            'input_ids': [(0, 0, dict(a._as_input(), from_contract=True)) for a in c.korv_allowance_ids],
        } for c in todo])
        slips.action_compute()
        return slips


class KorvPayslipInput(models.Model):
    _name = 'korv.payslip.input'
    _description = 'Élément variable de paie'
    _order = 'sequence, id'

    sequence = fields.Integer(default=10)
    payslip_id = fields.Many2one('korv.payslip', required=True, ondelete='cascade')
    currency_id = fields.Many2one(related='payslip_id.currency_id')
    name = fields.Char("Libellé", required=True)
    amount = fields.Monetary("Montant", required=True)
    taxable = fields.Boolean("Imposable", default=True)
    cnps = fields.Boolean("Soumis CNPS", default=True)
    from_contract = fields.Boolean("Issu du contrat", readonly=True)


class KorvPayslipLine(models.Model):
    _name = 'korv.payslip.line'
    _description = 'Ligne de bulletin'
    _order = 'sequence, id'

    payslip_id = fields.Many2one('korv.payslip', required=True, ondelete='cascade')
    currency_id = fields.Many2one(related='payslip_id.currency_id')
    sequence = fields.Integer()
    code = fields.Char("Code")
    name = fields.Char("Rubrique")
    category = fields.Selection([
        ('gross', 'Gains'),
        ('total', 'Total'),
        ('deduction', 'Retenue salariale'),
        ('employer', 'Charge patronale'),
    ], string="Catégorie")
    base = fields.Monetary("Base")
    rate = fields.Float("Taux (%)", digits=(5, 3))
    amount = fields.Monetary("Montant")
