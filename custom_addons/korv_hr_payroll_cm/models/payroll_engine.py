"""Moteur de calcul de la paie camerounaise, indépendant d'Odoo (testable seul).

Tous les montants sont en FCFA (XAF) mensuels, arrondis à l'unité.
Les taux sont en pourcentage (4.2 = 4,2 %). Les barèmes sont fournis par l'appelant :
    irpp_brackets : [(borne_basse_annuelle, borne_haute_annuelle_ou_None, taux_%), ...]
    rav_grid / tdl_grid : [(borne_basse_mensuelle, borne_haute_mensuelle_ou_None, montant_fixe), ...]
"""
import math
from dataclasses import dataclass, field


@dataclass
class PayrollParams:
    cnps_ceiling: float = 750000.0
    cnps_employee_rate: float = 4.2
    cnps_pvid_employer_rate: float = 4.2
    cnps_pf_rate: float = 7.0
    cnps_at_rate: float = 1.75
    cfc_employee_rate: float = 1.0
    cfc_employer_rate: float = 1.5
    fne_rate: float = 1.0
    irpp_threshold: float = 62000.0
    professional_abatement: float = 30.0
    annual_abatement: float = 500000.0
    cac_rate: float = 10.0
    irpp_brackets: list = field(default_factory=lambda: [
        (0, 2000000, 10.0), (2000000, 3000000, 15.0), (3000000, 5000000, 25.0), (5000000, None, 35.0)])
    rav_grid: list = field(default_factory=list)
    tdl_grid: list = field(default_factory=list)


def _r(value):
    """Arrondi commercial à l'unité (le FCFA n'a pas de centimes)."""
    return float(math.floor(value + 0.5))


def progressive_tax(amount, brackets):
    tax = 0.0
    for low, high, rate in brackets:
        if amount <= low:
            break
        top = amount if high is None else min(amount, high)
        tax += (top - low) * rate / 100.0
    return tax


def grid_amount(amount, grid):
    for low, high, fixed in grid:
        if amount > low and (high is None or amount <= high):
            return float(fixed)
    return 0.0


def compute_payslip(params, base_salary, inputs=(), unpaid_days=0.0, month_days=30.0, advances=0.0):
    """Calcule un bulletin.

    inputs : itérable de dict {name, amount, taxable (bool), cnps (bool)} - primes, indemnités, HS.
    Retourne un dict de totaux + une liste de lignes affichables.
    """
    p = params
    prorated_base = _r(base_salary * max(month_days - unpaid_days, 0.0) / month_days) if month_days else base_salary
    lines = [('BASE', "Salaire de base", base_salary, None, prorated_base, 'gross')]
    if unpaid_days:
        lines[0] = ('BASE', "Salaire de base (%s j. d'absence non payée)" % unpaid_days, base_salary, None,
                    prorated_base, 'gross')

    gross = prorated_base
    taxable = prorated_base
    cnps_base = prorated_base
    for item in inputs:
        amount = _r(item.get('amount') or 0.0)
        if not amount:
            continue
        gross += amount
        if item.get('taxable', True):
            taxable += amount
        if item.get('cnps', True):
            cnps_base += amount
        lines.append(('INPUT', item.get('name') or "Prime", None, None, amount, 'gross'))
    lines.append(('GROSS', "SALAIRE BRUT", None, None, gross, 'total'))

    capped = min(cnps_base, p.cnps_ceiling)
    cnps_ee = _r(capped * p.cnps_employee_rate / 100.0)

    below = taxable < p.irpp_threshold
    if below:
        annual_base = irpp = cac = cfc_ee = 0.0
    else:
        annual_base = taxable * 12 * (1 - p.professional_abatement / 100.0) - cnps_ee * 12 - p.annual_abatement
        annual_base = max(math.floor(annual_base / 1000.0) * 1000.0, 0.0)
        irpp = _r(progressive_tax(annual_base, p.irpp_brackets) / 12.0)
        cac = _r(irpp * p.cac_rate / 100.0)
        cfc_ee = _r(taxable * p.cfc_employee_rate / 100.0)
    rav = grid_amount(taxable, p.rav_grid)
    tdl = grid_amount(prorated_base, p.tdl_grid)

    deductions = [
        ('CNPS', "Pension vieillesse CNPS (salarié)", capped, p.cnps_employee_rate, cnps_ee),
        ('IRPP', "IRPP", annual_base, None, irpp),
        ('CAC', "Centimes additionnels communaux", irpp, p.cac_rate, cac),
        ('CFC', "Crédit foncier (salarié)", taxable, p.cfc_employee_rate, cfc_ee),
        ('RAV', "Redevance audiovisuelle", taxable, None, rav),
        ('TDL', "Taxe de développement local", prorated_base, None, tdl),
    ]
    if advances:
        deductions.append(('ADV', "Avances / acomptes", None, None, _r(advances)))
    total_ded = 0.0
    for code, name, base, rate, amount in deductions:
        if amount:
            lines.append((code, name, base, rate, -amount, 'deduction'))
            total_ded += amount
    net = gross - total_ded
    lines.append(('NET', "NET À PAYER", None, None, net, 'total'))

    pvid_er = _r(capped * p.cnps_pvid_employer_rate / 100.0)
    pf = _r(capped * p.cnps_pf_rate / 100.0)
    at = _r(cnps_base * p.cnps_at_rate / 100.0)
    cfc_er = _r(taxable * p.cfc_employer_rate / 100.0)
    fne = _r(taxable * p.fne_rate / 100.0)
    employer = [
        ('ER_PVID', "Pension vieillesse CNPS (employeur)", capped, p.cnps_pvid_employer_rate, pvid_er),
        ('ER_PF', "Prestations familiales CNPS", capped, p.cnps_pf_rate, pf),
        ('ER_AT', "Accidents du travail CNPS", cnps_base, p.cnps_at_rate, at),
        ('ER_CFC', "Crédit foncier (employeur)", taxable, p.cfc_employer_rate, cfc_er),
        ('ER_FNE', "Fonds national de l'emploi", taxable, p.fne_rate, fne),
    ]
    employer_total = 0.0
    for code, name, base, rate, amount in employer:
        if amount:
            lines.append((code, name, base, rate, amount, 'employer'))
            employer_total += amount

    return {
        'base_salary_prorated': prorated_base,
        'gross': gross,
        'taxable_gross': taxable,
        'cnps_base': cnps_base,
        'cnps_employee': cnps_ee,
        'irpp_annual_base': annual_base,
        'irpp': irpp,
        'cac': cac,
        'cfc_employee': cfc_ee,
        'rav': rav,
        'tdl': tdl,
        'advances': _r(advances),
        'total_deductions': total_ded,
        'net': net,
        'employer_contributions': employer_total,
        'employer_cost': gross + employer_total,
        'lines': [
            {'code': c, 'name': n, 'base': b or 0.0, 'rate': r or 0.0, 'amount': a, 'category': cat, 'sequence': i}
            for i, (c, n, b, r, a, cat) in enumerate(lines, start=1)
        ],
    }
