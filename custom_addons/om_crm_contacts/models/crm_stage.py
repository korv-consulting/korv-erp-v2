from odoo import fields, models


class CrmStage(models.Model):
    _inherit = 'crm.stage'

    active = fields.Boolean(default=True)
    korv_reminder_days = fields.Integer(
        string="Délai de relance (jours)",
        default=14,
        help="Nombre de jours sans interaction au-delà duquel une relance est demandée. 0 = pas de relance.",
    )
    korv_require_amount = fields.Boolean(
        string="Montant estimé obligatoire",
        help="Bloque l'enregistrement si le montant estimé de l'affaire est vide à cette étape.",
    )
