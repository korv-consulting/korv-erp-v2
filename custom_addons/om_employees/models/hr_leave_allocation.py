from odoo import models, fields, api

class HrLeaveAllocation(models.Model):
    _inherit = 'hr.leave.allocation'

    # Champ calculé explicite pour les jours pris
    custom_leaves_taken = fields.Float(
        string="Jours pris (Calculé)",
        compute="_compute_custom_leaves_taken",
        digits=(16, 2)
    )

    # Champ des jours restants (Alloués - Pris)
    custom_leaves_remaining = fields.Float(
        string="Jours restants",
        compute="_compute_allocation_balances",
        digits=(16, 2),
        help="Solde restant sur cette allocation (Jours alloués - Jours pris)"
    )

    @api.depends('employee_id', 'holiday_status_id', 'state', 'date_from', 'date_to')
    def _compute_custom_leaves_taken(self):
        for allocation in self:
            if not allocation.employee_id or not allocation.holiday_status_id:
                allocation.custom_leaves_taken = 0.0
                continue

            # Domaine pour chercher les demandes de congés validées de l'employé
            domain = [
                ('employee_id', '=', allocation.employee_id.id),
                ('holiday_status_id', '=', allocation.holiday_status_id.id),
                ('state', '=', 'validate'),  # Uniquement les congés validés
            ]

            # Prise en compte de la période de l'allocation si elle existe
            if allocation.date_from:
                domain.append(('request_date_from', '>=', allocation.date_from))
            if allocation.date_to:
                domain.append(('request_date_to', '<=', allocation.date_to))

            # Somme des jours pris
            leaves = self.env['hr.leave'].search(domain)
            allocation.custom_leaves_taken = sum(leaves.mapped('number_of_days'))


    @api.depends('number_of_days', 'employee_id', 'holiday_status_id', 'state', 'date_from', 'date_to')
    def _compute_allocation_balances(self):
        for allocation in self:
            if not allocation.employee_id or not allocation.holiday_status_id:
                allocation.custom_leaves_taken = 0.0
                allocation.custom_leaves_remaining = 0.0
                continue

            # Domaine pour récupérer les congés pris et validés de cet employé pour ce type de congé
            domain = [
                ('employee_id', '=', allocation.employee_id.id),
                ('holiday_status_id', '=', allocation.holiday_status_id.id),
                ('state', '=', 'validate'),  # Prise en compte des congés validés uniquement
            ]

            # Filtrage par période si l'allocation a des dates limites
            if allocation.date_from:
                domain.append(('request_date_from', '>=', allocation.date_from))
            if allocation.date_to:
                domain.append(('request_date_to', '<=', allocation.date_to))

            # Calcul des jours pris
            leaves = self.env['hr.leave'].search(domain)
            taken_days = sum(leaves.mapped('number_of_days'))

            # Affectation des valeurs
            allocation.custom_leaves_taken = taken_days
            # Solde = Jours alloués (number_of_days) - Jours pris
            allocation.custom_leaves_remaining = allocation.number_of_days - taken_days