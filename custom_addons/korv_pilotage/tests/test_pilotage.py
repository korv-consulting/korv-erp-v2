from odoo.tests import TransactionCase, tagged
from odoo import fields

@tagged('post_install', '-at_install')
class TestPilotage(TransactionCase):
    def test_pipeline_weight(self):
        lead = self.env['crm.lead'].create({'name':'Test KORV','type':'opportunity','company_id':self.env.company.id,'expected_revenue':1000,'probability':30})
        lead.probability = 30
        self.assertAlmostEqual(lead.korv_weighted, 300)

    def test_schedule_once(self):
        lead = self.env['crm.lead'].create({'name':'Test relance','type':'opportunity','user_id':self.env.user.id,'company_id':self.env.company.id})
        vals = {'next_action':'Appel','next_action_date':fields.Date.today()}
        lead.write(vals)
        lead.action_korv_schedule()
        lead.write(vals)
        lead.action_korv_schedule()
        self.assertEqual(len(lead.activity_ids.filtered(lambda a: a.summary == 'Appel')), 1)
        self.assertFalse(lead.next_action_date)

    def test_dashboard_scope(self):
        dashboard = self.env['korv.dashboard'].create({})
        self.assertEqual(dashboard.company_id, self.env.company)
        self.assertGreaterEqual(dashboard.lead_count, 0)
