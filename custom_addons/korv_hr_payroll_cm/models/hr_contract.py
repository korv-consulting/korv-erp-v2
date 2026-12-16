from odoo import fields, models


class HrContract(models.Model):
    _inherit = 'hr.contract'

    korv_base_gross = fields.Monetary('Base brute paie CM confirmée', help='Saisie explicite après contrôle RH : ne reprend pas automatiquement le salaire net historique.')
    korv_allowance_ids = fields.One2many('korv.contract.allowance', 'contract_id', "Primes et indemnités fixes")
    korv_cnps_number = fields.Char(related='employee_id.ssnid', string="N° assuré CNPS", readonly=False)
    korv_estimated_net = fields.Monetary("Net mensuel estimé", compute='_compute_korv_estimate')
    korv_estimated_cost = fields.Monetary("Coût employeur estimé", compute='_compute_korv_estimate')

    def _compute_korv_estimate(self):
        Payslip = self.env['korv.payslip']
        for contract in self:
            if not contract.korv_base_gross or contract.company_id.country_id.code != 'CM' or contract.company_id.currency_id.name != 'XAF':
                contract.korv_estimated_net = contract.korv_estimated_cost = 0.0
                continue
            inputs = [a._as_input() for a in contract.korv_allowance_ids]
            result = Payslip._korv_run_engine(contract.company_id or self.env.company, contract.korv_base_gross, inputs)
            contract.korv_estimated_net = result['net']
            contract.korv_estimated_cost = result['employer_cost']


class KorvContractAllowance(models.Model):
    _name = 'korv.contract.allowance'
    _description = 'Prime / indemnité contractuelle'
    _order = 'sequence, id'

    sequence = fields.Integer(default=10)
    contract_id = fields.Many2one('hr.contract', required=True, ondelete='cascade')
    currency_id = fields.Many2one(related='contract_id.currency_id')
    name = fields.Char("Libellé", required=True)
    amount = fields.Monetary("Montant mensuel", required=True)
    taxable = fields.Boolean("Imposable (IRPP)", default=True)
    cnps = fields.Boolean("Soumis CNPS", default=True)

    def _as_input(self):
        self.ensure_one()
        return {'name': self.name, 'amount': self.amount, 'taxable': self.taxable, 'cnps': self.cnps}
