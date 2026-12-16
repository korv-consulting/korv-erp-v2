from odoo import api, fields, models, _

class HRLeaveType(models.Model):
    # CHANGER '_name' PAR '_inherit' POUR NE PAS ÉCRASER LE MODÈLE NATIF
    _inherit = "hr.leave.type"

    slug = fields.Char(
        string='Slug', 
        tracking=True, 
        help="Champ technique pour les références internes, généré automatiquement à partir du nom."
    )
    # Le champ active est déjà géré par Odoo s'il existe, mais vous pouvez redéfinir sa valeur par défaut
    active = fields.Boolean(default=True)