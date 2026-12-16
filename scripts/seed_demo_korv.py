# Exécuter uniquement dans Odoo shell sur korv_demo (copie de recette).
from datetime import date, timedelta, datetime, time
from dateutil.relativedelta import relativedelta
from odoo import fields, SUPERUSER_ID, api, Command

if env.cr.dbname != 'korv_demo':
    raise RuntimeError('Ce script est réservé à la base korv_demo.')
E = api.Environment(env.cr, SUPERUSER_ID, dict(env.context, tracking_disable=True, mail_create_nosubscribe=True, mail_notrack=True))
C = E.company
E = E(context=dict(E.context, allowed_company_ids=[C.id]))
P = '[DEMO KORV] '
marker = 'korv.demo.seed.v1.%s' % C.id
if E['ir.config_parameter'].get_param(marker):
    raise RuntimeError('Données déjà injectées dans cette société. Ne pas relancer.')
if E['res.partner'].search_count([('name','=like',P+'%')]):
    raise RuntimeError('Des données DEMO KORV existent déjà. Vérifier la copie.')
if not E['ir.module.module'].search_count([('name','=','korv_erp'),('state','=','installed')]):
    raise RuntimeError('Installer korv_erp avant injection.')
today = fields.Date.today()
month = today.replace(day=1)
months = [month-relativedelta(months=i) for i in range(5,-1,-1)]
unit = 100000 if C.currency_id.name == 'XAF' else 150
user = E.ref('base.user_admin')
if C not in user.company_ids:
    raise RuntimeError('La société courante doit être autorisée pour Administrator.')
E = api.Environment(E.cr, user.id, dict(E.context, allowed_company_ids=[C.id]), su=True)
counts = {}
def add(model, vals):
    rec = E[model].create(vals)
    counts[model] = counts.get(model,0)+1
    return rec

def name(s): return P+s

try:
    # Le mode superutilisateur ne remplace pas has_group() dans les workflows KORV.
    # Attribution temporaire, exclusivement sur korv_demo ; restauration avant commit.
    admin = E['res.users'].browse(user.id)
    original_groups = admin.groups_id.ids
    manager_group = E.ref('korv_base.group_korv_manager')
    if not admin.has_group('korv_base.group_korv_manager'):
        admin.write({'groups_id': [Command.link(manager_group.id)]})
    if not admin.has_group('korv_base.group_korv_manager'):
        raise RuntimeError('Le profil Responsable opérations n’a pas pu être attribué.')
    print('Profil Responsable opérations disponible pour les validations DEMO.')
    clients=[]
    for i, label in enumerate(['Atlas Logistique','Boreal Industrie','Noria Distribution','Kema Energie','Luma Telecom','Savana Services','Orion BTP','Delta Technologies','Nova Formation','Cobalt Finance','Aster Transport','Mango Agro']):
        clients.append(add('res.partner',{'name':name(label),'is_company':True,'company_id':C.id,'email':'client%02d@example.invalid'%i,'city':'Douala' if C.currency_id.name=='XAF' else 'Paris'}))
    prospects=[add('res.partner',{'name':name('Prospect %02d'%i),'is_company':True,'company_id':C.id,'email':'prospect%02d@example.invalid'%i}) for i in range(1,21)]
    for i,p in enumerate(clients+prospects):
        for role in ['Achats','RH']:
            add('res.partner',{'name':name('%s %02d'%(role,i+1)),'parent_id':p.id,'company_id':C.id,'email':'%s%02d@example.invalid'%(role.lower(),i)})
    stages=E['crm.stage'].search([('is_won','=',False),('team_id','=',False)],order='sequence,id')
    services=['mad','recruitment','training','it','hr','work']
    leads=[]
    for i in range(30):
        p=(clients+prospects)[i]
        vals={'name':name('Opportunité %02d - %s'%(i+1,services[i%6])),'type':'opportunity','partner_id':p.id,'company_id':C.id,'user_id':user.id,'korv_service':services[i%6],'expected_revenue':unit*(10+i*2),'date_deadline':today+timedelta(days=(i-10)*3),'description':'Dossier fictif de recette : besoin, budget et décision à qualifier.'}
        if stages: vals['stage_id']=stages[i%len(stages)].id
        lead=add('crm.lead',vals)
        if i%4!=0:
            lead.activity_schedule('mail.mail_activity_data_todo',date_deadline=today+timedelta(days=(i%9)-4),summary='DEMO - Relancer le décideur',user_id=user.id)
        leads.append(lead)
    product=add('product.product',{'name':name('Prestation de conseil'),'detailed_type':'service','invoice_policy':'order','list_price':unit*10,'company_id':C.id})
    orders=[]
    for i in range(15):
        lead=leads[i]; p=lead.partner_id
        order=add('sale.order',{'partner_id':p.id,'company_id':C.id,'user_id':user.id,'opportunity_id':lead.id,'client_order_ref':name('DEV-%03d'%i),'korv_service':lead.korv_service,'korv_cost_confirmed':True,'korv_direct_cost':unit*(7+i),'order_line':[(0,0,{'product_id':product.id,'name':product.name,'product_uom_qty':1,'price_unit':unit*(12+i)})]})
        if i<9:
            order.action_confirm()
            order.date_order=datetime.combine(months[i%6]+timedelta(days=5),time(10))
        orders.append(order)
    for m in months:
        if not E['korv.sales.target'].search_count([('company_id','=',C.id),('user_id','=',user.id),('month','=',m)]):
            add('korv.sales.target',{'company_id':C.id,'user_id':user.id,'month':m,'target':unit*85})
    employees=[]
    for i in range(12):
        employees.append(add('hr.employee',{'name':name('Consultant %02d'%(i+1)),'company_id':C.id,'korv_is_consultant':True,'joining_date':months[0]}))
    for i in range(4):
        pr=add('project.project',{'name':name('Projet IT %02d'%(i+1)),'partner_id':clients[i].id,'company_id':C.id,'korv_delivery_model':'forfait','korv_budget_amount':unit*(35+i*10),'allocated_hours':160})
        add('project.task',{'name':name('Cadrage et livraison'),'project_id':pr.id})
        add('korv.project.risk',{'name':name('Retard de validation client'),'project_id':pr.id,'probability':'3' if i%2==0 else '2','impact':'3','due_date':today+timedelta(days=10),'mitigation':'Revue hebdomadaire avec le client.'})
    for i in range(4):
        job=add('hr.job',{'name':name(['Comptable','Technicien support','Commercial B2B','Responsable RH'][i]),'company_id':C.id,'korv_client_id':clients[i].id,'korv_mandate_type':'placement','korv_currency_id':C.currency_id.id,'korv_deadline':today+timedelta(days=20)})
        for j in range(5):
            add('hr.applicant',{'name':name('Candidature %02d-%02d'%(i,j)),'partner_name':name('Candidat %02d-%02d'%(i,j)),'job_id':job.id,'company_id':C.id,'email_from':'candidat%d%d@example.invalid'%(i,j),'korv_currency_id':C.currency_id.id,'korv_annual_salary':unit*50})
    # Missions et CRA : aucun ordre de facturation contourné, saisie/validation via workflow.
    day_product=E.ref('korv_staffing.product_consultant_day')
    for i,employee in enumerate(employees):
        mission=add('korv.assignment',{'partner_id':clients[i%3].id,'employee_id':employee.id,'company_id':C.id,'currency_id':C.currency_id.id,'product_id':day_product.id,'assignment_type':'interim','date_start':months[0],'date_end':month+relativedelta(months=3),'sale_rate':unit/2,'cost_rate':unit*0.36,'billing_unit':'day','job_title':name('Support opérationnel')})
        mission.action_confirm(); mission.action_start()
        for j,m in enumerate(months[:-1]):
            sheet=add('korv.timesheet',{'assignment_id':mission.id,'period_start':m,'period_end':m+relativedelta(months=1)-timedelta(days=1),'quantity':18+(i+j)%4,'client_validator':'Validation fictive'})
            if j<4: sheet.action_submit()
            if j<3: sheet.action_validate()
    # Facturation standard : uniquement si la comptabilité est prête. Pas de paiement fictif injecté.
    journal=E['account.journal'].search([('company_id','=',C.id),('type','=','sale'),('active','=',True)],limit=1)
    if journal:
        for i,order in enumerate(orders[:9]):
            try:
                with E.cr.savepoint():
                    invoice=order._create_invoices()
                    invoice.write({'invoice_date':months[i%6]+timedelta(days=8),'invoice_date_due':months[i%6]+timedelta(days=25),'korv_collection_owner':user.id,'korv_collection_note':'DEMO - suivi fictif'})
                    if i<6: invoice.action_post()
                counts['account.move']=counts.get('account.move',0)+len(invoice)
            except Exception as exc:
                print('FACTURE NON CREEE pour',order.name, str(exc))
    else:
        print('FACTURES IGNOREES : aucun journal de ventes actif. Initialiser la localisation fiscale dans la copie.')
    if set(admin.groups_id.ids) != set(original_groups):
        admin.write({'groups_id': [Command.set(original_groups)]})
    if set(admin.groups_id.ids) != set(original_groups):
        raise RuntimeError('Impossible de restaurer les groupes initiaux ; injection annulée.')
    E['ir.config_parameter'].set_param(marker,'1')
    E.cr.commit()
except Exception:
    E.cr.rollback()
    raise
print('INJECTION TERMINEE',C.name,C.currency_id.name,counts)
