# Uniquement dans une base de démonstration isolée. Aucun compte de production.
import os
from odoo import Command, api
if env.cr.dbname not in ('korv_demo', 'korv_recette_metier'): raise RuntimeError('Bases de recette isolées uniquement')
password=os.environ.get('KORV_DEMO_PASSWORD','')
if len(password)<12:raise RuntimeError('Mot de passe des utilisateurs DEMO : au moins 12 caractères.')
c=env.company
E=api.Environment(env.cr,env.ref('base.user_admin').id,dict(env.context,allowed_company_ids=[c.id],tracking_disable=True,mail_create_nosubscribe=True),su=True)
users=E['res.users'].with_context(no_reset_password=True)
roles={
 'mad.demo':('Gestionnaire MAD',['korv_pilotage.role_ops','purchase.group_purchase_user']),
 'approb.demo':('Responsable MAD',['korv_pilotage.role_ops_manager','purchase.group_purchase_manager','korv_business_v5.group_treasury_approve']),
 'finance.demo':('Finance / Caisse',['korv_pilotage.role_finance','korv_business_v5.group_treasury_finance','purchase.group_purchase_user']),
 'sales.demo':('Commercial',['korv_pilotage.role_sales']),
 'achats.demo':('Achats',['purchase.group_purchase_manager','korv_base.group_korv_user']),
 'rh.demo':('RH / Recrutement',['hr.group_hr_manager','korv_pilotage.role_recruitment']),
 'it.demo':('Projets IT',['korv_pilotage.role_project']),
}
for login,(label,xmlids) in roles.items():
    login+='@example.invalid'
    u=users.search([('login','=',login)],limit=1)
    if u and (not u.name.startswith('[DEMO KORV]') or c not in u.company_ids):raise RuntimeError('Compte existant non DEMO : '+login)
    groups=[E.ref('base.group_user').id]+[E.ref(x).id for x in xmlids]
    vals={'name':'[DEMO KORV] '+label,'login':login,'email':login,'company_id':c.id,'company_ids':[Command.set([c.id])], 'groups_id':[Command.set(groups)],'tz':'Africa/Douala','password':password}
    if u:u.write(vals)
    else:users.create(vals)
admin=E.user
admin.write({'groups_id':[Command.link(E.ref(g).id) for g in ['korv_base.group_korv_manager','korv_pilotage.role_ops_manager','korv_pilotage.role_finance','korv_business_v5.group_treasury_approve','korv_business_v5.group_treasury_finance','sales_team.group_sale_manager','purchase.group_purchase_manager']]})
c.write({'korv_advance_notify_approver_id':users.search([('login','=','approb.demo@example.invalid')],limit=1).id,'korv_advance_notify_cashier_id':users.search([('login','=','finance.demo@example.invalid')],limit=1).id})
E.cr.commit()
print('PROFILS DE RECETTE ACTIVES — mot de passe DEMO saisi dans le terminal, différent de celui de l’administrateur.')
for login in roles:print(login+'@example.invalid')
