from collections import defaultdict
from odoo import api, fields, models, _
from odoo.exceptions import AccessError, ValidationError
from odoo.osv import expression

class DashboardInteractive(models.TransientModel):
    _inherit = 'korv.dashboard'

    @api.model
    def interactive_options(self):
        return {'companies': [{'id': c.id, 'name': c.name} for c in self.env.companies],
                'company': self.env.company.id, 'today': str(fields.Date.context_today(self)),
                'user': self.env.user.name, 'admin': self.env.user.has_group('base.group_system')}

    @api.model
    def _interactive_scope(self, company, start, end):
        if company not in self.env.companies.ids:
            raise AccessError(_('Société non autorisée.'))
        start, end = fields.Date.to_date(start), fields.Date.to_date(end)
        if not start or not end or start > end or (end-start).days > 730:
            raise ValidationError(_('Choisissez une période valide de deux ans maximum.'))
        return self.with_company(company).create({'company_id': company, 'date_from': start, 'date_to': end})

    def _interactive_allowed(self, key):
        model = self._domains()[key][0]
        if model == 'hr.job' and not self.env.user.has_group('hr_recruitment.group_hr_recruitment_user'):
            return False
        if model == 'crm.lead' and not self.env.user.has_group('sales_team.group_sale_salesman'):
            return False
        if model == 'sale.order' and not (self.env.user.has_group('sales_team.group_sale_salesman') or self.env.user.has_group('account.group_account_invoice') or self.env.user.has_group('account.group_account_readonly')):
            return False
        if model in ('account.move','account.move.line') and not (self.env.user.has_group('account.group_account_invoice') or self.env.user.has_group('account.group_account_readonly')):
            return False
        return self.env[model].check_access_rights('read', raise_exception=False)

    @api.model
    def interactive_data(self, company, start, end):
        r = self._interactive_scope(company, start, end)
        cards, charts = [], []
        def card(key, label, value, money=False):
            cards.append(dict(key=key,label=label,value=value,money=money))
        def chart(key, title, kind, buckets, names, money=False):
            charts.append(dict(key=key,title=title,kind=kind,labels=list(buckets),series=[{'label': name,'data':[v[0][i] for v in buckets.values()]} for i,name in enumerate(names)],filters=[v[1] for v in buckets.values()],money=money))
        def add(bucket, label, values, domain):
            if label not in bucket: bucket[label] = ([0]*len(values),domain)
            for i,v in enumerate(values): bucket[label][0][i] += v
        if r._interactive_allowed('pipeline'):
            leads=r._recordset('pipeline'); stages={}; services={}; owners={}
            card('pipeline','Pipeline ouvert HT',sum(leads.mapped('expected_revenue')),True)
            card('late','Relances échues',len(r._recordset('late')))
            card('missing','Actions à planifier',len(r._recordset('missing')))
            card('won','Opportunités gagnées (période)',len(r._recordset('won')))
            card('lost','Opportunités perdues (période)',len(r._recordset('lost')))
            labels=dict(leads._fields['korv_service'].selection)
            for l in leads:
                add(stages,(l.stage_id.name+' (#%s)'%l.stage_id.id) if l.stage_id else 'Sans étape',[l.expected_revenue,l.korv_weighted],[('stage_id','=',l.stage_id.id)])
                add(services,labels.get(l.korv_service,'Non renseigné'),[l.expected_revenue],[('korv_service','=',l.korv_service or False)])
                add(owners,(l.user_id.name+' (#%s)'%l.user_id.id) if l.user_id else 'Non affecté',[l.expected_revenue],[('user_id','=',l.user_id.id)])
            chart('pipeline','Pipeline par étape','bar',stages,['Potentiel','Pondéré'],True)
            chart('pipeline','Répartition par service','doughnut',services,['Potentiel'],True)
            chart('pipeline','Pipeline par commercial','bar',owners,['Potentiel'],True)
        if r._interactive_allowed('quotes'):
            card('quotes','Devis ouverts',len(r._recordset('quotes')))
            card('to_invoice','Commandes à facturer',len(r._recordset('to_invoice')))
        if r._interactive_allowed('objectives'):
            targets=r._recordset('objectives'); buckets={}
            card('objectives','Objectifs commandes HT',sum(targets.mapped('target')),True)
            for t in targets.sorted('month'):
                add(buckets,str(t.month)[:7],[t.target,t.actual],[('month','=',str(t.month))])
            chart('objectives','Objectifs vs commandes confirmées (mois complets)','bar',buckets,['Objectif HT','Réalisé HT'],True)
        if r._interactive_allowed('invoiced'):
            invoices=r._recordset('invoiced'); due=r._recordset('receivable'); months={}; aging={}
            card('invoiced','Facturé net HT',sum(invoices.mapped('amount_untaxed_signed')),True)
            card('overdue','Créances échues TTC',sum(r._recordset('overdue').mapped('amount_residual_signed')),True)
            card('receivable','Créances ouvertes TTC',sum(due.mapped('amount_residual_signed')),True)
            today=fields.Date.context_today(r)
            from dateutil.relativedelta import relativedelta
            month=r.date_from.replace(day=1)
            while month <= r.date_to:
                nxt=month+relativedelta(months=1)
                months[str(month)[:7]]=([0],[('invoice_date','>=',str(month)),('invoice_date','<',str(nxt))]); month=nxt
            for inv in invoices:
                if inv.invoice_date: months[str(inv.invoice_date)[:7]][0][0]+=inv.amount_untaxed_signed
            for inv in due:
                days=(today-inv.invoice_date_due).days if inv.invoice_date_due else None
                band='Sans échéance' if days is None else 'À échoir' if days<=0 else '1–30 j' if days<=30 else '31–60 j' if days<=60 else '61–90 j' if days<=90 else '+90 j'
                # Build drilldown by bounded date ranges, not a potentially huge list of IDs.
                from datetime import timedelta
                if days is None: dom=[('invoice_date_due','=',False)]
                elif days<=0: dom=[('invoice_date_due','>=',str(today))]
                elif days<=90:
                    low=((days-1)//30)*30+1; high=low+29
                    dom=[('invoice_date_due','>=',str(today-timedelta(days=high))),('invoice_date_due','<=',str(today-timedelta(days=low)))]
                else: dom=[('invoice_date_due','<',str(today-timedelta(days=90)))]
                add(aging,band,[inv.amount_residual_signed],dom)
            chart('invoiced','Facturation nette mensuelle','line',months,['Facturé HT'],True)
            chart('receivable','Balance âgée clients','bar',aging,['Solde TTC'],True)
        if r._interactive_allowed('cash_due'):
            items=r._recordset('cash_due'); buckets={}
            today=fields.Date.context_today(r)
            from datetime import timedelta
            for line in items:
                maturity=line.date_maturity or today
                days=(maturity-today).days
                if days<0: label='En retard'; filt=[('date_maturity','<',str(today))]
                elif days<=30: label='0–30 j'; filt=[('date_maturity','>=',str(today)),('date_maturity','<=',str(today+timedelta(days=30)))]
                elif days<=60: label='31–60 j'; filt=[('date_maturity','>',str(today+timedelta(days=30))),('date_maturity','<=',str(today+timedelta(days=60)))]
                else: label='61–90 j'; filt=[('date_maturity','>',str(today+timedelta(days=60))),('date_maturity','<=',str(today+timedelta(days=90)))]
                value=line.amount_residual
                add(buckets,label,[max(value,0),max(-value,0)],filt)
            buckets={k:buckets[k] for k in ['En retard','0–30 j','31–60 j','61–90 j'] if k in buckets}
            chart('cash_due','Échéances clients et fournisseurs (90 j, hors budgets)','bar',buckets,['Encaissements attendus','Décaissements attendus'],True)
        if r._interactive_allowed('monthly'):
            rows=r._recordset('monthly'); months={}; clients={}
            conv=lambda row, value: row.currency_id._convert(value,r.currency_id,r.company_id,row.period_end)
            card('monthly','Marge directe CRA',sum(conv(row,row.margin) for row in rows),True)
            card('monthly_draft','CRA à contrôler',len(r._recordset('monthly_draft')))
            card('cra_ready','CRA validés à facturer',len(r._recordset('cra_ready')))
            for row in rows.sorted('period_start'):
                from dateutil.relativedelta import relativedelta
                month=row.period_start.replace(day=1); nxt=month+relativedelta(months=1)
                add(months,str(month)[:7],[conv(row,row.amount_total),conv(row,row.margin)],[('period_start','>=',str(month)),('period_start','<',str(nxt))])
                add(clients,row.partner_id.display_name+' (#%s)'%row.partner_id.id,[conv(row,row.amount_total),conv(row,row.margin)],[('partner_id','=',row.partner_id.id)])
            chart('monthly','Revenus et marges des CRA','bar',months,['Revenus HT','Marge HT'],True)
            chart('monthly','Rentabilité par client','bar',clients,['Revenus HT','Marge HT'],True)
        if r._interactive_allowed('assignments'):
            assignments=r._recordset('assignments'); buckets={}
            card('assignments','Missions actives',len(assignments))
            card('ending','Fins de mission sous 30 j',len(r._recordset('ending')))
            labels=dict(assignments._fields['assignment_type'].selection)
            for m in assignments:
                add(buckets,labels.get(m.assignment_type,'Autre'),[1],[('assignment_type','=',m.assignment_type)])
            chart('assignments','Missions par type','doughnut',buckets,['Missions'])
        if r._interactive_allowed('risks'):
            card('risks','Risques projets critiques',len(r._recordset('risks')))
        if r._interactive_allowed('recruitment') and self.env.user.has_group('hr_recruitment.group_hr_recruitment_user'):
            card('recruitment','Mandats de recrutement actifs',len(r._recordset('recruitment')))
        for c in cards:
            c['section']=r._korv_section(c['key'])
        for c in charts:
            c['section']=r._korv_section(c['key'])
        return {'cards':cards,'charts':charts,'currency':r.currency_id.name,'quick':r._korv_quick_actions()}

    def _korv_section(self,key):
        if key in ('pipeline','late','missing','won','lost','quotes','orders','objectives'): return 'sales'
        if key in ('invoiced','receivable','overdue','to_invoice','cra_ready','cash_due'): return 'finance'
        return 'ops'

    def _korv_quick_actions(self):
        items=[('sales','Clients et prospects','korv_pilotage.action_customers','res.partner'),('sales','Pipeline','korv_pilotage.action_leads','crm.lead'),('sales','Devis','sale.action_quotations','sale.order'),('sales','Objectifs commerciaux','korv_pilotage.action_objectives','korv.sales.target'),('finance','Factures','account.action_move_out_invoice_type','account.move'),('finance','Recouvrement','korv_pilotage.action_collection','account.move'),('ops','Missions','korv_staffing.action_korv_assignment','korv.assignment'),('ops','CRA','korv_staffing.action_korv_timesheet','korv.timesheet'),('ops','Mandats','korv_staffing.action_korv_client_jobs','hr.job'),('ops','Risques IT','korv_project.action_korv_project_risk','korv.project.risk')]
        res=[]
        for section,label,xmlid,model in items:
            if not self.env[model].check_access_rights('read',raise_exception=False): continue
            if section=='sales' and not self.env.user.has_group('sales_team.group_sale_salesman'): continue
            if section=='finance' and not self._interactive_allowed('invoiced'): continue
            if model=='hr.job' and not self.env.user.has_group('hr_recruitment.group_hr_recruitment_user'): continue
            res.append(dict(section=section,label=label,xmlid=xmlid))
        return res

    @api.model
    def interactive_quick(self, company,start,end,xmlid):
        r=self._interactive_scope(company,start,end)
        if xmlid not in [x['xmlid'] for x in r._korv_quick_actions()]:
            raise AccessError(_('Action non autorisée.'))
        action=self.env['ir.actions.act_window']._for_xml_id(xmlid)
        # Restrict the action to the selected company if the native model supports it.
        model=self.env[action['res_model']]
        if 'company_id' in model._fields:
            from odoo.tools.safe_eval import safe_eval
            raw=action.get('domain') or []
            domain=safe_eval(raw,{'uid':self.env.uid,'context':dict(self.env.context),'active_id':False,'active_ids':[]}) if isinstance(raw,str) else raw
            company_domain=[('company_id','=',r.company_id.id)]
            if action['res_model'] in ('res.partner','project.project','project.task','product.template'): company_domain=[('company_id','in',[False,r.company_id.id])]
            action['domain']=expression.AND([domain,company_domain])
            raw_ctx=action.get('context') or {}
            ctx=safe_eval(raw_ctx,{'uid':self.env.uid,'context':dict(self.env.context),'active_id':False,'active_ids':[]}) if isinstance(raw_ctx,str) else raw_ctx
            action['context']=dict(ctx,allowed_company_ids=[r.company_id.id],default_company_id=r.company_id.id)
        return action

    @api.model
    def interactive_open(self, company, start, end, key, extra=None):
        r=self._interactive_scope(company,start,end)
        if key not in r._domains() or not r._interactive_allowed(key):
            raise AccessError(_('Action non autorisée.'))
        label=next((c['label'] for c in r.interactive_data(company,start,end)['cards'] if c['key']==key), _('Détail'))
        action=r._open(key,label)
        if extra:
            allowed = [d for c in r.interactive_data(company,start,end)['charts'] if c['key']==key for d in c['filters']]
            # RPC serializes tuples as lists. Only accept an actual chart bucket.
            import json
            if json.dumps(extra) not in [json.dumps(d) for d in allowed]:
                raise AccessError(_('Filtre non autorisé.'))
            action['domain']=expression.AND([action['domain'],extra])
        action['views']=action.get('views',[(False,'tree'),(False,'form')])
        return action
