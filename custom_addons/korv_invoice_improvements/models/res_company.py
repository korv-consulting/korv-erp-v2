from odoo import models, fields, api, _
from odoo.exceptions import ValidationError


class ResCompany(models.Model):
    _inherit = 'res.company'

    nui = fields.Char(
        string='NUI',
        help='National Unique Identifier (Numéro d\'Identification Unique)'
    )
    rccm = fields.Char(
        string='RCCM',
        help='Trade Registry Number (Registre du Commerce et du Crédit Mobilier)'
    )
    phone_reception = fields.Char(
        string='Reception Phone',
        help='Main phone number for customer reception'
    )
    email_general = fields.Char(
        string='General Email',
        help='General contact email'
    )

    korv_invoice_services = fields.Text(string="Domaines d’intervention (factures)", help="Une activité par ligne, propre à cette société.")
    korv_invoice_legal = fields.Text(string="Mentions légales complémentaires (factures)")
    korv_invoice_bank_id = fields.Many2one('res.partner.bank', string="Compte de règlement par défaut (PDF)", domain="[('partner_id','=',partner_id)]")

    @api.constrains('korv_invoice_bank_id', 'partner_id')
    def _korv_check_invoice_bank(self):
        for company in self:
            if company.korv_invoice_bank_id and company.korv_invoice_bank_id.partner_id != company.partner_id:
                raise ValidationError(_('Le compte bancaire doit appartenir à la société émettrice.'))
