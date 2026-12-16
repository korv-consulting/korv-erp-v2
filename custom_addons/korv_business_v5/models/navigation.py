from odoo import models

class Dashboard(models.TransientModel):
    _inherit='korv.dashboard'

    def _korv_quick_actions(self):
        original=super()._korv_quick_actions()
        # L'action Devis native inclut parfois les commandes. Actions V5 distinctes.
        original=[x for x in original if x['xmlid'] not in ('sale.action_quotations',)]
        actions=[
            ('sales','Document commercial rapide','action_quick_document','korv.quick.document','sales_team.group_sale_salesman'),
            ('sales','Devis','action_quotes','sale.order','sales_team.group_sale_salesman'),
            ('sales','Commandes et contrats','action_orders','sale.order','sales_team.group_sale_salesman'),
            ('ops','Pointage journalier','action_days','korv.cra.day','korv_base.group_korv_user'),
            ('ops','Heures supplémentaires','action_hs','korv.cra.hs','korv_base.group_korv_user'),
            ('ops','Couvertures et EPI','action_requirements','korv.mad.requirement','korv_base.group_korv_user'),
            ('ops','Nouvel achat collectif MAD','action_collective_purchase','korv.mad.collective.purchase','purchase.group_purchase_user'),
            ('ops','Renouvellements à traiter','action_renewal_requirements','korv.mad.requirement','korv_base.group_korv_user'),
            ('ops','Avances de mission','action_advances','korv.mission.advance','korv_business_v5.group_treasury_request'),
            ('ops','Candidatures','action_applicants','hr.applicant','hr_recruitment.group_hr_recruitment_user'),
            ('ops','RH / collaborateurs','action_employees','hr.employee','hr.group_hr_user'),
            ('ops','Projets IT','action_projects','project.project','project.group_project_user'),
            ('finance','Avances de mission','action_advances','korv.mission.advance','korv_business_v5.group_treasury_request'),
            ('finance','Trésorerie et caisses','action_treasury','korv.treasury.snapshot','korv_business_v5.group_treasury_finance'),
            ('finance','Imputations achats aux CRA','action_cra_purchase_costs','korv.cra.purchase.cost','korv_business_v5.group_treasury_finance'),
            ('finance','Achats fournisseurs','action_purchase','purchase.order','purchase.group_purchase_user'),
            ('finance','Notes de frais','action_expenses','hr.expense','base.group_user'),
            ('finance','Facture rapide (brouillon)','action_quick_invoice','korv.quick.document','account.group_account_invoice'),
        ]
        for section,label,xid,model,group in actions:
            if self.env.user.has_group(group) and self.env[model].check_access_rights('read',raise_exception=False):
                original.append(dict(section=section,label=label,xmlid='korv_business_v5.'+xid))
        return original
