# Uniquement dans une base de démonstration isolée.
from odoo import fields
if env.cr.dbname not in ('korv_demo', 'korv_recette_metier'):
    raise RuntimeError('Bases de recette isolées uniquement')
env['ir.config_parameter'].sudo().set_param('report.url', 'http://127.0.0.1:8069')
c=env.company
c=c.with_company(c)
company_domain=[('company_id','=',c.id)]
if c.currency_id.name!='XAF' or c.country_id.code!='CM':
    if env['account.move'].search_count(company_domain) or env['account.account'].with_context(active_test=False).search_count(company_domain) or env['account.journal'].with_context(active_test=False).search_count(company_domain):
        raise RuntimeError('Configuration existante : régler manuellement le pays et la devise sans supprimer les comptes.')
    xaf=env.ref('base.XAF');xaf.active=True
    c.write({'country_id':env.ref('base.cm').id,'currency_id':xaf.id})
if c.name=='My Company':c.name='KORV Consulting Africa'
if not env['account.journal'].search_count(company_domain+[('type','=','sale')]):
    if env['account.move'].search_count(company_domain) or env['account.account'].with_context(active_test=False).search_count(company_domain) or env['account.journal'].with_context(active_test=False).search_count(company_domain):
        raise RuntimeError('Plan comptable partiellement existant : configurer le journal de ventes manuellement.')
    env['account.chart.template'].try_loading('cm',c,install_demo=False)
if not env['account.journal'].search_count(company_domain+[('type','=','sale')]):raise RuntimeError('Journal ventes absent')
if not c.korv_invoice_services:
    c.korv_invoice_services='Conseil en gestion\nGestion des ressources humaines\nRecrutement et évaluations\nTransformation digitale et systèmes d’information\nApplications Web et Mobile\nIntégration ERP et SIRH'
env.cr.commit()
print('Configuration DEMO :',c.name,c.currency_id.name)
