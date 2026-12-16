from odoo import models, fields


class ResPartner(models.Model):
    _inherit = 'res.partner'

    nui = fields.Char(
        string='NUI',
        help='National Unique Identifier (Numéro d\'Identification Unique)'
    )
    rccm = fields.Char(
        string='RCCM',
        help='Trade Registry Number (Registre du Commerce et du Crédit Mobilier)'
    )
