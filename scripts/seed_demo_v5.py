from datetime import timedelta
from odoo import api, fields, Command
if env.cr.dbname!='korv_demo':raise RuntimeError('Base korv_demo uniquement')
c=env.company
E=api.Environment(env.cr,env.ref('base.user_admin').id,dict(env.context,allowed_company_ids=[c.id],tracking_disable=True,mail_create_nosubscribe=True),su=True)
prefix='[DEMO KORV] '
marker='korv.demo.seed.v5.%s'%c.id
if E['ir.config_parameter'].get_param(marker):print('Extension V5 déjà chargée')
else:
    if not E['ir.config_parameter'].get_param('korv.demo.seed.v1.%s'%c.id):raise RuntimeError('Charger le jeu de base V2 avant cette extension.')
    partners=E['res.partner'].search([('name','=like',prefix+'%'),('is_company','=',True),('company_id','=',c.id)])
    for i,p in enumerate(partners):
        p.write({'korv_relationship':'prospect' if 'Prospect' in p.name else 'client','korv_currency_id':c.currency_id.id,'korv_potential':(i+2)*500000})
    targets=E['korv.sales.target'].search([('company_id','=',c.id)])
    targets.write({'target_leads':12,'target_quotes':6,'target_won':3,'target_meetings':8})
    products=E['product.product']
    for label,price in [('Recrutement spécialisé',450000),('Formation professionnelle',125000),('Conseil RH',250000),('Développement IT',800000),('Assurance maladie MAD',15000),('Kit EPI',45000),('Visite médicale administrative',20000),('Frais de mission refacturables',10000)]:
        products.create({'name':prefix+label,'detailed_type':'service','invoice_policy':'order','list_price':price,'company_id':c.id})
    missions=E['korv.assignment'].search([('company_id','=',c.id),('employee_id.name','=like',prefix+'%')],limit=6)
    today=fields.Date.today()
    for i,m in enumerate(missions):
        E['korv.mad.requirement'].create({'name':prefix+'Couverture '+str(i+1),'company_id':c.id,'assignment_id':m.id,'category':['health','ppe','medical'][i%3],'start_date':today,'expiry_date':today+timedelta(days=20+i*15),'state':'received' if i%3==1 else 'active'})
    sheets=E['korv.timesheet'].search([('assignment_id','in',missions.ids),('state','=','draft'),('korv_day_ids','=',False)],limit=3)
    admin=E.user;groups=admin.groups_id.ids
    try:
        admin.write({'groups_id':[Command.link(E.ref('korv_base.group_korv_manager').id),Command.link(E.ref('korv_business_v5.group_treasury_request').id)]})
        for sheet in sheets:
            sheet.action_korv_generate_days()
            for day in sheet.korv_day_ids:
                weekday=day.day.weekday()<5
                day.write({'status':'present' if weekday else 'rest','normal_hours':8 if weekday else 0,'worked_days':1 if weekday else 0,'billable_qty':1 if weekday else 0})
            d=sheet.korv_day_ids.filtered(lambda l:l.status=='present')[:1]
            if d:
                hs=E['korv.cra.hs'].create({'day_id':d.id,'start_hour':17,'end_hour':19,'paid_hours':2,'billable_hours':2,'rate_percent':120,'reason':'DEMO — intervention fictive (taux illustratif)'})
                hs.action_approve()
            sheet.action_korv_sync_daily()
        for i,m in enumerate(missions[:3]):
            E['korv.mission.advance'].create({'company_id':c.id,'assignment_id':m.id,'request_date':today,'due_date':today+timedelta(days=7),'amount':50000+25000*i,'purpose':prefix+'Déplacement fictif — à valider','payment_method':'cash'})
    finally:
        admin.write({'groups_id':[Command.set(groups)]})
    E['ir.config_parameter'].set_param(marker,'1')
    E.cr.commit()
    print('Extension V5 chargée :',len(partners),'entreprises,',len(sheets),'CRA détaillés,',len(missions),'couvertures ; avances en brouillon.')
