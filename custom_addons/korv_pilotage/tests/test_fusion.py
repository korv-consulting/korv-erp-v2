from odoo.tests import TransactionCase, tagged
from odoo.exceptions import AccessError, ValidationError
from odoo import fields

@tagged('post_install','-at_install')
class TestFusion(TransactionCase):
    def test_scope_and_invalid_date(self):
        dashboard=self.env['korv.dashboard']
        with self.assertRaises(AccessError):
            dashboard.interactive_data(-1,'2026-01-01','2026-01-31')
        with self.assertRaises(ValidationError):
            dashboard.interactive_data(self.env.company.id,'2026-02-01','2026-01-01')

    def test_duplicate_nui_blocked(self):
        partner=self.env['res.partner'].create({'name':'Société test A','is_company':True,'nui':'V4-TEST-UNIQUE','company_id':self.env.company.id})
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.env['res.partner'].create({'name':'Société test B','is_company':True,'nui':'v4-test-unique','company_id':self.env.company.id})

    def test_monthly_legacy_no_new_entry(self):
        from odoo.exceptions import UserError
        with self.assertRaises(UserError):
            self.env['korv.monthly.service'].create({})

    def test_goal_company_currency(self):
        obj=self.env['korv.sales.target'].create({'company_id':self.env.company.id,'user_id':self.env.user.id,'month':fields.Date.today().replace(day=1),'target':1000})
        self.assertEqual(obj.currency_id,self.env.company.currency_id)
        self.assertGreaterEqual(obj.actual,0)
