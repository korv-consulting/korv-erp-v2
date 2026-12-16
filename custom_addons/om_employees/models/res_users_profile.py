from datetime import date
from odoo import api, fields, models, _


class ResUsersProfile(models.Model):
    _inherit = 'res.users'

    matricule = fields.Integer(string="Matricule", related='employee_id.matricule')
    # work_phone = fields.Char('Work Phone', related='employee_id.work_phone', store=True, readonly=False)
    family_link_id = fields.Many2one('hr.family_link', string="Lien de parenté", related='employee_id.family_link_id')
    emergency_contact = fields.Char("Nom", related='employee_id.emergency_contact')
    emergency_phone = fields.Char("Téléphone", related='employee_id.emergency_phone')
    emergency_contact2 = fields.Char("Nom", related='employee_id.emergency_contact2')
    emergency_phone2 = fields.Char("Téléphone", related='employee_id.emergency_phone2')
    family_link_id2 = fields.Many2one('hr.family_link', string="Lien de parenté", related='employee_id.family_link_id2')
    pdf_documents = fields.Many2many('ir.attachment', string='Documents PDF', domain="[('mimetype', '=', 'application/pdf')]", related='employee_id.pdf_documents')

    # Date d'embauche nécessaire pour le calcul des 2 ans d'ancienneté
    joining_date = fields.Date(string="Date d'embauche", related='employee_id.joining_date')

    # Relation vers les allocations de congés de l'employé
    allocation_ids = fields.One2many(
        comodel_name='hr.leave.allocation',
        inverse_name='employee_id',
        related='employee_id.allocation_ids',
        string='Allocations de congés',
        domain=[('state', '=', 'validate')]
    )

    # def _compute_phones(self):
    #     for employee in self:
    #         employee.work_phone = False
