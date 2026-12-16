from datetime import datetime, time, timedelta
from odoo import api, fields, models, _
from odoo.exceptions import ValidationError
from odoo.osv import expression

class Dashboard(models.TransientModel):
    _name = 'korv.dashboard'
    _description = 'Cockpit de pilotage KORV'

    company_id = fields.Many2one('res.company', required=True, default=lambda s:s.env.company, domain=lambda s:[('id','in',s.env.companies.ids)])
    currency_id = fields.Many2one(related='company_id.currency_id')
    date_from = fields.Date(required=True, default=lambda s:fields.Date.context_today(s).replace(day=1))
    date_to = fields.Date(required=True, default=fields.Date.context_today)
    lead_count = fields.Integer(compute='_compute_kpis', string='Opportunités ouvertes')
    pipeline = fields.Monetary(compute='_compute_kpis', string='Pipeline brut')
    weighted = fields.Monetary(compute='_compute_kpis', string='Pipeline pondéré')
    late_leads = fields.Integer(compute='_compute_kpis', string='Relances échues')
    missing_leads = fields.Integer(compute='_compute_kpis', string='Actions à planifier')
    won_count = fields.Integer(compute='_compute_kpis', string='Gagnées sur la période')
    lost_count = fields.Integer(compute='_compute_kpis', string='Perdues sur la période')
    conversion = fields.Float(compute='_compute_kpis', string='Taux de gain (%)')
    quote_count = fields.Integer(compute='_compute_kpis', string='Devis ouverts')
    orders_amount = fields.Monetary(compute='_compute_kpis', string='Commandes confirmées HT')
    to_invoice = fields.Integer(compute='_compute_kpis', string='Commandes à facturer')
    expiring = fields.Integer(compute='_compute_kpis', string='Contrats à échéance sous 30 j')
    invoiced = fields.Monetary(compute='_compute_kpis', string='Facturé net HT', groups='account.group_account_invoice,account.group_account_readonly')
    receivable = fields.Monetary(compute='_compute_kpis', string='Créances factures TTC', groups='account.group_account_invoice,account.group_account_readonly')
    overdue = fields.Monetary(compute='_compute_kpis', string='Créances échues TTC', groups='account.group_account_invoice,account.group_account_readonly')
    overdue_count = fields.Integer(compute='_compute_kpis', string='Factures échues', groups='account.group_account_invoice,account.group_account_readonly')
    operational_revenue = fields.Monetary(compute='_compute_kpis', string='Prestations validées HT')
    operational_margin = fields.Monetary(compute='_compute_kpis', string='Marge opérationnelle HT')
    monthly_count = fields.Integer(compute='_compute_kpis', string='Fiches à valider')

    @api.constrains('company_id','date_from','date_to')
    def _check_scope(self):
        for r in self:
            if r.company_id not in self.env.companies or r.date_from > r.date_to:
                raise ValidationError(_('Société non autorisée ou période incohérente.'))

    def _domains(self):
        self.ensure_one()
        today = fields.Date.context_today(self)
        cid = self.company_id.id
        start, end = self.date_from, self.date_to
        # Convert local calendar boundaries to UTC for datetime search fields.
        import pytz
        tz = pytz.timezone(self.env.user.tz or 'UTC')
        def utc(d):
            return tz.localize(datetime.combine(d,time.min)).astimezone(pytz.UTC).replace(tzinfo=None)
        dt = [('date_order','>=',utc(start)),('date_order','<',utc(end+timedelta(days=1)))]
        closed = [('date_closed','>=',utc(start)),('date_closed','<',utc(end+timedelta(days=1)))]
        crm = [('company_id','=',cid),('type','=','opportunity')]
        opened = crm+[('active','=',True),('stage_id.is_won','=',False)]
        sales = [('company_id','=',cid)]
        invoices = [('company_id','=',cid),('state','=','posted')]
        due = invoices+[('move_type','=','out_invoice'),('amount_residual','>',0)]
        monthly = [('company_id','=',cid)]
        period = [('period','>=',start.replace(day=1)),('period','<=',end.replace(day=1))]
        return {
            'pipeline':('crm.lead',opened),
            'late':('crm.lead',opened+['|',('next_action_date','<',today),('activity_date_deadline','<',today)]),
            'missing':('crm.lead',opened+[('next_action_date','=',False),('activity_date_deadline','=',False)]),
            'won':('crm.lead',crm+closed+[('active','=',True),('stage_id.is_won','=',True)]),
            'lost':('crm.lead',crm+closed+[('active','=',False),('probability','=',0)]),
            'quotes':('sale.order',sales+[('state','in',['draft','sent'])]),
            'orders':('sale.order',sales+dt+[('state','=','sale')]),
            'to_invoice':('sale.order',sales+[('state','=','sale'),('invoice_status','=','to invoice'),('korv_billing_mode','=','standard')]),
            'expiring':('sale.order',sales+[('state','=','sale'),('is_contract','=',True),('contract_end_date','>=',today),('contract_end_date','<=',today+timedelta(days=30))]),
            'invoiced':('account.move',invoices+[('move_type','in',['out_invoice','out_refund']),('invoice_date','>=',start),('invoice_date','<=',end)]),
            'receivable':('account.move',due),
            'cash_due':('account.move.line',[('company_id','=',cid),('parent_state','=','posted'),('account_id.account_type','in',['asset_receivable','liability_payable']),('amount_residual','!=',0),('date_maturity','!=',False),('date_maturity','<=',today+timedelta(days=90))]),
            'overdue':('account.move',due+[('invoice_date_due','<',today)]),
            'monthly':('korv.timesheet',monthly+[('period_start','<=',end),('period_end','>=',start),('state','in',['validated','invoiced'])]),
            'monthly_draft':('korv.timesheet',monthly+[('period_start','<=',end),('period_end','>=',start),('state','in',['draft','submitted'])]),
            'cra_ready':('korv.timesheet',monthly+[('state','=','validated'),('invoice_id','=',False)]),
            'assignments':('korv.assignment',monthly+[('state','in',['confirmed','in_progress']),('date_start','<=',today),'|',('date_end','=',False),('date_end','>=',today)]),
            'ending':('korv.assignment',monthly+[('state','in',['confirmed','in_progress']),('date_end','>=',today),('date_end','<=',today+timedelta(days=30))]),
            'risks':('korv.project.risk',monthly+[('state','=','open'),('severity','>=',6)]),
            'objectives':('korv.sales.target',monthly+[('month','>=',start.replace(day=1)),('month','<=',end.replace(day=1))]),
            'recruitment':('hr.job',monthly+[('korv_mandate_type','in',['placement','staffing']),('active','=',True)]),
        }

    def _recordset(self, key):
        model, domain = self._domains()[key]
        return self.env[model].with_company(self.company_id).with_context(active_test=False).search(domain)

    @api.depends('company_id','date_from','date_to')
    def _compute_kpis(self):
        for r in self:
            # Initialise every field even if the user lacks the relevant native role.
            for f in ('lead_count','pipeline','weighted','late_leads','missing_leads','won_count','lost_count','conversion','quote_count','orders_amount','to_invoice','expiring','invoiced','receivable','overdue','overdue_count','operational_revenue','operational_margin','monthly_count'):
                r[f] = 0
            if not r.company_id or not r.date_from or not r.date_to or r.company_id not in self.env.companies or r.date_from > r.date_to:
                continue
            if self.env['crm.lead'].check_access_rights('read',raise_exception=False):
                leads = r._recordset('pipeline')
                r.lead_count = len(leads)
                r.pipeline = sum(leads.mapped('expected_revenue'))
                r.weighted = sum(leads.mapped('korv_weighted'))
                r.late_leads = len(r._recordset('late'))
                r.missing_leads = len(r._recordset('missing'))
                r.won_count = len(r._recordset('won'))
                r.lost_count = len(r._recordset('lost'))
                total = r.won_count+r.lost_count
                r.conversion = 100*r.won_count/total if total else 0
            if self.env['sale.order'].check_access_rights('read',raise_exception=False):
                r.quote_count = len(r._recordset('quotes'))
                r.orders_amount = sum(o.currency_id._convert(o.amount_untaxed,r.currency_id,r.company_id,fields.Date.to_date(o.date_order)) for o in r._recordset('orders'))
                r.to_invoice = len(r._recordset('to_invoice'))
                r.expiring = len(r._recordset('expiring'))
            if self.env.user.has_group('account.group_account_invoice') or self.env.user.has_group('account.group_account_readonly'):
                r.invoiced = sum(r._recordset('invoiced').mapped('amount_untaxed_signed'))
                r.receivable = sum(r._recordset('receivable').mapped('amount_residual_signed'))
                overdue = r._recordset('overdue')
                r.overdue = sum(overdue.mapped('amount_residual_signed'))
                r.overdue_count = len(overdue)
            if self.env['korv.timesheet'].check_access_rights('read',raise_exception=False):
                records = r._recordset('monthly')
                r.operational_revenue = sum(t.currency_id._convert(t.amount_total,r.currency_id,r.company_id,t.period_end) for t in records)
                r.operational_margin = sum(t.currency_id._convert(t.margin,r.currency_id,r.company_id,t.period_end) for t in records)
                r.monthly_count = len(r._recordset('monthly_draft'))

    def _open(self,key,title):
        self.ensure_one()
        self._check_scope()
        model, domain = self._domains()[key]
        self.env[model].check_access_rights('read')
        action = {'type':'ir.actions.act_window','name':title,'res_model':model,'domain':domain,'view_mode':'tree,form','context':{'active_test':False,'default_company_id':self.company_id.id,'allowed_company_ids':[self.company_id.id]},'target':'current'}
        if model == 'crm.lead':
            action['views'] = [(self.env.ref('korv_pilotage.view_lead_tree').id,'tree'),(self.env.ref('korv_pilotage.view_lead_form').id,'form')]
            action['context']['default_type']='opportunity'
        if model == 'account.move':
            action['context']['default_move_type']='out_invoice'
        return action

    def open_pipeline(self): return self._open('pipeline',_('Pipeline'))
    def open_late(self): return self._open('late',_('Relances échues'))
    def open_missing(self): return self._open('missing',_('Actions à planifier'))
    def open_won(self): return self._open('won',_('Opportunités gagnées'))
    def open_lost(self): return self._open('lost',_('Opportunités perdues'))
    def open_quotes(self): return self._open('quotes',_('Devis ouverts'))
    def open_orders(self): return self._open('orders',_('Commandes confirmées'))
    def open_to_invoice(self): return self._open('to_invoice',_('À facturer'))
    def open_expiring(self): return self._open('expiring',_('Contrats à renouveler'))
    def open_invoiced(self): return self._open('invoiced',_('Facturé HT'))
    def open_receivable(self): return self._open('receivable',_('Créances clients'))
    def open_overdue(self): return self._open('overdue',_('Factures échues'))
    def open_monthly(self): return self._open('monthly',_('Prestations validées'))
    def open_monthly_draft(self): return self._open('monthly_draft',_('Prestations à valider'))

    def action_refresh(self):
        self.ensure_one()
        return {'type':'ir.actions.act_window','name':_('Cockpit KORV'),'res_model':self._name,'res_id':self.id,'view_mode':'form','views':[(self.env.ref('korv_pilotage.view_dashboard').id,'form')],'target':'current'}
