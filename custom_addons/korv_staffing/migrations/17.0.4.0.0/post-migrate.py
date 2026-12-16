def migrate(cr, version):
    cr.execute("""UPDATE ir_cron SET active=FALSE WHERE id IN (SELECT res_id FROM ir_model_data WHERE module='korv_staffing' AND name IN ('ir_cron_korv_overdue_invoices','ir_cron_korv_assignment_daily') AND model='ir.cron')""")
