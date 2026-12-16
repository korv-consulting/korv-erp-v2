# Données fictives V5.1. Utiliser uniquement la base de démonstration isolée.
from datetime import timedelta
from dateutil.relativedelta import relativedelta
from odoo import api, fields, Command
import traceback

if env.cr.dbname != 'korv_demo':
    raise RuntimeError('Base korv_demo uniquement')
c=env.company
E=api.Environment(env.cr,env.ref('base.user_admin').id,dict(env.context,allowed_company_ids=[c.id],tracking_disable=True,mail_create_nosubscribe=True,tz='Africa/Douala'),su=True)
c=E.company
if c.currency_id.name!='XAF':raise RuntimeError('Jeu DEMO prévu pour XAF')
prefix='[DEMO KORV] '
params=E['ir.config_parameter']
today=fields.Date.context_today(E.user)
start=today.replace(day=1)
if not any((start+timedelta(days=i)).weekday()<5 for i in range((today-start).days+1)):
    start=start-relativedelta(months=1)
end=today
errors=[]

def stage(key, fn):
    marker='korv.demo.v51.%s.%s'%(c.id,key)
    if params.get_param(marker):
        print('DEJA CHARGE',key);return
    try:
        with E.cr.savepoint():
            fn()
            params.set_param(marker,'1')
        E.cr.commit()
        print('DEMO OK',key)
    except Exception:
        E.cr.rollback()
        errors.append(key)
        print('DEMO ECHEC',key,flush=True)
        traceback.print_exc()

def find(model,name):
    result=E[model].search([('name','=',prefix+name),('company_id','=',c.id)],limit=1)
    if not result:raise RuntimeError('Référence DEMO absente : '+name)
    return result

def user(login):
    return E['res.users'].search([('login','=',login+'@example.invalid')],limit=1).ensure_one()

def account(code,name,kind):
    m=E['account.account'].with_company(c)
    a=m.search([('company_id','=',c.id),('code','=',code)],limit=1)
    if a:
        if a.name!=prefix+name or a.account_type!=kind:raise RuntimeError('Code comptable DEMO déjà utilisé : '+code)
        return a
    return m.create({'company_id':c.id,'code':code,'name':prefix+name,'account_type':kind})

def treasury_setup():
    cash=account('571998','Caisse de mission fictive','asset_cash')
    advances=account('471998','Avances de mission fictives','asset_current')
    opening=account('101998','Fonds fictifs de recette','equity')
    account('628998','Frais de mission fictifs','expense')
    journal=E['account.journal'].search([('company_id','=',c.id),('code','=','KDM')],limit=1)
    if not journal:journal=E['account.journal'].create({'name':prefix+'Caisse missions fictive','code':'KDM','type':'cash','company_id':c.id,'default_account_id':cash.id})
    if journal.default_account_id!=cash:raise RuntimeError('Journal KDM existant non conforme')
    general=E['account.journal'].search([('company_id','=',c.id),('type','=','general'),('active','=',True)],limit=1)
    if not general:raise RuntimeError('Journal divers absent')
    rebill=find('product.product','Frais de mission refacturables')
    c.write({'korv_default_cash_journal_id':journal.id,'korv_advance_account_id':advances.id,'korv_settlement_journal_id':general.id,'korv_rebill_product_id':rebill.id,'korv_advance_approval_mode':'strict','korv_advance_simple_limit':100000})
    move=E['account.move'].with_company(c).create({'move_type':'entry','company_id':c.id,'journal_id':general.id,'date':today,'ref':prefix+'Alimentation fictive caisse 1M', 'line_ids':[Command.create({'name':'Caisse fictive','account_id':cash.id,'debit':1000000,'credit':0}),Command.create({'name':'Fonds fictifs','account_id':opening.id,'debit':0,'credit':1000000})]})
    move.action_post()
    if not c.korv_invoice_bank_id:
        bank=E['res.bank'].create({'name':'[DEMO] BANQUE FICTIVE — NE PAS PAYER'})
        number=E['res.partner.bank'].create({'partner_id':c.partner_id.id,'bank_id':bank.id,'acc_number':'DEMO0000000000','currency_id':c.currency_id.id})
        c.korv_invoice_bank_id=number.id
    print('Caisse fictive 1 000 000 FCFA ; aucun argent réel ni compte bancaire réel.')

def contract_setup():
    customer=find('res.partner','Atlas Logistique')
    product=E.ref('korv_staffing.product_consultant_day')
    order=E['sale.order'].create({'partner_id':customer.id,'company_id':c.id,'client_order_ref':prefix+'CONTRAT CRA 51','korv_service':'mad','korv_billing_mode':'cra','order_line':[Command.create({'product_id':product.id,'name':'[DEMO] MAD au jour','product_uom_qty':60,'price_unit':50000,'product_uom':product.uom_id.id})]})
    order.action_confirm()
    for i in range(1,4):
        employee=E['hr.employee'].create({'name':prefix+'MAD V51-%02d'%i,'company_id':c.id,'korv_is_consultant':True})
        mission=E['korv.assignment'].create({'partner_id':customer.id,'employee_id':employee.id,'company_id':c.id,'currency_id':c.currency_id.id,'product_id':product.id,'sale_order_id':order.id,'assignment_type':'interim','billing_unit':'day','sale_rate':50000,'cost_rate':36000,'date_start':start,'date_end':today+relativedelta(months=12),'job_title':prefix+'MAD contrat CRA 51'})
        mission.action_confirm();mission.action_start()
        sheet=E['korv.timesheet'].create({'assignment_id':mission.id,'period_start':start,'period_end':end,'quantity':1,'client_validator':'Validation fictive à confirmer'})
        sheet.action_korv_generate_days()
        for day in sheet.korv_day_ids:
            work=day.day.weekday()<5
            day.write({'status':'present' if work else 'rest','normal_hours':8 if work else 0,'worked_days':1 if work else 0,'billable_qty':1 if work else 0})
        day=sheet.korv_day_ids.filtered(lambda l:l.status=='present')[:1]
        if day:
            hs=E['korv.cra.hs'].create({'day_id':day.id,'start_hour':17,'end_hour':19,'paid_hours':2,'billable_hours':2,'rate_percent':120,'reason':'[DEMO] HS à contrôler, taux illustratif'})
            hs.action_approve()
        sheet.action_korv_sync_daily()
    print('Contrat CRA exclusif :',order.name,'; 3 MAD et 3 CRA détaillés en brouillon.')

def missions():
    m=E['korv.assignment'].search([('company_id','=',c.id),('employee_id.name','=like',prefix+'MAD V51-%')],order='id')
    if len(m)!=3:raise RuntimeError('Charger le contrat CRA 51')
    return m

def purchases_setup():
    m=missions();client=m[0].partner_id
    supplier=E['res.partner'].create({'name':prefix+'Assureur fictif V51','is_company':True,'company_id':c.id,'supplier_rank':1,'email':'assureur@example.invalid'})
    health=find('product.product','Assurance maladie MAD')
    health.write({'purchase_ok':True,'purchase_method':'purchase'})
    end_coverage=today+timedelta(days=12)
    w=E['korv.mad.collective.purchase'].create({'company_id':c.id,'partner_id':client.id,'supplier_id':supplier.id,'product_id':health.id,'category':'health','treatment':'separate','all_active':False,'assignment_ids':[Command.set(m.ids)],'quantity':1,'unit_price':15000,'start_date':today,'expiry_date':end_coverage,'renewal_months':'1','make_requirements':True})
    act=w.action_generate();po=E['purchase.order'].browse(act['res_id'])
    po.partner_ref=prefix+'ASSURANCE V51'
    po.button_confirm()
    if po.state=='purchase':
        for line in po.order_line:line.qty_received=1
        po.action_korv_sync_requirements()
        req=E['korv.mad.requirement'].search([('purchase_line_id','in',po.order_line.ids),('state','=','received')])
        req.write({'reference':'[DEMO] Attestation assurance fictive'})
        req.action_confirm_handover()
    supplier2=E['res.partner'].create({'name':prefix+'Fournisseur EPI fictif V51','is_company':True,'company_id':c.id,'supplier_rank':1,'email':'epi@example.invalid'})
    epi=E['product.product'].create({'name':prefix+'Kit EPI physique V51','detailed_type':'consu','sale_ok':False,'purchase_ok':True,'company_id':c.id,'standard_price':45000})
    w=E['korv.mad.collective.purchase'].create({'company_id':c.id,'partner_id':client.id,'supplier_id':supplier2.id,'product_id':epi.id,'category':'ppe','treatment':'included','all_active':False,'assignment_ids':[Command.set(m[:2].ids)],'quantity':1,'unit_price':45000,'start_date':today,'expiry_date':today+relativedelta(years=1),'renewal_months':'12','make_requirements':True})
    act=w.action_generate();E['purchase.order'].browse(act['res_id']).partner_ref=prefix+'EPI V51'
    print('Assurance 3 MAD : 45 000 FCFA HT ; EPI 2 MAD : 90 000 FCFA HT (commande à confirmer et réceptionner).')

def vendor_bill_setup():
    po=E['purchase.order'].search([('company_id','=',c.id),('partner_ref','=',prefix+'ASSURANCE V51')],limit=1)
    if not po or po.state!='purchase':raise RuntimeError('Confirmer la commande assurance avant facturation')
    po.action_create_invoice()
    invoices=po.invoice_ids.filtered(lambda i:i.move_type=='in_invoice' and i.state=='draft')
    if not invoices:raise RuntimeError('Aucune facture fournisseur générée')
    invoices.write({'invoice_date':today,'ref':prefix+'FACTURE ASSURANCE V51'})
    invoices.action_post()
    sheets=E['korv.timesheet'].search([('assignment_id','in',missions().ids),('state','=','draft')],order='id')
    for sheet in sheets[:2]:
        sheet.action_korv_import_purchase_costs()
        sheet.action_submit();sheet.action_validate()
    print('Facture fournisseur comptabilisée ; 2 CRA validés avec coûts imputés. Le troisième reste à tester.')

def advance_setup():
    m=missions();r=user('mad.demo');a=user('approb.demo');f=user('finance.demo')
    A=E['korv.mission.advance']
    records=[]
    for i,stage_name in enumerate(['Brouillon','Soumise','Approuvée','Décaissée']):
        rec=A.with_user(r).create({'company_id':c.id,'assignment_id':m[i%3].id,'request_date':today,'due_date':today+timedelta(days=7),'amount':[50000,75000,100000,150000][i],'purpose':prefix+'Mission V51 — '+stage_name,'payment_method':'cash'})
        if i>=1:rec.action_submit()
        if i>=2:rec.with_user(a).action_approve()
        if i==3:
            rec=rec.with_user(f)
            rec.write({'journal_id':c.korv_default_cash_journal_id.id,'proposed_disbursement_date':today,'payment_reference':'DEMO — reçu fictif, aucun fonds réel'})
            rec.action_disburse();rec.action_acknowledge()
            op=E['korv.advance.operation'].with_user(f)
            exp=op.create({'advance_id':rec.id,'name':prefix+'Transport fictif V51','date':today,'kind':'expense','category':'transport','amount':90000,'refacturable':True,'expense_account_id':account('628998','Frais de mission fictifs','expense').id,'evidence_note':'Justificatif fictif pour recette seulement'})
            exp.action_post()
            ret=op.create({'advance_id':rec.id,'name':prefix+'Restitution fictive V51','date':today,'kind':'return','amount':10000,'refacturable':False,'evidence_note':'Restitution fictive'})
            ret.action_post()
        records.append(rec.id)
    print('4 avances V51 : brouillon, soumise, approuvée, décaissée ; 150 000 décaissés, 90 000 justifiés, 10 000 restitués, 50 000 à justifier ; caisse attendue 860 000 FCFA.')

stage('treasury',treasury_setup)
stage('cra_contract',contract_setup)
stage('purchases',purchases_setup)
stage('vendor_bill',vendor_bill_setup)
stage('advances',advance_setup)
print('FIN DEMO V5.1 — étapes en erreur :',errors or 'aucune')
if errors:raise RuntimeError('Certaines étapes DEMO restent à corriger : '+', '.join(errors)+' ; les étapes réussies ont été conservées.')
