from odoo.tests import TransactionCase, tagged
from odoo.exceptions import ValidationError
from odoo.osv import expression

@tagged('post_install','-at_install')
class TestV5(TransactionCase):
    def test_portfolio_excludes_private_contacts(self):
        company=self.env.company
        model=self.env['res.partner']
        p=model.create({'name':'V5 Test prospect','is_company':True,'company_id':company.id,'korv_relationship':'prospect'})
        private=model.create({'name':'V5 Test candidature','is_company':False,'company_id':company.id})
        domain=[('is_company','=',True),('parent_id','=',False),'|',('korv_relationship','!=',False),('customer_rank','>',0)]
        result=model.search(expression.AND([domain,[('id','in',(p|private).ids)]]))
        self.assertEqual(result,p)

    def test_quick_document_line_rejects_negative_quantity(self):
        company=self.env.company
        partner=self.env['res.partner'].create({'name':'V5 Test client','is_company':True})
        product=self.env['product.product'].create({'name':'V5 Test service','detailed_type':'service','sale_ok':True})
        wizard=self.env['korv.quick.document'].create({'company_id':company.id,'partner_id':partner.id,'subject':'Test','service':'hr','kind':'quote'})
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            self.env['korv.quick.document.line'].create({'wizard_id':wizard.id,'product_id':product.id,'quantity':-1,'price_unit':100})

    def test_expected_actions_present(self):
        for name in ('action_advances','action_treasury','action_days','action_hs','action_requirements','action_quick_document','action_mad_purchase_lines'):
            self.assertTrue(self.env.ref('korv_business_v5.'+name).exists())

    def test_collective_purchase_is_unique_per_wizard_and_creates_coverages(self):
        from odoo import fields, Command
        from datetime import timedelta
        admin=self.env.ref('base.user_admin')
        admin.write({'groups_id':[Command.link(self.env.ref(x).id) for x in ('purchase.group_purchase_manager','korv_base.group_korv_manager')]})
        E=self.env['korv.assignment'].with_user(admin).sudo().env
        company=E.company
        client=E['res.partner'].create({'name':'V51 Test Client','is_company':True})
        supplier=E['res.partner'].create({'name':'V51 Test Assureur','is_company':True})
        product=E['product.product'].create({'name':'V51 Test Assurance','detailed_type':'service','purchase_ok':True})
        day_product=E.ref('korv_staffing.product_consultant_day')
        today=fields.Date.today()
        missions=E['korv.assignment']
        for i in range(2):
            employee=E['hr.employee'].create({'name':'V51 MAD %s'%i,'company_id':company.id})
            mission=missions.create({'partner_id':client.id,'employee_id':employee.id,'company_id':company.id,'currency_id':company.currency_id.id,'product_id':day_product.id,'sale_rate':100,'date_start':today,'date_end':today+timedelta(days=365)})
            mission.action_confirm();mission.action_start();missions |= mission
        wiz=E['korv.mad.collective.purchase'].create({'company_id':company.id,'partner_id':client.id,'supplier_id':supplier.id,'product_id':product.id,'category':'health','quantity':1,'unit_price':15,'start_date':today,'expiry_date':today+timedelta(days=20),'renewal_months':'1'})
        result=wiz.action_generate()
        po=E['purchase.order'].browse(result['res_id'])
        self.assertEqual(len(po.order_line),2)
        self.assertEqual(po.order_line.mapped('korv_assignment_id'),missions)
        self.assertEqual(wiz.action_generate()['res_id'],po.id)
        req=E['korv.mad.requirement'].search([('purchase_line_id','in',po.order_line.ids)])
        self.assertEqual(len(req),2)
        self.assertTrue(all(r.state=='planned' for r in req))
        po.button_confirm()
        if po.state=='purchase':
            for line in po.order_line:line.qty_received=1
            po.action_korv_sync_requirements()
            self.assertTrue(all(r.state=='received' for r in req))
            req.action_confirm_handover()
            result=req.action_prepare_renewals_batch()
            renewals=E['korv.mad.requirement'].search([('renewal_of_id','in',req.ids)])
            self.assertEqual(len(renewals),2)
            self.assertEqual(len(req.mapped('renewal_order_id')),1)
            from odoo.exceptions import UserError
            with self.assertRaises(UserError), self.env.cr.savepoint():req.action_prepare_renewals_batch()

    def test_ppe_requires_handover_evidence(self):
        from odoo import fields
        company=self.env.company
        p=self.env['res.partner'].create({'name':'V51 PPE client','is_company':True})
        emp=self.env['hr.employee'].create({'name':'V51 PPE MAD','company_id':company.id})
        m=self.env['korv.assignment'].create({'partner_id':p.id,'employee_id':emp.id,'company_id':company.id,'currency_id':company.currency_id.id,'product_id':self.env.ref('korv_staffing.product_consultant_day').id,'sale_rate':100,'date_start':fields.Date.today()})
        vals={'name':'V51 EPI','company_id':company.id,'assignment_id':m.id,'category':'ppe','state':'active','quantity':1}
        with self.assertRaises(ValidationError), self.env.cr.savepoint():self.env['korv.mad.requirement'].create(vals)

    def test_v51_actions_and_cron_exist(self):
        for name in ('action_collective_purchase','action_renewal_requirements','action_cra_purchase_costs','report_ppe_handover_action','report_authorisation_action','cron_renewal_alerts'):
            self.assertTrue(self.env.ref('korv_business_v5.'+name).exists())
        self.assertFalse(self.env.ref('korv_business_v5.cron_renewal_alerts').active)

    def test_outside_day_and_shifted_period(self):
        from datetime import date
        company=self.env.company
        client=self.env['res.partner'].create({'name':'V511 Test','is_company':True})
        employee=self.env['hr.employee'].create({'name':'V511 MAD','company_id':company.id})
        mission=self.env['korv.assignment'].create({'partner_id':client.id,'employee_id':employee.id,
            'company_id':company.id,'currency_id':company.currency_id.id,'product_id':self.env.ref('korv_staffing.product_consultant_day').id,
            'sale_rate':100,'date_start':date(2026,10,24)})
        sheet=self.env['korv.timesheet'].create({'assignment_id':mission.id,'period_start':date(2026,10,24),'period_end':date(2026,11,24),'quantity':1})
        self.assertEqual(sheet.period_label,'novembre 2026')
        day=self.env['korv.cra.day'].create({'cra_id':sheet.id,'day':date(2026,10,26),'status':'outside'})
        self.assertEqual(sheet._korv_grid(day.day),'H')
        with self.assertRaises(ValidationError), self.env.cr.savepoint():
            day.write({'billable_qty':1})
