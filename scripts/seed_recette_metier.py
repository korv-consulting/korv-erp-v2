# -*- coding: utf-8 -*-
"""Recette métier KORV V5.1.1 — comptes réels, opérations de test isolées.
Lancer via scripts/load_recette_metier.sh. Jamais sur une base de production.
Les montants des pièces retrouvées sont reproduits en brouillon; toutes les
opérations simulées sont identifiées. Aucun envoi de mail, paiement ou virement.
Les étapes sont transactionnelles et rejouables après un échec.
"""
import json
import traceback
from datetime import date, datetime, time, timedelta
from pathlib import Path
from dateutil.relativedelta import relativedelta
from odoo import api, fields, Command

if env.cr.dbname != 'korv_recette_metier':
    raise RuntimeError('Base korv_recette_metier uniquement.')
fixture = json.loads(Path('/mnt/korv-metier/comptes.json').read_text(encoding='utf-8'))
if fixture['schema'] != 1:
    raise RuntimeError('Version du jeu de données incompatible.')
company = env.company
admin = env.ref('base.user_admin')
if company not in admin.company_ids:
    raise RuntimeError('Société de recette non autorisée à Administrator.')
E = api.Environment(env.cr, admin.id, dict(env.context, allowed_company_ids=[company.id],
    tracking_disable=True, mail_create_nosubscribe=True, mail_notrack=True,
    no_reset_password=True, tz='Africa/Douala'), su=True)
c = E.company
params = E['ir.config_parameter']
if not params.get_param('korv.metier.v1.initialized.%s' % c.id):
    raise RuntimeError('Lancer le précontrôle métier avant ce script.')
if c.currency_id.name != 'XAF':
    raise RuntimeError('La recette métier exige la devise XAF.')
if E['ir.mail_server'].search_count([]):
    raise RuntimeError('Recette sans serveur SMTP externe uniquement.')
for group in ('korv_base.group_korv_manager','sales_team.group_sale_manager',
              'purchase.group_purchase_manager','account.group_account_invoice',
              'korv_business_v5.group_treasury_finance'):
    if not E.user.has_group(group):
        raise RuntimeError('Droit de recette absent : '+group+' ; relancer setup_demo_users.py.')
if not E['account.journal'].search_count([('company_id','=',c.id),('type','=','sale'),('active','=',True)]):
    raise RuntimeError('Journal ventes XAF absent : initialiser le plan comptable.')

P = '[RECETTE METIER] '
SIM = '[SIMULATION] '
DOC = '[DOCUMENT SOURCE – BROUILLON] '
S = fixture['simulation']
today = fields.Date.context_today(E.user)
last_historical_day = date.fromisoformat(fixture['tam_periodes'][-1]['fin'])
if today <= last_historical_day:
    raise RuntimeError('La recette historique couvre jusqu’au 24 novembre 2026.')
current_start = max(today.replace(day=1), last_historical_day+timedelta(days=1))
errors = []
completed = set()

def key(name):
    return 'korv.metier.v1.%s.%s' % (c.id, name)

def stage(name, fn, requires=()):
    if params.get_param(key(name)) == '1':
        completed.add(name)
        print('DEJA CHARGE', name, flush=True)
        return
    missing = [d for d in requires if d not in completed]
    if missing:
        errors.append(name)
        print('METIER IGNORE',name,'— dépendances:', ', '.join(missing),flush=True)
        return
    try:
        with E.cr.savepoint():
            fn()
            params.set_param(key(name),'1')
        E.cr.commit()
        completed.add(name)
        print('METIER OK', name, flush=True)
    except Exception:
        E.cr.rollback()
        E.invalidate_all(flush=False)
        errors.append(name)
        print('METIER ECHEC',name,flush=True)
        traceback.print_exc()

def one(model, domain):
    rows=E[model].search(domain,limit=2)
    if len(rows)!=1:
        raise RuntimeError('Référence non unique ou absente : %s %s' % (model,domain))
    return rows

def partner(code):
    return one('res.partner',[('ref','=','RECETTE-METIER-'+code),('company_id','=',c.id)])

def product(code):
    return one('product.product',[('default_code','=','KM-'+code),('company_id','=',c.id)])

def user(login):
    return one('res.users',[('login','=',login+'@example.invalid')])

def tam_missions():
    rows=E['korv.assignment'].search([('company_id','=',c.id),('partner_id','=',partner('TAM').id),
                                      ('employee_id.name','=like','[SIM] TAM-MAD-%')],order='employee_id,id')
    # Tri explicite par matricule simulé, pas par ordre de création supposé.
    rows=rows.sorted(lambda r:r.employee_id.name)
    if len(rows)!=27:
        raise RuntimeError('27 affectations TAM attendues, trouvé %s' % len(rows))
    return rows

def make_product(code, name, price=0, purchase=False, sale=True, kind='service', expense=False):
    vals={'name':P+name,'default_code':'KM-'+code,'company_id':c.id,
          'detailed_type':kind,'sale_ok':sale,'purchase_ok':purchase,'list_price':price}
    if kind=='service': vals['invoice_policy']='order'
    if purchase and kind=='service': vals['purchase_method']='purchase'
    if expense: vals['can_be_expensed']=True
    return E['product.product'].create(vals)

def setup_partners():
    # Ne pas mettre les vrais numéros de banque, mails de clients ou données de salariés.
    c.write({'name':'KORV Consulting Africa — RECETTE',
             'korv_invoice_legal':'RECETTE INTERNE — DOCUMENT NON OFFICIEL — NE PAS ENVOYER NI PAYER.'})
    for code,info in fixture['comptes'].items():
        if E['res.partner'].search_count([('name','=',info['name']),('is_company','=',True)]):
            raise RuntimeError('Compte déjà présent sans marqueur de recette : '+info['name'])
        E['res.partner'].create({'name':info['name'],'is_company':True,'company_id':c.id,
            'ref':'RECETTE-METIER-'+code,'city':info.get('city',False),'country_id':E.ref('base.cm').id,
            'korv_relationship':info['relation'],'korv_currency_id':c.currency_id.id,'user_id':user('sales.demo').id,
            'comment':'RECETTE INTERNE. '+info['note'],'korv_portfolio_note':info['note']+'\nSource : '+info['source']})
    for code, name in [('ASSUREUR','Assureur de test'),('EPI-FOURN','Fournisseur EPI de test'),('MEDICAL-FOURN','Prestataire médical de test')]:
        E['res.partner'].create({'name':SIM+name,'is_company':True,'company_id':c.id,
            'ref':'RECETTE-METIER-'+code,'supplier_rank':1,'country_id':E.ref('base.cm').id,
            'comment':'Prestataire fictif; aucune commande ni paiement externe.'})
    for args in [
        ('RECRUT','Recrutement spécialisé',450000,False,True,'service'),
        ('ASSURANCE','Assurance maladie MAD',S['assurance_unitaire'],True,False,'service'),
        ('EPI','Kit EPI physique',S['epi_unitaire'],True,False,'consu'),
        ('MEDICAL','Visite médicale administrative',S['visite_unitaire'],True,False,'service'),
        ('REFAC','Frais de mission refacturables',0,False,True,'service'),
        ('SOURCE','Reconstitution documentaire – ne pas facturer',0,False,True,'service'),
        ('TRANSPORT','Transport interne de test',0,False,False,'service'),
        ('FORMATION','Formation professionnelle',125000,False,True,'service'),
        ('IT','Prestation IT',800000,False,True,'service'),
        ('RH','Conseil RH',250000,False,True,'service'),
    ]:
        make_product(*args,expense=args[0]=='TRANSPORT')
    print('4 comptes commerciaux réels, 3 fournisseurs fictifs, catalogue de recette.',flush=True)

def opportunity(code, name, service, revenue=0, description='', days=7, qualified=True):
    p=partner(code)
    sales=user('sales.demo')
    stages=E['crm.stage'].search([('is_won','=',False),('team_id','=',False)],order='sequence,id')
    vals={'name':P+name,'type':'opportunity','partner_id':p.id,'company_id':c.id,
          'user_id':sales.id,'korv_service':service,'expected_revenue':revenue,
          'date_deadline':today+timedelta(days=30),'description':description}
    if not revenue:
        stages=stages.filtered(lambda stage:not stage.korv_require_amount)
        if not stages:raise RuntimeError('Aucune étape CRM ne permet la qualification sans montant.')
    if stages: vals['stage_id']=stages[min(1 if qualified else 0,len(stages)-1)].id
    lead=E['crm.lead'].create(vals)
    lead.activity_schedule('mail.mail_activity_data_todo',date_deadline=today+timedelta(days=days),
                           summary='RECETTE — Vérifier besoin, budget et décision',user_id=sales.id)
    return lead

def setup_sales():
    scs=fixture['scs_alid_document']; ocp=fixture['ocp']
    opportunity('TAM','TAM — suivi du compte MAD','mad',description='Compte historique. Contrat et chiffrage de recette simulés; ne pas assimiler à un contrat signé.',days=-2)
    opportunity('SCS','SCS — recrutement spécialisé / relation ALID à clarifier','recruitment',description=fixture['comptes']['SCS']['note'],days=2)
    lead=opportunity('ALID','ALID — recrutement spécialisé','recruitment',scs['total_previsionnel'],
                     'Montant prévisionnel du document source. Aucun encaissement confirmé. Relation commerciale avec SCS à vérifier.',days=-1)
    E['sale.order'].create({'partner_id':partner('ALID').id,'company_id':c.id,'user_id':user('sales.demo').id,
        'opportunity_id':lead.id,'client_order_ref':'RECETTE – Proforma n° 0002 – non officielle',
        'korv_service':'recruitment','korv_document_kind':'proposal',
        'korv_proposal_context':'Reconstitution de la valeur prévisionnelle figurant dans le document source; contenu détaillé à valider.',
        'korv_proposal_scope':'Recrutement spécialisé. Les postes et quantités ne sont pas établis par la facture.',
        'korv_proposal_terms':'Acompte documentaire 700 000 XAF, solde 2 175 000 XAF. Aucun encaissement confirmé. NE PAS ENVOYER.',
        'order_line':[Command.create({'product_id':product('RECRUT').id,'name':DOC+'Prestation prévisionnelle de recrutement spécialisé',
             'product_uom_qty':1,'price_unit':scs['total_previsionnel'],'tax_id':[Command.clear()]})]})
    opportunity('OCP','OCP — chauffeur / officier de transport','mad',description=ocp['besoin']+' ; salaire net mensuel envisagé : '+str(ocp['salaire_net_mensuel_indicatif'])+' XAF. '+ocp['note']+' Responsable historique : '+ocp['responsable_historique']+'.',days=-3)
    for label in ocp['autres_besoins']:
        opportunity('OCP','OCP — '+label,'other',description='Piste commerciale identifiée; budget et périmètre à qualifier. Aucun engagement confirmé.',days=7,qualified=False)
    for i in range(6):
        m=today.replace(day=1)-relativedelta(months=i)
        E['korv.sales.target'].create({'company_id':c.id,'user_id':user('sales.demo').id,'month':m,
            'target':S['objectif_commandes_mensuel'],'target_leads':12,'target_quotes':6,
            'target_won':3,'target_meetings':8})
    print('7 opportunités, 1 proposition ALID brouillon, 6 objectifs simulés; OCP sans CA inventé.',flush=True)

def document_invoice(p, ref, invoice_date, title, narration, lines):
    journal=E['account.journal'].search([('company_id','=',c.id),('type','=','sale'),('active','=',True)],limit=1)
    rec=E['account.move'].with_company(c).create({'move_type':'out_invoice','company_id':c.id,'journal_id':journal.id,
        'partner_id':p.id,'currency_id':c.currency_id.id,'invoice_date':invoice_date,'ref':ref,'invoice_title':title,
        'invoice_subject':title,'narration':narration,'invoice_payment_term_id':False,
        'invoice_line_ids':[Command.create({'product_id':product('SOURCE').id,'name':line['libelle'],
            'quantity':1,'price_unit':line['montant'],'tax_ids':[Command.clear()]}) for line in lines]})
    if rec.state!='draft': raise RuntimeError('Une reconstitution documentaire doit rester en brouillon.')
    return rec

def setup_documents():
    tam=fixture['tam_document']; scs=fixture['scs_alid_document']
    m=document_invoice(partner('TAM'),'RECETTE-TAM-DOC-2026-11',date.fromisoformat(tam['date']),
          DOC+'TAM novembre 2026 — écart à arbitrer',
          'SOURCE : '+tam['fichier']+' ; numéro affiché '+tam['numero_affiche']+'. Total affiché '+str(tam['total_affiche'])+' XAF, somme des lignes '+str(tam['total_lignes'])+' XAF, écart '+str(tam['ecart'])+' XAF. '+tam['anomalies']+' Taux 0% reproduit uniquement pour le contrôle documentaire, pas une validation fiscale. Indépendant du circuit CRA simulé.',tam['lignes'])
    if not c.currency_id.is_zero(m.amount_total-tam['total_lignes']):raise RuntimeError('TAM : écart de reproduction des lignes.')
    m2=document_invoice(partner('ALID'),'RECETTE-ALID-ACOMPTE-2026-12',date.fromisoformat(scs['date']),
          DOC+'Acompte recrutement spécialisé ALID',
          'SOURCE : '+scs['numero']+' / '+scs['reference']+'. Total prévisionnel '+str(scs['total_previsionnel'])+' XAF ; acompte '+str(scs['acompte'])+' XAF ; solde '+str(scs['solde'])+' XAF. '+scs['note']+' Reconstitution indépendante du devis : ne pas créer un deuxième acompte sur la même affaire. Pour le test natif d’acompte, utiliser un scénario distinct ou annuler ce brouillon. Taux 0% recopié du document uniquement.',
          [{'libelle':'Acompte sur prestations de recrutement spécialisé (reconstitution)', 'montant':scs['acompte']}])
    m2.invoice_date_due=date.fromisoformat(scs['date'])
    if not c.currency_id.is_zero(m2.amount_total-scs['acompte']):raise RuntimeError('ALID : écart de reproduction de l’acompte.')
    print('Deux brouillons documentaires : TAM',m.amount_total,'et ALID',m2.amount_total,'— non comptabilisés.',flush=True)

def setup_tam_contract():
    p=partner('TAM'); day_product=E.ref('korv_staffing.product_consultant_day')
    sales=user('sales.demo')
    order=E['sale.order'].create({'partner_id':p.id,'company_id':c.id,'user_id':sales.id,
        'client_order_ref':'RECETTE-TAM-CRA-SIM-2026','korv_service':'mad','korv_billing_mode':'cra',
        'note':SIM+'Contrat de recette au jour. 13 200 FCFA/jour vendus et 12 000 FCFA/jour de coût, hors achats; aucun tarif individuel historique confirmé.',
        'order_line':[Command.create({'product_id':day_product.id,'name':SIM+'MAD – contrat de test CRA',
            'product_uom_qty':27*22,'price_unit':S['tam_tarif_jour'],'product_uom':day_product.uom_id.id})]})
    order.action_confirm()
    order.date_order=datetime.combine(date.fromisoformat(fixture['tam_periodes'][0]['debut']),time(10))
    periods=fixture['tam_periodes']
    for i in range(1,28):
        # Le nombre est ancré dans l'historique; les identités et la chronologie individuelle sont synthétiques.
        inception=periods[0]['debut'] if i<=25 else periods[1]['debut'] if i==26 else periods[2]['debut']
        employee=E['hr.employee'].create({'name':'[SIM] TAM-MAD-%03d'%i,'company_id':c.id,'korv_is_consultant':True,
            'joining_date':date.fromisoformat(inception)})
        mission=E['korv.assignment'].create({'partner_id':p.id,'employee_id':employee.id,'company_id':c.id,
            'currency_id':c.currency_id.id,'user_id':sales.id,'product_id':day_product.id,'sale_order_id':order.id,
            'assignment_type':'interim','billing_unit':'day','sale_rate':S['tam_tarif_jour'],
            'cost_rate':S['tam_cout_jour_hors_achats'],'date_start':date.fromisoformat(inception),
            'job_title':SIM+'MAD – support opérationnel','work_location':'Douala (site simulé)',
            'client_po_ref':'RECETTE-TAM-CRA-SIM-2026','note':SIM+'Affectation anonymisée et synthétique; coût de base hors achats et frais additionnels.'})
        mission.action_confirm(); mission.action_start()
    print('Commande CRA exclusive simulée :',order.name,'; 27 MAD anonymisés.',flush=True)

def build_period(begin,end,missions,label,validate=False,source_totals=None):
    sheets=E['korv.timesheet'].create([{'assignment_id':m.id,'period_start':begin,'period_end':end,'quantity':1,
        'client_validator':'Validation SIMULÉE — aucun accord client réel',
        'note':SIM+label+' — journées, absences, horaires et HS non historiques.'} for m in missions])
    # Saisie ORM par lot : aucun contournement des règles de validation ni des droits.
    # Novembre : reproduire les cumuls de la table de paie corrigée, pas de fausses dates historiques.
    vals=[]
    all_days=[begin+timedelta(days=i) for i in range((end-begin).days+1)]
    weekdays=[d for d in all_days if d.weekday()<5]
    for index,sheet in enumerate(sheets,1):
        if source_totals:
            row=source_totals[sheet.employee_id.name.removeprefix('[SIM] ')]
            if row['presence']+row['absence']>len(weekdays):raise RuntimeError('Calendrier source incompatible.')
            absent=set(weekdays[5:5+row['absence']])
            possible=[d for d in weekdays if d not in absent]
            present=set(possible[-row['presence']:]) if row['presence'] else set()
            sheet.note=SIM+'Novembre : cumuls de présence, absence et HS issus de la préparation de paie corrigée (anonymisés). Dates, horaires et tarif jour simulés. Aucune validation client réelle.'
            for d in all_days:
                status='present' if d in present else 'absence' if d in absent else 'outside' if d in weekdays else 'rest'
                vals.append({'cra_id':sheet.id,'day':d,'status':status,'normal_hours':8 if status=='present' else 0,
                    'worked_days':1 if status=='present' else 0,'absence_days':1 if status=='absence' else 0,
                    'billable_qty':1 if status=='present' else 0,'note':'SIMULATION de ventilation journalière; cumul mensuel source.'})
        else:
            absent_used=False
            for i,d in enumerate(all_days):
                work=d.weekday()<5
                absent=work and index%5==0 and i>=5 and not absent_used
                if absent: absent_used=True
                present=work and not absent
                vals.append({'cra_id':sheet.id,'day':d,'status':'present' if present else 'absence' if absent else 'rest',
                    'normal_hours':8 if present else 0,'worked_days':1 if present else 0,
                    'absence_days':1 if absent else 0,'billable_qty':1 if present else 0,
                    'note':'Simulation — absence de test' if absent else False})
    E['korv.cra.day'].create(vals)
    hs_vals=[]
    for i,sheet in enumerate(sheets,1):
        working=sheet.korv_day_ids.filtered(lambda l:l.status=='present').sorted('day')
        if source_totals:
            row=source_totals[sheet.employee_id.name.removeprefix('[SIM] ')]
            left=row['hs']
            for k,day in enumerate(working):
                if not left:break
                n=min(3,left);left-=n
                hs_vals.append({'day_id':day.id,'start_hour':16.5,'end_hour':16.5+n,
                    'paid_hours':n,'billable_hours':0,'rate_percent':120 if k%2==0 else 130,
                    'reason':SIM+'Ventilation de test du cumul mensuel de paie ; jour, horaire et taux fictifs, facturation client non déterminée.'})
            if left:raise RuntimeError('Ventilation simulée impossible pour '+sheet.employee_id.name)
        elif working and i%3==0:
            for k,day in enumerate(working[:2]):
                hs_vals.append({'day_id':day.id,'start_hour':16.5,'end_hour':18.5+k,
                    'paid_hours':2+k,'billable_hours':2+k,'rate_percent':120 if k==0 else 130,
                    'reason':SIM+'Intervention fictive – taux illustratif non validé juridiquement'})
    if hs_vals: E['korv.cra.hs'].create(hs_vals).action_approve()
    sheets.action_korv_sync_daily()
    if source_totals:
        source=fixture['tam_pointage_novembre']
        if (sum(sheets.korv_day_ids.mapped('worked_days'))!=source['presence_totale'] or
            sum(sheets.mapped('absence_days'))!=source['absence_totale'] or
            sum(sheets.mapped('overtime_hours'))!=source['hs_totales']):
            raise RuntimeError('Cumuls de novembre différents du classeur source.')
    if validate:
        sheets.action_submit();sheets.action_validate()
    print(label,':',len(sheets),'CRA,',len(vals),'pointages,',len(hs_vals),'tranches HS ;',
          'validés en simulation' if validate else 'brouillons',flush=True)

def setup_current_cra():
    build_period(current_start,today,tam_missions(),'Période courante de test des achats',False)
    params.set_param(key('current_start'),current_start.isoformat())
    params.set_param(key('current_end'),today.isoformat())

def setup_historical_period(period):
    source_totals=({r['mad']:r for r in fixture['tam_pointage_novembre']['lignes']}
                   if period['label']=='Novembre 2026' else None)
    build_period(date.fromisoformat(period['debut']),date.fromisoformat(period['fin']),
                 tam_missions()[:period['effectif']],period['label'],True,source_totals)

def current_sheets():
    start=params.get_param(key('current_start'))
    end=params.get_param(key('current_end'))
    if not start or not end:raise RuntimeError('Période de test courante non chargée.')
    return E['korv.timesheet'].search([('assignment_id','in',tam_missions().ids),('period_start','=',start),('period_end','=',end)]).sorted(lambda r:r.employee_id.name)

def setup_collective_purchase(kind, code, supplier, n, unit, treatment, months=None):
    m=tam_missions()[:n]
    # Le produit de santé est un service reçu administrativement; EPI physiques via stock.
    date_start=date.fromisoformat(params.get_param(key('current_end')))
    expiry=date_start+relativedelta(months=months or 12)-timedelta(days=1)
    w=E['korv.mad.collective.purchase'].create({'company_id':c.id,'partner_id':partner('TAM').id,
        'supplier_id':partner(supplier).id,'product_id':product(code).id,'category':kind,'treatment':treatment,
        'all_active':False,'assignment_ids':[Command.set(m.ids)],'quantity':1,'unit_price':unit,
        'start_date':date_start,'expiry_date':expiry,'renewal_months':str(months) if months else False,
        'auto_prepare_renewal':False,'make_requirements':True})
    po=E['purchase.order'].browse(w.action_generate()['res_id'])
    po.partner_ref='RECETTE-METIER-'+code
    if len(po.order_line)!=n: raise RuntimeError('Nombre inattendu de lignes collectives : '+code)
    print(code,':',n,'lignes pour',po.amount_untaxed,'XAF HT — commande en brouillon.',flush=True)
    return po

def setup_health():
    po=setup_collective_purchase('health','ASSURANCE','ASSUREUR',27,S['assurance_unitaire'],'separate',1)
    po.button_confirm()
    if po.state!='purchase':raise RuntimeError('Commande assurance non confirmée — vérifier la double validation achats.')
    for line in po.order_line: line.qty_received=1
    po.action_korv_sync_requirements()
    req=E['korv.mad.requirement'].search([('purchase_line_id','in',po.order_line.ids),('state','=','received')])
    if len(req)!=27:raise RuntimeError('27 couvertures réceptionnées attendues.')
    req.write({'reference':SIM+'Attestation administrative fictive — '+S['assurance_note']})
    req.action_confirm_handover()
    # Renouvellement manuel/automatique à tester; cron volontairement inactif.
    print('27 couvertures fictives en vigueur, prochain renouvellement mensuel à préparer.',flush=True)

def setup_other_purchases():
    setup_collective_purchase('ppe','EPI','EPI-FOURN',S['epi_nombre'],S['epi_unitaire'],'included',12)
    setup_collective_purchase('medical','MEDICAL','MEDICAL-FOURN',S['visite_nombre'],S['visite_unitaire'],'included',12)
    print('EPI et visites : commandes brouillon, réception et signature à réaliser en recette.',flush=True)

def setup_vendor_bill():
    po=one('purchase.order',[('company_id','=',c.id),('partner_ref','=','RECETTE-METIER-ASSURANCE')])
    po.action_create_invoice()
    bills=po.invoice_ids.filtered(lambda r:r.move_type=='in_invoice' and r.state=='draft')
    if len(bills)!=1:raise RuntimeError('Une facture fournisseur simulée attendue.')
    bills.write({'invoice_date':date.fromisoformat(params.get_param(key('current_end'))),
        'ref':'RECETTE-METIER-ASSURANCE-SIM','narration':SIM+'Facture de l’assureur fictif. Ne pas payer. '+S['assurance_note']})
    bills.action_post()
    if not c.currency_id.is_zero(bills.amount_untaxed-27*S['assurance_unitaire']):
        raise RuntimeError('Montant HT assurance simulée inattendu.')
    print('Facture fournisseur simulée comptabilisée :',bills.name,bills.amount_untaxed,'XAF HT.',flush=True)

def setup_costs():
    sheets=current_sheets().filtered(lambda r:r.state=='draft')
    if len(sheets)<2:raise RuntimeError('Deux CRA de la période courante attendus.')
    for sheet in sheets[:2]:
        sheet.action_korv_import_purchase_costs()
        if not c.currency_id.is_zero(sheet.korv_purchase_cost-S['assurance_unitaire']):
            raise RuntimeError('Coût d’assurance imputé inattendu.')
        # En début de mois, un CRA peut encore avoir zéro jour; il reste en brouillon.
        if sheet.quantity>0 or sheet.extra_amount>0:
            sheet.action_submit();sheet.action_validate()
    print('Deux CRA avec assurance imputée une seule fois; les autres à traiter manuellement.',flush=True)

def demo_account(code,name,kind):
    a=E['account.account'].search([('company_id','=',c.id),('code','=',code)],limit=1)
    if a:
        if a.name!=SIM+name or a.account_type!=kind:raise RuntimeError('Code comptable de recette en conflit : '+code)
        return a
    return E['account.account'].create({'company_id':c.id,'code':code,'name':SIM+name,'account_type':kind})

def setup_treasury():
    cash=demo_account('571997','Caisse mission TAM','asset_cash')
    advances=demo_account('471997','Avances MAD','asset_current')
    opening=demo_account('101997','Fonds fictifs de recette','equity')
    demo_account('628997','Frais mission fictifs','expense')
    j=E['account.journal'].search([('company_id','=',c.id),('code','=','KTM')],limit=1)
    if not j:j=E['account.journal'].create({'name':SIM+'Caisse missions TAM','code':'KTM','type':'cash','company_id':c.id,'default_account_id':cash.id})
    if j.default_account_id!=cash:raise RuntimeError('Le journal KTM n’est pas le journal fictif attendu.')
    general=E['account.journal'].search([('company_id','=',c.id),('type','=','general'),('active','=',True)],limit=1)
    if not general:raise RuntimeError('Journal divers absent.')
    c.write({'korv_default_cash_journal_id':j.id,'korv_advance_account_id':advances.id,
        'korv_settlement_journal_id':general.id,'korv_rebill_product_id':product('REFAC').id,
        'korv_advance_approval_mode':'strict','korv_advance_simple_limit':100000})
    opening_move=E['account.move'].create({'move_type':'entry','company_id':c.id,'journal_id':general.id,'date':today,
        'ref':'RECETTE-METIER-OUVERTURE-CAISSE-SIM','line_ids':[
            Command.create({'name':SIM+'Alimentation de caisse','account_id':cash.id,'debit':S['caisse_initiale'],'credit':0}),
            Command.create({'name':SIM+'Fonds fictifs','account_id':opening.id,'debit':0,'credit':S['caisse_initiale']})]})
    opening_move.action_post()
    bank=E['res.bank'].create({'name':'[RECETTE] BANQUE FICTIVE — NE PAS PAYER'})
    number=E['res.partner.bank'].create({'partner_id':c.partner_id.id,'bank_id':bank.id,
        'acc_number':'DEMO0000000000','currency_id':c.currency_id.id})
    c.korv_invoice_bank_id=number.id
    print('Caisse fictive KTM :',S['caisse_initiale'],'XAF ; coordonnées bancaires fictives.',flush=True)

def setup_advances():
    m=tam_missions(); requester=user('mad.demo'); approver=user('approb.demo'); finance=user('finance.demo')
    A=E['korv.mission.advance']
    for i,status in enumerate(['Brouillon','Soumise','Approuvée','Décaissée']):
        r=A.with_user(requester).create({'company_id':c.id,'assignment_id':m[i].id,'request_date':today,
            'due_date':today+timedelta(days=7),'amount':S['avances'][i],
            'purpose':SIM+'TAM – déplacement fictif – '+status,'payment_method':'cash'})
        if i>=1:r.action_submit()
        if i>=2:r.with_user(approver).action_approve()
        if i==3:
            r=r.with_user(finance)
            r.write({'journal_id':c.korv_default_cash_journal_id.id,'proposed_disbursement_date':today,
                'payment_reference':'RECETTE — preuve fictive, aucun fonds réel'})
            r.action_disburse();r.action_acknowledge()
            ops=E['korv.advance.operation'].with_user(finance)
            expense=ops.create({'advance_id':r.id,'name':SIM+'Transport fictif TAM','date':today,'kind':'expense',
                'category':'transport','amount':S['depense_justifiee'],'refacturable':True,
                'expense_account_id':demo_account('628997','Frais mission fictifs','expense').id,
                'evidence_note':SIM+'Justificatif interne fictif, non utilisable en production'})
            expense.action_post()
            ret=ops.create({'advance_id':r.id,'name':SIM+'Reliquat fictif TAM','date':today,'kind':'return',
                'amount':S['restitution'],'refacturable':False,'evidence_note':SIM+'Restitution fictive'})
            ret.action_post()
            if not c.currency_id.is_zero(r.open_amount-S['solde_avance_attendu']):raise RuntimeError('Solde de l’avance inattendu.')
    print('4 avances fictives TAM ; caisse attendue 860 000, 50 000 XAF à justifier et 90 000 XAF à refacturer.',flush=True)

def setup_collection():
    # Un seul exemple natif CRA, distinct du brouillon historique de novembre.
    p=fixture['tam_periodes'][0]
    sheets=E['korv.timesheet'].search([('assignment_id','in',tam_missions().ids),('period_start','=',p['debut']),
              ('state','=','validated')]).sorted(lambda r:r.employee_id.name)[:3]
    if len(sheets)!=3:raise RuntimeError('Trois CRA validés de septembre attendus.')
    action=sheets.action_create_invoices()
    invoice=E['account.move'].browse(action['res_id'])
    invoice.write({'invoice_date':date(2026,9,25),'invoice_payment_term_id':False,'invoice_date_due':date(2026,10,10),
        'invoice_title':SIM+'Facture CRA de recette — septembre 2026',
        'invoice_subject':SIM+'3 MAD anonymisés — exemple recouvrement',
        'narration':SIM+'Facture de test créée exclusivement depuis les CRA synthétiques. Aucun paiement réel; ne pas envoyer.',
        'korv_collection_owner':user('finance.demo').id,'korv_collection_note':'SIMULATION — créance de test, aucun état de paiement réel.'})
    invoice.action_post()
    invoice.action_korv_collection()
    print('Facture CRA simulée comptabilisée :',invoice.name,'— solde fictif',invoice.amount_residual,'XAF.',flush=True)

def setup_recruitment():
    quote=one('sale.order',[('company_id','=',c.id),('client_order_ref','=','RECETTE – Proforma n° 0002 – non officielle')])
    jobs=[('ALID','Poste spécialisé A (intitulé fictif)','placement',5),
          ('ALID','Poste spécialisé B (intitulé fictif)','placement',5),
          ('OCP','Chauffeur / officier de transport – besoin connu, mandat simulé','staffing',3)]
    for j,(code,label,kind,n) in enumerate(jobs,1):
        vals={'name':SIM+label,'company_id':c.id,'korv_client_id':partner(code).id,'korv_mandate_type':kind,
              'korv_currency_id':c.currency_id.id,'korv_deadline':today+timedelta(days=30),'no_of_recruitment':1}
        if code=='ALID': vals['korv_sale_order_id']=quote.id
        job=E['hr.job'].create(vals)
        for i in range(1,n+1):
            E['hr.applicant'].create({'name':SIM+'Candidature %s-%02d-%02d'%(code,j,i),
                'partner_name':'[SIM] Candidat %s-%02d-%02d'%(code,j,i),'job_id':job.id,'company_id':c.id,
                'email_from':'metier-candidat-%s-%s@example.invalid'%(j,i),'korv_currency_id':c.currency_id.id})
    print('3 mandats de simulation, 13 candidats fictifs; aucun CV ni donnée personnelle réelle.',flush=True)

def setup_internal():
    project=E['project.project'].create({'name':SIM+'KORV — Recette interne ERP',
        'company_id':c.id,'korv_delivery_model':'internal','korv_budget_amount':0,'allocated_hours':80})
    for name in ('Recette CRM','Recette MAD et CRA','Recette Finance'):
        E['project.task'].create({'name':SIM+name,'project_id':project.id})
    E['korv.project.risk'].create({'name':SIM+'Écart de données source TAM','project_id':project.id,
        'probability':'3','impact':'3','due_date':today+timedelta(days=7),'mitigation':'Arbitrer les écarts des documents source avant toute reprise réelle.'})
    print('Projet IT interne fictif ; aucun contrat IT inventé avec TAM, SCS ou OCP.',flush=True)

def setup_expenses():
    # Dépenses internes, sans refacturation automatique ni remboursement réel.
    emp=E['hr.employee'].search([('user_id','=',user('sales.demo').id),('company_id','=',c.id)],limit=1)
    if not emp: emp=E['hr.employee'].create({'name':'[SIM] Commercial KORV','company_id':c.id,'user_id':user('sales.demo').id})
    model=E['hr.expense']
    for name,amount,cost_center in [('Transport rendez-vous commercial',25000,'sales'),('Déplacement administratif',15000,'admin')]:
        vals={'name':SIM+name,'employee_id':emp.id,'product_id':product('TRANSPORT').id,'date':today,
              'company_id':c.id,'currency_id':c.currency_id.id,'payment_mode':'own_account','korv_cost_center':cost_center}
        if 'total_amount_currency' in model._fields:
            vals['total_amount_currency']=amount
        elif 'unit_amount' in model._fields:
            vals['unit_amount']=amount;vals['quantity']=1
        else: raise RuntimeError('Champ de montant note de frais non reconnu.')
        exp=model.create(vals)
        if 'total_amount_currency' in model._fields and not c.currency_id.is_zero(exp.total_amount_currency-amount):
            raise RuntimeError('Montant de note de frais inattendu : '+name)
    print('2 notes de frais internes fictives, en brouillon, sans remboursement.',flush=True)

stage('partners',setup_partners)
stage('sales',setup_sales,('partners',))
stage('documents',setup_documents,('partners',))
stage('tam_contract',setup_tam_contract,('partners',))
for i,period in enumerate(fixture['tam_periodes'],1):
    stage('tam_historical_%s'%i,lambda period=period:setup_historical_period(period),('tam_contract',))
stage('tam_current',setup_current_cra,('tam_contract','tam_historical_3'))
stage('health',setup_health,('tam_current',))
stage('other_purchases',setup_other_purchases,('tam_current',))
stage('vendor_bill',setup_vendor_bill,('health',))
stage('costs',setup_costs,('vendor_bill','tam_current'))
stage('treasury',setup_treasury,('partners',))
stage('advances',setup_advances,('treasury','tam_contract'))
stage('collection',setup_collection,('tam_historical_1',))
stage('recruitment',setup_recruitment,('sales',))
stage('internal_it',setup_internal,('partners',))
stage('expenses',setup_expenses,('partners',))
if errors:
    print('RECETTE METIER PARTIELLE — ETAPES EN ECHEC OU IGNOREES :',', '.join(errors),flush=True)
    raise RuntimeError('Corriger les étapes signalées, puis relancer le chargement. Les étapes réussies sont conservées.')
print('INJECTION METIER TERMINEE — TAM / SCS / ALID INDUSTRIES / OCP',flush=True)
