from odoo import fields, models

class ResPartnerBank(models.Model):
    _inherit = 'res.partner.bank'

    bank_branch_code = fields.Char(string="Code guichet", size=10)
    rib_key = fields.Char(string="Clé RIB", size=10)
    korv_bank_code = fields.Char(string="Code banque", size=15)
