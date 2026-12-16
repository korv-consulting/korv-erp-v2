from odoo import api, fields, models, _
from odoo.exceptions import ValidationError


class HrJob(models.Model):
    _inherit = 'hr.job'

    korv_client_id = fields.Many2one('res.partner', "Client (mandat)", tracking=True,
                                     help="Renseigné quand le poste est un mandat de recrutement / staffing pour un client.")
    korv_mandate_type = fields.Selection([
        ('internal', 'Recrutement interne KORV'),
        ('placement', 'Recrutement pour le client (placement)'),
        ('staffing', 'Mise à disposition / intérim'),
    ], string="Type de mandat", default='internal', required=True)
    korv_fee_type = fields.Selection([
        ('percent', '% du salaire annuel brut'),
        ('fixed', 'Forfait'),
    ], string="Honoraires", default='percent')
    korv_fee_rate = fields.Float("Taux d'honoraires (%)", default=15.0)
    korv_fee_amount = fields.Monetary("Forfait d'honoraires", currency_field='korv_currency_id')
    korv_currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
    korv_deadline = fields.Date("Date limite du mandat")
    korv_sale_order_id = fields.Many2one('sale.order', "Commande client")

    @api.constrains('korv_client_id','korv_sale_order_id','company_id','korv_currency_id')
    def _korv_check_mandate(self):
        for job in self:
            order=job.korv_sale_order_id
            if order and (order.company_id!=job.company_id or order.partner_id.commercial_partner_id!=job.korv_client_id.commercial_partner_id or order.currency_id!=job.korv_currency_id):
                raise ValidationError(_('Le mandat doit correspondre au client, à la société et à la devise de la commande.'))
