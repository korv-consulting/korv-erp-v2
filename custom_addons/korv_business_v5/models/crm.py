from datetime import datetime, time
from dateutil.relativedelta import relativedelta
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError

RELATIONSHIPS = [('prospect', 'Prospect'), ('qualified', 'Prospect qualifié'),
                 ('client', 'Client actif'), ('inactive', 'Client à réactiver'), ('partner', 'Partenaire')]

class Partner(models.Model):
    _inherit = 'res.partner'

    korv_relationship = fields.Selection(RELATIONSHIPS, string='Relation commerciale', index=True, tracking=True)
    korv_potential = fields.Monetary(string='Potentiel annuel estimé', currency_field='korv_currency_id')
    korv_currency_id = fields.Many2one('res.currency', string='Devise du potentiel', default=lambda s:s.env.company.currency_id)
    korv_portfolio_note = fields.Text('Stratégie de compte / décideurs')
    korv_lead_count = fields.Integer(compute='_korv_counts', string='Opportunités')
    korv_order_count = fields.Integer(compute='_korv_counts', string='Devis / commandes')
    korv_invoice_count = fields.Integer(compute='_korv_counts', string='Factures clients')
    korv_assignment_count = fields.Integer(compute='_korv_counts', string='Missions')

    def _korv_domains(self):
        self.ensure_one()
        base = [('company_id', '=', self.env.company.id)]
        partner = [('partner_id', 'child_of', self.commercial_partner_id.id)]
        return {
            'crm.lead': base + partner + [('type', '=', 'opportunity')],
            'sale.order': base + partner,
            'account.move': base + partner + [('move_type', 'in', ['out_invoice', 'out_refund'])],
            'korv.assignment': base + partner,
        }

    @api.depends_context('uid', 'company')
    def _korv_counts(self):
        for p in self:
            domains = p._korv_domains()
            for model, field in [('crm.lead', 'korv_lead_count'), ('sale.order', 'korv_order_count'),
                                 ('account.move', 'korv_invoice_count'), ('korv.assignment', 'korv_assignment_count')]:
                m = self.env[model]
                p[field] = m.search_count(domains[model]) if m.check_access_rights('read', raise_exception=False) else 0

    def _korv_open(self, model, title):
        self.ensure_one()
        self.check_access_rights('read'); self.check_access_rule('read')
        self.env[model].check_access_rights('read')
        return {'type': 'ir.actions.act_window', 'name': title, 'res_model': model,
                'view_mode': 'tree,form', 'views': [(False, 'tree'), (False, 'form')],
                'domain': self._korv_domains()[model],
                'context': {'default_partner_id': self.id, 'default_company_id': self.env.company.id}}

    def action_korv_leads(self):
        return self._korv_open('crm.lead', _('Opportunités du compte'))
    def action_korv_orders(self):
        return self._korv_open('sale.order', _('Devis et commandes du compte'))
    def action_korv_invoices(self):
        return self._korv_open('account.move', _('Factures du compte'))
    def action_korv_assignments(self):
        return self._korv_open('korv.assignment', _('Missions du compte'))


class SalesTarget(models.Model):
    _inherit = 'korv.sales.target'
    _rec_name = 'korv_label'

    korv_label = fields.Char(compute='_compute_korv_label', string='Objectif')
    company_id = fields.Many2one(string='Société')
    user_id = fields.Many2one(string='Commercial')
    month = fields.Date(string='Mois')
    target_leads = fields.Integer('Opportunités à créer')
    target_quotes = fields.Integer('Devis à créer')
    target_won = fields.Integer('Opportunités à gagner')
    target_meetings = fields.Integer('Rendez-vous à réaliser')
    meetings_verified = fields.Integer('Rendez-vous réalisés (contrôlés)', help='Saisie du responsable sur justificatif ; non déduit des activités supprimées.')
    verification_note = fields.Text('Justification des rendez-vous')
    weight_orders = fields.Float('Poids commandes', default=50)
    weight_leads = fields.Float('Poids opportunités', default=15)
    weight_quotes = fields.Float('Poids devis', default=15)
    weight_won = fields.Float('Poids gains', default=15)
    weight_meetings = fields.Float('Poids rendez-vous', default=5)
    actual_leads = fields.Integer('Opportunités créées', compute='_compute_korv_metrics')
    actual_quotes = fields.Integer('Devis créés', compute='_compute_korv_metrics')
    actual_won = fields.Integer('Opportunités gagnées', compute='_compute_korv_metrics')
    korv_score = fields.Float('Score pondéré (%)', compute='_compute_korv_metrics')

    @api.depends('month', 'user_id', 'company_id')
    def _compute_korv_label(self):
        for r in self:
            r.korv_label = '%s — %s' % (r.user_id.name or '', r.month.strftime('%m/%Y') if r.month else '')

    @api.constrains('target_leads','target_quotes','target_won','target_meetings','meetings_verified','verification_note',
                    'weight_orders','weight_leads','weight_quotes','weight_won','weight_meetings')
    def _check_korv_metrics(self):
        for r in self:
            vals = [r.target_leads,r.target_quotes,r.target_won,r.target_meetings,r.meetings_verified,
                    r.weight_orders,r.weight_leads,r.weight_quotes,r.weight_won,r.weight_meetings]
            if min(vals) < 0 or max(vals[5:]) > 100:
                raise ValidationError(_('Objectifs et pondérations doivent être positifs ; poids maximum 100.'))
            if r.meetings_verified and not r.verification_note:
                raise ValidationError(_('Justifiez le nombre de rendez-vous contrôlés.'))
            if not any(w > 0 and t > 0 for w,t in [(r.weight_orders,r.target),(r.weight_leads,r.target_leads),
                            (r.weight_quotes,r.target_quotes),(r.weight_won,r.target_won),(r.weight_meetings,r.target_meetings)]):
                raise ValidationError(_('Au moins un objectif actif doit avoir un poids positif.'))

    @api.depends('month','user_id','company_id','target','target_leads','target_quotes','target_won','target_meetings',
                 'meetings_verified','weight_orders','weight_leads','weight_quotes','weight_won','weight_meetings')
    @api.depends_context('uid','company')
    def _compute_korv_metrics(self):
        for r in self:
            r.actual_leads = r.actual_quotes = r.actual_won = 0
            r.korv_score = 0
            if not r.month or not r.user_id or not r.company_id:
                continue
            start = datetime.combine(r.month, time.min); end = start + relativedelta(months=1)
            domain = [('company_id','=',r.company_id.id),('user_id','=',r.user_id.id)]
            leads = self.env['crm.lead'].with_context(active_test=False).with_company(r.company_id)
            orders = self.env['sale.order'].with_company(r.company_id)
            if leads.check_access_rights('read', raise_exception=False):
                r.actual_leads = leads.search_count(domain + [('type','=','opportunity'),('create_date','>=',start),('create_date','<',end)])
                r.actual_won = leads.search_count(domain + [('type','=','opportunity'),('stage_id.is_won','=',True),('active','=',True),('date_closed','>=',start),('date_closed','<',end)])
            if orders.check_access_rights('read', raise_exception=False):
                r.actual_quotes = orders.search_count(domain + [('state','!=','cancel'),('create_date','>=',start),('create_date','<',end)])
            metrics = [(r.actual,r.target,r.weight_orders),(r.actual_leads,r.target_leads,r.weight_leads),
                       (r.actual_quotes,r.target_quotes,r.weight_quotes),(r.actual_won,r.target_won,r.weight_won),
                       (r.meetings_verified,r.target_meetings,r.weight_meetings)]
            weights = sum(w for a,t,w in metrics if t > 0)
            r.korv_score = 100*sum(min(a/t,1)*w for a,t,w in metrics if t>0)/weights if weights else 0

class SaleOrder(models.Model):
    _inherit = 'sale.order'
    korv_document_kind = fields.Selection([('quote','Devis'),('proposal','Proposition commerciale'),('proforma','Proforma')], default='quote', string='Type de document')
    korv_proposal_context = fields.Text('Contexte et besoin')
    korv_proposal_scope = fields.Text('Périmètre et méthodologie')
    korv_proposal_deliverables = fields.Text('Livrables et calendrier')
    korv_proposal_terms = fields.Text('Hypothèses et conditions')

    def action_korv_proposal(self):
        self.check_access_rights('read'); self.check_access_rule('read')
        return self.env.ref('korv_business_v5.report_proposal_action').report_action(self)
