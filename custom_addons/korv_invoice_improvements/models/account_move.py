from odoo import models, fields

class AccountMove(models.Model):
    _inherit = 'account.move'
    
    invoice_title = fields.Char(string="Titre", help="Titre principal de la facture")
    invoice_subject = fields.Char(string="Objet", help="Objet ou motif de la facture")
