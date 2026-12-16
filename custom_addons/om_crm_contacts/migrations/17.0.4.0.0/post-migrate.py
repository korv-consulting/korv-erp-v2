def migrate(cr, version):
    cr.execute("""UPDATE crm_lead SET expected_revenue=estimated_deal_amount
                   WHERE COALESCE(expected_revenue,0)=0 AND estimated_deal_amount>0""")
    cr.execute("""UPDATE ir_cron SET active=FALSE WHERE id IN (SELECT res_id FROM ir_model_data WHERE module='om_crm_contacts' AND name='ir_cron_crm_inactive_leads' AND model='ir.cron')""")
