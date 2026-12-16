from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    korv_payroll_enabled = fields.Boolean('Activer le moteur de paie (recette)', default=False, groups='base.group_system')

    korv_pay_cnps_ceiling = fields.Monetary("Plafond CNPS mensuel", default=750000)
    korv_pay_cnps_employee_rate = fields.Float("CNPS pension - salarié (%)", default=4.2, digits=(5, 3))
    korv_pay_cnps_pvid_employer_rate = fields.Float("CNPS pension - employeur (%)", default=4.2, digits=(5, 3))
    korv_pay_cnps_pf_rate = fields.Float("CNPS prestations familiales (%)", default=7.0, digits=(5, 3))
    korv_pay_cnps_at_rate = fields.Float("CNPS accidents du travail (%)", default=1.75, digits=(5, 3),
                                         help="1,75 % (groupe A), 2,5 % (groupe B) ou 5 % (groupe C) selon le risque.")
    korv_pay_cfc_employee_rate = fields.Float("Crédit foncier - salarié (%)", default=1.0, digits=(5, 3))
    korv_pay_cfc_employer_rate = fields.Float("Crédit foncier - employeur (%)", default=1.5, digits=(5, 3))
    korv_pay_fne_rate = fields.Float("FNE - employeur (%)", default=1.0, digits=(5, 3))
    korv_pay_irpp_threshold = fields.Monetary("Seuil mensuel de retenue IRPP", default=62000)
    korv_pay_professional_abatement = fields.Float("Abattement frais professionnels (%)", default=30.0)
    korv_pay_annual_abatement = fields.Monetary("Abattement annuel IRPP", default=500000)
    korv_pay_cac_rate = fields.Float("Centimes additionnels communaux (%)", default=10.0)
    korv_pay_month_days = fields.Float("Base de jours par mois (prorata absences)", default=30.0)
    korv_pay_working_days = fields.Float("Jours ouvrés par mois (coût journalier)", default=22.0)
