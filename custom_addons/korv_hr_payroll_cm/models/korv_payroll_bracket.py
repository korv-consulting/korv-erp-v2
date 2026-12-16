from odoo import api, fields, models


class KorvPayrollBracket(models.Model):
    _name = 'korv.payroll.bracket'
    _description = 'Barème de paie (IRPP, RAV, TDL)'
    _order = 'bracket_type, lower_bound'

    bracket_type = fields.Selection([
        ('irpp', 'IRPP (annuel, taux %)'),
        ('rav', 'Redevance audiovisuelle (mensuel, montant fixe)'),
        ('tdl', 'Taxe de développement local (mensuel, montant fixe)'),
    ], string="Barème", required=True)
    company_id = fields.Many2one('res.company', "Société", help="Vide = barème commun à toutes les sociétés.")
    currency_id = fields.Many2one('res.currency', default=lambda s: s.env.company.currency_id)
    lower_bound = fields.Monetary("Strictement au-dessus de", required=True)
    upper_bound = fields.Monetary("Jusqu'à (inclus)", help="Vide = pas de plafond.")
    rate = fields.Float("Taux (%)", help="Pour l'IRPP uniquement.")
    amount = fields.Monetary("Montant fixe", help="Pour la RAV et la TDL.")
    active = fields.Boolean(default=True)

    @api.model
    def _get_brackets(self, bracket_type, company):
        domain = [('bracket_type', '=', bracket_type)]
        records = self.search(domain + [('company_id', '=', company.id)])
        if not records:
            records = self.search(domain + [('company_id', '=', False)])
        value = 'rate' if bracket_type == 'irpp' else 'amount'
        return [(r.lower_bound, r.upper_bound or None, r[value]) for r in records.sorted('lower_bound')]
