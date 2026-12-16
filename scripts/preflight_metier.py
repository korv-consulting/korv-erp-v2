# Garde-fou : ne jamais lancer les données métier sur une base de production.
if env.cr.dbname != 'korv_recette_metier':
    raise RuntimeError('Base korv_recette_metier uniquement.')
company = env.company
params = env['ir.config_parameter'].sudo()
marker = 'korv.metier.v1.initialized.%s' % company.id
if not env['ir.module.module'].search_count([('name','=','korv_business_v5'),('state','=','installed')]):
    raise RuntimeError('Installer KORV ERP avant chargement métier.')
if env['ir.mail_server'].sudo().search_count([]):
    raise RuntimeError('Serveur SMTP configuré : utiliser une base de recette isolée sans envoi externe.')
if not params.get_param(marker):
    for model in ('sale.order','crm.lead','account.move','korv.assignment','korv.mission.advance','purchase.order'):
        if env[model].sudo().with_context(active_test=False).search_count([]):
            raise RuntimeError('Base non vierge (%s). Créez une base de recette neuve, sans données Odoo de démonstration.' % model)
    if env['res.partner'].sudo().search_count([('ref','=like','RECETTE-METIER-%')]):
        raise RuntimeError('Référentiel métier déjà présent sans marqueur de chargement.')
    params.set_param(marker,'1')
    env.cr.commit()
print('PRECONTROLE METIER OK — base de recette isolée uniquement',flush=True)
