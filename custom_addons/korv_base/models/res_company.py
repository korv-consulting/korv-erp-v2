from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    korv_cnps_employer_number = fields.Char("N° employeur CNPS")
    korv_tax_center = fields.Char("Centre des impôts de rattachement")
    korv_overdue_reminder_days = fields.Integer(
        "Relance factures échues après (jours)", default=7,
        help="Une activité de relance est créée pour le commercial quand une facture client "
             "reste impayée ce nombre de jours après son échéance.")
    korv_mission_alert_days = fields.Integer(
        "Alerte fin de mission (jours avant)", default=30)
