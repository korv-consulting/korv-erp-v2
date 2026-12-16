from datetime import date
from odoo.tests import TransactionCase, tagged
from odoo.exceptions import AccessError, ValidationError, UserError

@tagged('post_install','-at_install')
class TestStaffingFusion(TransactionCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company=cls.env.company
        cls.client=cls.env['res.partner'].create({'name':'Client recette V4','is_company':True})
        cls.employee=cls.env['hr.employee'].create({'name':'Consultant recette V4','company_id':cls.company.id})
        cls.product=cls.env.ref('korv_staffing.product_consultant_day')
        cls.mission=cls.env['korv.assignment'].create({'partner_id':cls.client.id,'employee_id':cls.employee.id,'company_id':cls.company.id,'currency_id':cls.company.currency_id.id,'product_id':cls.product.id,'sale_rate':100,'cost_rate':70,'date_start':date(2026,1,1)})

    def _sheet(self,start=date(2026,1,1),end=date(2026,1,31)):
        return self.env['korv.timesheet'].create({'assignment_id':self.mission.id,'period_start':start,'period_end':end,'quantity':10})

    def test_margin_and_overlap(self):
        sheet=self._sheet()
        self.assertAlmostEqual(sheet.amount_total,1000)
        self.assertAlmostEqual(sheet.margin,300)
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self._sheet(date(2026,1,20),date(2026,2,20))

    def test_no_direct_invoice_state(self):
        sheet=self._sheet()
        with self.assertRaises(AccessError):
            sheet.write({'state':'invoiced'})

    def test_standard_billing_blocked_on_cra_order(self):
        order=self.env['sale.order'].create({'partner_id':self.client.id,'company_id':self.company.id,'korv_billing_mode':'cra'})
        with self.assertRaises(UserError):
            order._create_invoices()

    def test_no_direct_validation_from_draft(self):
        sheet=self._sheet()
        with self.assertRaises(UserError):
            sheet.action_validate()
