from datetime import timedelta
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError

SERVICES = [('mad','MAD / Intérim'),('recruitment','Recrutement'),('training','Formation'),('it','Services IT'),('hr','Conseil RH / Paie'),('work','KORV Work'),('other','Autre')]

class Lead(models.Model):
    _inherit = 'crm.lead'

    korv_service = fields.Selection(SERVICES, string='Ligne de services', tracking=True, index=True)
    korv_weighted = fields.Monetary(string='Pipeline pondéré', compute='_compute_korv_weighted', store=True, currency_field='company_currency')
    korv_followup_status = fields.Selection([('missing','À planifier'),('late','En retard'),('today','Aujourd’hui'),('planned','Planifiée'),('closed','Clôturée')], compute='_compute_korv_followup', string='Suivi')

    @api.depends('expected_revenue','probability')
    def _compute_korv_weighted(self):
        for r in self:
            r.korv_weighted = r.expected_revenue * r.probability / 100

    @api.depends('next_action_date','activity_date_deadline','active','stage_id.is_won')
    def _compute_korv_followup(self):
        today = fields.Date.context_today(self)
        for r in self:
            dates = [d for d in (r.next_action_date, r.activity_date_deadline) if d]
            due = min(dates) if dates else False
            r.korv_followup_status = 'closed' if not r.active or r.stage_id.is_won else 'missing' if not due else 'late' if due < today else 'today' if due == today else 'planned'

    def action_korv_schedule(self):
        for r in self:
            if not r.active or r.stage_id.is_won or not r.user_id or not r.next_action_date or not r.next_action:
                raise UserError(_('Renseignez le commercial, la prochaine action et sa date sur une opportunité ouverte.'))
            typ = self.env.ref('mail.mail_activity_data_todo')
            existing = r.activity_ids.filtered(lambda a: a.activity_type_id == typ and a.summary == r.next_action and a.date_deadline == r.next_action_date and a.user_id == r.user_id)
            if not existing:
                r.activity_schedule('mail.mail_activity_data_todo', date_deadline=r.next_action_date, summary=r.next_action, user_id=r.user_id.id)
            # Une fois planifiée, seule l'activité native porte la date de suivi.
            r.write({'next_action': False, 'next_action_date': False})
        return True

    def action_korv_native(self):
        self.ensure_one()
        return {'type':'ir.actions.act_window','res_model':self._name,'res_id':self.id,'view_mode':'form','views':[(self.env.ref('crm.crm_lead_view_form').id,'form')],'target':'current'}

class SaleOrder(models.Model):
    _inherit = 'sale.order'

    korv_service = fields.Selection(SERVICES, string='Ligne de services', tracking=True, index=True)
    korv_cost_confirmed = fields.Boolean(string='Coûts estimés renseignés', groups='sales_team.group_sale_manager')
    korv_direct_cost = fields.Monetary(string='Coût direct estimé HT', tracking=True, groups='sales_team.group_sale_manager')
    korv_margin = fields.Monetary(string='Marge estimée HT', compute='_compute_korv_margin', store=True, groups='sales_team.group_sale_manager')
    korv_margin_rate = fields.Float(string='Marge / CA (%)', compute='_compute_korv_margin', store=True, groups='sales_team.group_sale_manager')

    @api.depends('amount_untaxed','korv_direct_cost','korv_cost_confirmed')
    def _compute_korv_margin(self):
        for r in self:
            r.korv_margin = r.amount_untaxed - r.korv_direct_cost if r.korv_cost_confirmed else 0
            r.korv_margin_rate = 100*r.korv_margin/r.amount_untaxed if r.amount_untaxed and r.korv_cost_confirmed else 0

    @api.constrains('korv_direct_cost','contract_start_date','contract_end_date')
    def _check_korv_terms(self):
        for r in self:
            if (self.env.user.has_group('sales_team.group_sale_manager') and r.korv_direct_cost < 0) or (r.contract_start_date and r.contract_end_date and r.contract_start_date > r.contract_end_date):
                raise ValidationError(_('Coût négatif ou dates contractuelles incohérentes.'))

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('opportunity_id') and not vals.get('korv_service'):
                vals['korv_service'] = self.env['crm.lead'].browse(vals['opportunity_id']).korv_service
        return super().create(vals_list)

    @api.onchange('opportunity_id')
    def _onchange_korv_opportunity(self):
        if self.opportunity_id:
            self.korv_service = self.opportunity_id.korv_service

class AccountMove(models.Model):
    _inherit = 'account.move'

    korv_collection_owner = fields.Many2one('res.users', string='Responsable recouvrement', tracking=True)
    korv_promise_date = fields.Date(string='Promesse de paiement', tracking=True)
    korv_collection_note = fields.Text(string='Commentaire recouvrement', tracking=True)

    def action_korv_collection(self):
        for r in self:
            if r.move_type != 'out_invoice' or r.state != 'posted' or r.currency_id.is_zero(r.amount_residual):
                raise UserError(_('La facture doit être comptabilisée et présenter un solde dû.'))
            owner = r.korv_collection_owner or r.invoice_user_id or self.env.user
            due = r.korv_promise_date or fields.Date.context_today(r)
            r._korv_create_activity(owner, due)
        return True

    def _korv_create_activity(self, owner, due):
        self.ensure_one()
        summary = _('KORV : relance de règlement')
        typ = self.env.ref('mail.mail_activity_data_todo')
        if not self.activity_ids.filtered(lambda a: a.activity_type_id == typ and a.summary == summary):
            self.activity_schedule('mail.mail_activity_data_todo', date_deadline=due, summary=summary, user_id=owner.id)

    @api.model
    def _cron_korv_collection(self):
        # Pas d'envoi automatique au client; activité interne uniquement.
        today = fields.Date.context_today(self)
        domain = [('move_type','=','out_invoice'),('state','=','posted'),('amount_residual','>',0),('invoice_date_due','<',today),('korv_collection_owner','!=',False), '|',('korv_promise_date','=',False),('korv_promise_date','<=',today)]
        for company in self.env.user.company_ids:
            for move in self.with_company(company).search(domain+[('company_id','=',company.id)], order='id'):
                owner = move.korv_collection_owner
                if company in owner.company_ids and owner.with_user(owner).has_group('account.group_account_invoice'):
                    move._korv_create_activity(owner,today)

class MonthlyService(models.Model):
    _name = 'korv.monthly.service'
    _description = 'Suivi mensuel de prestation KORV'
    _inherit = ['mail.thread','mail.activity.mixin']
    _check_company_auto = True
    _order = 'period desc, id desc'

    name = fields.Char(compute='_compute_name', store=True)
    order_id = fields.Many2one('sale.order', required=True, check_company=True, ondelete='restrict', tracking=True, domain="[('state','=','sale'),('company_id','=',company_id)]", string='Contrat / commande')
    company_id = fields.Many2one('res.company', required=True, default=lambda s:s.env.company, index=True)
    currency_id = fields.Many2one(related='company_id.currency_id', store=True)
    partner_id = fields.Many2one(related='order_id.partner_id', store=True)
    commercial_partner_id = fields.Many2one(related='partner_id.commercial_partner_id')
    service = fields.Selection(related='order_id.korv_service', store=True)
    period = fields.Date(required=True, default=lambda s:fields.Date.context_today(s).replace(day=1), tracking=True, string='Mois (1er jour)')
    headcount = fields.Integer(string='Effectif')
    hours = fields.Float(string='Heures normales')
    overtime = fields.Float(string='Heures supplémentaires')
    revenue = fields.Monetary(string='Prestation HT (devise société)', tracking=True)
    salary_cost = fields.Monetary(string='Coût salarial chargé', tracking=True)
    insurance_cost = fields.Monetary(string='Assurance')
    other_cost = fields.Monetary(string='Autres coûts directs')
    margin = fields.Monetary(compute='_compute_margin', store=True, string='Marge HT')
    margin_rate = fields.Float(compute='_compute_margin', store=True, string='Marge / CA (%)')
    invoice_ids = fields.Many2many('account.move', string='Factures liées', check_company=True, domain="[('move_type','=','out_invoice'),('company_id','=',company_id),('commercial_partner_id','=',commercial_partner_id)]")
    state = fields.Selection([('draft','Brouillon'),('validated','Validé')], default='draft', required=True, tracking=True)
    note = fields.Text(string='Observations / régularisations')
    _sql_constraints = [('unique_period','unique(order_id,period)','Une fiche par contrat et mois.' )]

    @api.depends('order_id.name','period')
    def _compute_name(self):
        for r in self:
            r.name = '%s / %s' % (r.order_id.name or '', r.period or '')

    @api.depends('revenue','salary_cost','insurance_cost','other_cost')
    def _compute_margin(self):
        for r in self:
            r.margin = r.revenue-r.salary_cost-r.insurance_cost-r.other_cost
            r.margin_rate = 100*r.margin/r.revenue if r.revenue else 0

    @api.constrains('period','headcount','hours','overtime','revenue','salary_cost','insurance_cost','other_cost','order_id','invoice_ids')
    def _check_values(self):
        for r in self:
            if r.period.day != 1 or min(r.headcount,r.hours,r.overtime,r.revenue,r.salary_cost,r.insurance_cost,r.other_cost)<0:
                raise ValidationError(_('Le mois commence le 1er ; les quantités et montants doivent être positifs ou nuls.'))
            if any(i.move_type!='out_invoice' or i.commercial_partner_id!=r.partner_id.commercial_partner_id for i in r.invoice_ids):
                raise ValidationError(_('Les factures doivent appartenir au même client.'))

    def action_validate(self):
        if not self.env.user.has_group('korv_pilotage.group_pilotage_manager'):
            raise UserError(_('Validation réservée aux responsables.'))
        for r in self:
            if r.order_id.state != 'sale':
                raise UserError(_('La commande doit être confirmée.'))
        self.write({'state':'validated'})

    def write(self, vals):
        if vals.get('state') == 'validated' and any(r.order_id.state != 'sale' for r in self):
            raise UserError(_('La commande doit être confirmée.'))
        if ('state' in vals or any(r.state=='validated' for r in self)) and not self.env.user.has_group('korv_pilotage.group_pilotage_manager'):
            raise UserError(_('Modification réservée au responsable après validation.'))
        return super().write(vals)

    @api.model_create_multi
    def create(self, vals_list):
        raise UserError(_('Le suivi mensuel historique est en lecture. Utilisez les CRA pour les nouvelles prestations.'))

    @api.ondelete(at_uninstall=False)
    def _unlink_validated(self):
        if any(r.state=='validated' for r in self):
            raise UserError(_('Une fiche validée ne peut pas être supprimée.'))


class Partner(models.Model):
    _inherit = 'res.partner'

    @api.onchange('name', 'email', 'nui', 'rccm')
    def _onchange_korv_duplicate_warning(self):
        self.ensure_one()
        from odoo.osv import expression
        domains = [[(key, '=ilike', self[key].strip())] for key in ('nui', 'rccm', 'email') if self[key] and self[key].strip()]
        if self.name and self.is_company:
            domains.append([('name', '=ilike', self.name.strip()), ('is_company', '=', True)])
        if not domains:
            return
        domain = expression.AND([expression.OR(domains), [('id', '!=', self._origin.id or 0)]])
        matches = self.env['res.partner'].with_context(active_test=False).search(domain, limit=5)
        if matches:
            return {'warning': {'title': _('Doublon potentiel'), 'message': _('Vérifiez les fiches existantes avant de créer ce contact : %s') % ', '.join(matches.mapped('display_name'))}}
