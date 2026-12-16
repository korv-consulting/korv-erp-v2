from datetime import timedelta
import logging

from odoo import _, api, fields, models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

# Pas de synchronisation CRM vers les contacts en dehors du comportement natif Odoo.

class CrmLead(models.Model):
    _inherit = 'crm.lead'

    department_id = fields.Many2one('hr.department', string="Département assigné", tracking=True)

    employee_id = fields.Many2one('hr.employee', string="Employé assigné", domain="[('department_id', '=', department_id)]", tracking=True)

    interested_service = fields.Char(string="Produit / service d’intérêt", tracking=True)

    stage_name = fields.Char(related='stage_id.name', store=False)

    activity_area_id = fields.Many2one('crm.activity_area', string="Secteur d'activité", tracking=True)

    company_size_id = fields.Many2one('crm.company_size', string="Taille de l'entreprise", tracking=True)

    company_revenue = fields.Float(string="Chiffre d'affaire", tracking=True)
    
    company_creation_date = fields.Date(string="Date de création de l'entreprise", tracking=True)

    number_of_employees = fields.Selection([('1-10', '1 - 10'), ('11-50', '11 - 50'), ('51-200', '51 - 200'),  ('201-500', '201 - 500'), ('501-1000', '501 - 1 000'), ('1 001-5 000', '1 001 - 5 000'), ('5 001-10 000', '5 001 - 10 000'), ('more10k', '+ 10 000')], string="Nombre d’employés", tracking=True)

    email_from2 = fields.Char(string="E-mail 2", tracking=True)
    phone2 = fields.Char(string="Téléphone 2", tracking=True)

    # Fields for Lead qualification
    perceived_interest_level = fields.Selection([('low', 'Faible'), ('medium', 'Moyen'), ('high', 'Fort')], string='Niveau d\'intérêt perçu', tracking=True)
    perceived_urgency_level = fields.Selection([('low', 'Faible'), ('medium', 'Moyen'), ('high', 'Fort')], string='Niveau d\'urgence perçu', tracking=True)
    lead_status = fields.Selection([('new', 'Nouveau'), ('to_qualify', 'A Qualifier'), ('rejected', 'Rejeté')], string='Statut du Lead', tracking=True)
    has_consent_contact = fields.Boolean(string="Consentement pour contact", tracking=True)

    #Fields for contact management
    contact_email = fields.Char(string="Email", tracking=True)
    contact_name2 = fields.Char(string="Nom du contact", tracking=True)
    contact_email2 = fields.Char(string="Email", tracking=True)
    mobile2 = fields.Char(string="Mobile", tracking=True)
    title2_id = fields.Many2one('res.partner.title', string="Titre", tracking=True)
    function2 = fields.Char(string="Poste du contact", tracking=True)


    # Fields for Prospect management
    estimated_budget = fields.Float(string="Budget estimé", tracking=True)
    budget_available = fields.Selection([('yes', 'Oui'), ('no', 'Non'), ('unknown', 'Inconnu')], string="Budget disponible", tracking=True)
    decision_target_date = fields.Date(string="Date cible de décision", tracking=True)
    authority_level = fields.Selection([('decision_maker', 'Décideur'), ('influencer', 'Influenceur'), ('user', 'Utilisateur')], string="Niveau d'autorité", tracking=True)
    next_action = fields.Char(string="Prochaine action", tracking=True)
    next_action_date = fields.Date(string="Date de la prochaine action", tracking=True)

    # Fields for Confirmed Needs management
    needs_validated = fields.Boolean(string="Besoin validé", tracking=True)
    functional_requirement_description = fields.Text(string="Description fonctionnelle du besoin", tracking=True)
    expected_business_value = fields.Text(string="Valeur métier attendue", tracking=True)
    confirmed_budget = fields.Boolean(string="Budget confirmé", tracking=True)
    budget_range_min = fields.Float(string="Fourchette budgétaire minimum", tracking=True)
    budget_range_max = fields.Float(string="Fourchette budgétaire maximum", tracking=True)
    desired_start_date = fields.Date(string="Date de démarrage souhaitée", tracking=True)
    decision_criteria = fields.Text(string="Critères de décision client", tracking=True)
    identified_risks = fields.Text(string="Risques identifiés", tracking=True)

    # Fields for Opportunity management
    opportunity_qualified = fields.Boolean(string="Opportunité qualifiée", tracking=True)
    estimated_deal_amount = fields.Float(string="Montant estimé de l’affaire", tracking=True)
    closing_probability = fields.Float(string="Probabilité de closing (%)", tracking=True)
    estimated_closing_date = fields.Date(string="Date de closing estimée", tracking=True)
    estimated_cost = fields.Float(string="Coût estimé", tracking=True)
    target_margin = fields.Float(string="Marge cible (%)", tracking=True)
    competition_present = fields.Boolean(string="Concurrence présente", tracking=True)
    internal_capacity_available = fields.Boolean(string="Capacité interne disponible", tracking=True)
    business_priority = fields.Selection([('low', 'Basse'), ('medium', 'Moyenne'), ('high', 'Haute')], string="Priorité business", tracking=True)


    #  Fields for Proposition management
    proposal_sent = fields.Boolean(string="Proposition envoyée", tracking=True)
    proposal_sent_date = fields.Date(string="Date d’envoi de l’offre", tracking=True)
    proposed_amount = fields.Float(string="Montant proposé", tracking=True)
    proposed_discount = fields.Float(string="Remise proposée (%)", tracking=True)
    offer_validity_date = fields.Date(string="Date de validité de l’offre", tracking=True)
    follow_up_date = fields.Date(string="Date de relance prévue", tracking=True)
    initial_client_feedback = fields.Text(string="Feedback initial client", tracking=True)

    # Fields for Negociation management
    negotiation_active = fields.Boolean(string="Négociation en cours", tracking=True)
    negotiated_points = fields.Selection([('price', 'Prix'), ('timeline', 'Délais'), ('scope', 'Scope'), ('payment', 'Paiement')], string="Points négociés", tracking=True)
    requested_discount = fields.Float(string="Remise demandée (%)", tracking=True)
    granted_discount = fields.Float(string="Remise accordée (%)", tracking=True)
    main_loss_risk = fields.Text(string="Risque principal de perte", tracking=True)
    updated_closing_probability = fields.Float(string="Probabilité mise à jour (%)", tracking=True)
    final_decision_expected_date = fields.Date(string="Date décision finale attendue", tracking=True)
    last_client_feedback = fields.Text(string="Dernier feedback client", tracking=True)
    internal_go_no_go = fields.Selection([('go', 'Go'), ('no_go', 'No Go')], string="Go / No Go interne", tracking=True)

    # Fields for Client management
    is_client_active = fields.Boolean(string="Client actif", tracking=True)
    contract_type_id = fields.Many2one('crm.contract_type', string="Type de contrat")
    contract_start_date = fields.Date(string="Date de démarrage")
    contract_duration_months = fields.Integer(string="Durée du contrat")
    contract_duration_unit = fields.Selection([('day', 'Jour(s)'), ('month', 'Mois'), ('year', 'An(s)')], default='month')
    signed_contract = fields.Boolean(string="Contrat signé?", tracking=True)
    signed_contract_date = fields.Date(string="Date de signature du contrat")
    contract_amount = fields.Float(string="Montant du contrat", tracking=True)

    # Fields for Loyalty management
    recurring_client = fields.Boolean(string="Client récurrent", tracking=True)
    satisfaction_rate = fields.Float(string="Taux de satisfaction", tracking=True)
    nps = fields.Float(string="NPS", tracking=True)
    renewal_planned = fields.Boolean(string="Renouvellement prévu", tracking=True)
    renewal_date = fields.Date(string="Date de renouvellement", tracking=True)
    customer_lifetime_value = fields.Float(string="Valeur vie client (CLV)", tracking=True)
    upsell_done = fields.Boolean(string="Upsell réalisé", tracking=True)
    cross_sell_done = fields.Boolean(string="Cross-sell réalisé", tracking=True)

    # ------------------------------------------------------------------
    # Suivi des relances
    # ------------------------------------------------------------------
    last_interaction_date = fields.Datetime(
        string="Dernière interaction",
        compute="_compute_last_interaction_date",
        store=True,
        help="Date du dernier message, note ou activité sur l'opportunité.",
    )
    need_activity_reminder = fields.Boolean(
        string="Relance nécessaire",
        default=False,
        index=True,
        help="Coché par la tâche planifiée quotidienne lorsque le délai de relance de l'étape est dépassé.",
    )
    days_since_last_stage_update = fields.Integer(
        string="Jours sans interaction",
        compute="_compute_days_since_last_stage_update",
    )
    has_activity = fields.Boolean(
        string="A au moins une activité ou interaction",
        compute="_compute_has_activity",
    )

    # Informations de perte (renseignées depuis l'assistant "Marquer perdu")
    loss_date = fields.Date(string="Date de perte", tracking=True)
    winning_competitor = fields.Char(string="Concurrent gagnant", tracking=True)
    price_gap = fields.Float(string="Écart prix", tracking=True)
    lessons_learned = fields.Text(string="Leçons apprises")
    future_recontact_possible = fields.Boolean(string="Recontact futur possible", tracking=True)
    potential_recontact_date = fields.Date(string="Date de recontact potentiel", tracking=True)

    @api.depends('message_ids.date', 'activity_ids.write_date')
    def _compute_last_interaction_date(self):
        for lead in self:
            dates = lead.message_ids.mapped('date') + lead.activity_ids.mapped('write_date')
            dates = [d for d in dates if d]
            lead.last_interaction_date = max(dates) if dates else lead.create_date

    def _compute_activity_reminders(self):
        """Active le drapeau de relance si le délai de l'étape est dépassé."""
        now = fields.Datetime.now()
        for lead in self:
            stage = lead.stage_id
            delay = stage.korv_reminder_days if stage else 0
            if (not stage or stage.is_won or lead.probability >= 100
                    or not lead.active or delay <= 0):
                reminder = False
            else:
                last = lead.last_interaction_date or lead.date_last_stage_update or lead.create_date
                reminder = bool(last and now >= last + timedelta(days=delay))
            if lead.need_activity_reminder != reminder:
                lead.need_activity_reminder = reminder

    @api.model
    def _cron_check_inactive_leads(self):
        """Tâche planifiée quotidienne : met à jour les drapeaux de relance."""
        leads = self.search([('active', '=', True), ('probability', '<', 100)])
        leads._compute_activity_reminders()
        # Une activité "À faire" pour le commercial, une seule fois par lead.
        todo = self.env.ref('mail.mail_activity_data_todo', raise_if_not_found=False)
        for lead in leads.filtered('need_activity_reminder'):
            if todo and lead.user_id and not lead.activity_ids:
                lead.activity_schedule(
                    'mail.mail_activity_data_todo',
                    summary=_("Relance commerciale à effectuer"),
                    user_id=(lead.user_id or self.env.user).id,
                )

    @api.constrains('expected_revenue', 'stage_id')
    def _check_estimated_deal_amount(self):
        for record in self:
            if (record.active and record.stage_id and record.stage_id.korv_require_amount
                    and record.expected_revenue <= 0):
                raise ValidationError(_(
                    "Le montant estimé de l'affaire doit être supérieur à 0 à l'étape « %s ».",
                    record.stage_id.name))

    @api.depends('last_interaction_date')
    def _compute_days_since_last_stage_update(self):
        now = fields.Datetime.now()
        for lead in self:
            last = lead.last_interaction_date
            lead.days_since_last_stage_update = (now - last).days if last else 0

    @api.depends('activity_ids', 'message_ids')
    def _compute_has_activity(self):
        for lead in self:
            # Notes / e-mails saisis par un humain (hors messages de suivi automatiques)
            has_done = any(msg.message_type in ('comment', 'email') for msg in lead.message_ids)
            lead.has_activity = bool(lead.activity_ids) or has_done
