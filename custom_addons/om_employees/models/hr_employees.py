from odoo import api, fields, models


class HREmployees(models.Model):
    _inherit = 'hr.employee'

    # Matricule unique, attribué automatiquement (auparavant tout le monde avait 1000)
    matricule = fields.Integer(string="Matricule", copy=False, tracking=True)
    korv_legacy_matricule = fields.Integer(string="Ancien matricule", readonly=True, copy=False)
    family_link_id = fields.Many2one('hr.family_link', string="Lien de parenté", tracking=True)
    emergency_contact = fields.Char("Nom", tracking=True)
    emergency_phone = fields.Char("Téléphone", tracking=True)
    emergency_contact2 = fields.Char("Nom", tracking=True)
    emergency_phone2 = fields.Char("Téléphone", tracking=True)
    family_link_id2 = fields.Many2one('hr.family_link', string="Lien de parenté", tracking=True)
    pdf_documents = fields.Many2many('ir.attachment', string='Documents PDF', domain="[('mimetype', '=', 'application/pdf')]")

    # Date d'embauche (calcul ancienneté / droits à congés)
    joining_date = fields.Date(string="Date d'embauche", default=fields.Date.today, tracking=True)

    allocation_ids = fields.One2many(
        comodel_name='hr.leave.allocation',
        inverse_name='employee_id',
        string='Allocations de congés',
        domain=[('state', '=', 'validate')],
    )

    _sql_constraints = [
        ('korv_matricule_unique', 'unique(matricule, company_id)', "Ce matricule est déjà attribué."),
    ]

    @api.model
    def _korv_next_matricule(self):
        self.env.cr.execute("SELECT pg_advisory_xact_lock(174001)")
        self.env.cr.execute("SELECT GREATEST(COALESCE(MAX(matricule), 999), 999) FROM hr_employee")
        return self.env.cr.fetchone()[0] + 1

    @api.model_create_multi
    def create(self, vals_list):
        next_number = None
        for vals in vals_list:
            if not vals.get('matricule'):
                if next_number is None:
                    next_number = self._korv_next_matricule()
                vals['matricule'] = next_number
                next_number += 1
        return super().create(vals_list)
