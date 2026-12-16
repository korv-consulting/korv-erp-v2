from odoo import api, fields, models, _
from odoo.exceptions import ValidationError, UserError, AccessError
from dateutil.relativedelta import relativedelta
from odoo.tools.float_utils import float_compare
from collections import defaultdict
import logging
_logger=logging.getLogger(__name__)

CATEGORIES=[('health','Assurance maladie'),('ppe','EPI / sécurité'),('medical','Visite / aptitude médicale'),('training','Formation / habilitation'),('equipment','Équipement'),('other','Autre coût MAD')]

class PurchaseLine(models.Model):
    _inherit='purchase.order.line'
    korv_assignment_id=fields.Many2one('korv.assignment',string='Affectation MAD',check_company=True,ondelete='restrict',groups='purchase.group_purchase_user')
    korv_client_id=fields.Many2one(related='korv_assignment_id.partner_id',store=True,string='Client MAD',groups='purchase.group_purchase_user')
    korv_mad_category=fields.Selection(CATEGORIES,string='Nature du coût MAD')
    korv_coverage_start=fields.Date('Début prévu de couverture')
    korv_coverage_expiry=fields.Date('Échéance prévue')
    korv_renewal_months=fields.Selection([('1','Mensuel'),('12','Annuel')],string='Renouvellement')
    korv_cost_treatment=fields.Selection([('included','Inclus dans coût / tarif'),('separate','À refacturer séparément'),('internal','Charge interne')],string='Traitement contractuel',default='included')

class MadRequirement(models.Model):
    _name='korv.mad.requirement'
    _description='Couverture / équipement MAD'
    _inherit=['mail.thread','mail.activity.mixin']
    _order='expiry_date,id'
    _check_company_auto=True
    name=fields.Char('Désignation',required=True)
    company_id=fields.Many2one('res.company',required=True,default=lambda s:s.env.company,string='Société',index=True)
    currency_id=fields.Many2one(related='company_id.currency_id',store=True)
    assignment_id=fields.Many2one('korv.assignment',required=True,ondelete='restrict',check_company=True,string='Affectation MAD')
    employee_id=fields.Many2one(related='assignment_id.employee_id',store=True,string='MAD')
    partner_id=fields.Many2one(related='assignment_id.partner_id',store=True,string='Client')
    category=fields.Selection(CATEGORIES,required=True,string='Type')
    supplier_id=fields.Many2one('res.partner',check_company=True,string='Fournisseur / assureur')
    purchase_line_id=fields.Many2one('purchase.order.line',check_company=True,ondelete='restrict',string='Ligne d’achat',groups='purchase.group_purchase_user')
    start_date=fields.Date('Début / date de mise à disposition',required=True,default=fields.Date.context_today)
    expiry_date=fields.Date('Échéance / renouvellement',tracking=True)
    state=fields.Selection([('planned','À prévoir'),('ordered','Commandé'),('received','Réceptionné / à remettre'),('active','Remis / en vigueur'),('ended','Terminé / remplacé')],required=True,default='planned',tracking=True,string='Statut')
    renewal_months=fields.Selection([('1','Mensuel'),('12','Annuel')],string='Fréquence de renouvellement')
    auto_prepare_renewal=fields.Boolean('Préparer automatiquement un renouvellement en brouillon',groups='purchase.group_purchase_user')
    renewal_alerted_for=fields.Date('Alerte créée pour cette échéance',readonly=True,copy=False)
    renewal_responsible_id=fields.Many2one('res.users',string='Responsable renouvellement',default=lambda s:s.env.user)
    renewal_of_id=fields.Many2one('korv.mad.requirement',string='Renouvelle',copy=False,ondelete='restrict',check_company=True)
    renewal_order_id=fields.Many2one('purchase.order',string='Commande de renouvellement',copy=False,readonly=True,groups='purchase.group_purchase_user')
    handover_signature=fields.Binary('Signature de remise',attachment=True,copy=False)
    handover_date=fields.Date('Date de remise',copy=False)
    quantity=fields.Float('Quantité',default=1,required=True)
    reference=fields.Char('Police / certificat / bon de remise')
    received_by=fields.Char('Remis à / constaté par')
    proof=fields.Binary('Justificatif non médical',attachment=True,help='Bon de remise ou attestation administrative. Ne pas déposer de résultats médicaux.')
    proof_name=fields.Char('Nom du document')
    note=fields.Text('Observations administratives',help='Ne pas saisir de diagnostic ou résultat médical.')
    renewal_due=fields.Boolean('À renouveler dans 30 jours',compute='_compute_renewal',search='_search_renewal')

    _sql_constraints=[('one_purchase_line','unique(purchase_line_id)','Une fiche existe déjà pour cette ligne d’achat.'),('one_renewal','unique(renewal_of_id)','Un renouvellement existe déjà pour cette fiche.')]

    @api.depends('expiry_date','state')
    def _compute_renewal(self):
        from datetime import timedelta
        today=fields.Date.context_today(self)
        for r in self:r.renewal_due=bool(r.expiry_date and r.state in ('active','received') and r.expiry_date<=today+timedelta(days=30))
    @api.model
    def _search_renewal(self,operator,value):
        from datetime import timedelta
        domain=[('state','in',('active','received')),('expiry_date','!=',False),('expiry_date','<=',fields.Date.context_today(self)+timedelta(days=30))]
        if (operator=='=' and value) or (operator=='!=' and not value):return domain
        return ['!','&','&']+domain
    @api.constrains('start_date','expiry_date','quantity','assignment_id','purchase_line_id','state','handover_date','handover_signature','proof')
    def _check_requirement(self):
        for r in self:
            if r.quantity<=0 or (r.expiry_date and r.expiry_date<r.start_date):raise ValidationError(_('Quantité ou dates incohérentes.'))
            if r.state=='active' and r.category=='ppe' and (not r.handover_date or not (r.handover_signature or r.proof)):
                raise ValidationError(_('Date et signature ou justificatif de remise EPI requis.'))
            if r.handover_date and r.handover_date>fields.Date.context_today(r):raise ValidationError(_('Date de remise future interdite.'))
            line=r.sudo().purchase_line_id
            if line and (line.company_id!=r.company_id or line.korv_assignment_id!=r.assignment_id):raise ValidationError(_('La ligne d’achat doit être liée à cette affectation MAD.'))
            if line and r.state in ('received','active') and (line.state not in ('purchase','done') or float_compare(line.qty_received,line.product_qty,precision_rounding=line.product_uom.rounding)<0):
                raise ValidationError(_('Réception complète de la ligne fournisseur requise.'))

class Expense(models.Model):
    _inherit='hr.expense'
    korv_cost_center=fields.Selection([('sales','Commercial'),('admin','Administration'),('hr','RH'),('recruitment','Recrutement'),('it','IT'),('work','KORV Work'),('ops','Opérations'),('training','Formation')],string='Centre de coûts')
    korv_related_customer_id=fields.Many2one('res.partner',string='Client concerné (analyse)',check_company=True,domain="[('is_company','=',True)]",help='Information analytique ; ne déclenche pas une refacturation. Les avances MAD suivent leur propre circuit.')


class PurchaseOrder(models.Model):
    _inherit='purchase.order'

    def action_korv_sync_requirements(self):
        if not self.env.user.has_group('purchase.group_purchase_user'):
            raise AccessError(_('Profil achats requis.'))
        self.check_access_rights('read'); self.check_access_rule('read')
        self.order_line._korv_sync_requirements()
        return True

    def button_confirm(self):
        result=super().button_confirm()
        self.order_line._korv_sync_requirements()
        return result


class PurchaseLineReceipt(models.Model):
    _inherit='purchase.order.line'

    def _korv_sync_requirements(self):
        # Private, runs from the validated purchase/stock workflow. One record per line.
        for line in self.sudo().filtered(lambda l:l.korv_assignment_id and l.korv_mad_category and l.state in ('purchase','done')):
            line.flush_recordset()
            self.env.cr.execute('SELECT id FROM purchase_order_line WHERE id=%s FOR UPDATE',[line.id])
            line.invalidate_recordset()
            if line.company_id!=line.korv_assignment_id.company_id:
                raise ValidationError(_('Affectation et achat de sociétés différentes.'))
            req=self.env['korv.mad.requirement'].sudo().with_company(line.company_id)
            item=req.search([('purchase_line_id','=',line.id)],limit=1)
            received=float_compare(line.qty_received,line.product_qty,precision_rounding=line.product_uom.rounding)>=0 and line.product_qty>0
            if not item and received:
                item=req.create({'name':line.product_id.display_name,'company_id':line.company_id.id,
                    'assignment_id':line.korv_assignment_id.id,'category':line.korv_mad_category,
                    'supplier_id':line.order_id.partner_id.id,'purchase_line_id':line.id,
                    'quantity':line.product_qty,'start_date':line.korv_coverage_start or fields.Date.context_today(line),
                    'expiry_date':line.korv_coverage_expiry,'renewal_months':line.korv_renewal_months,
                    'renewal_responsible_id':line.order_id.user_id.id,'state':'received'})
            elif item and item.state in ('planned','ordered','received'):
                item.write({'state':'received' if received else 'ordered'})
            # Never mark the beneficiary as having received/signed merely because stock was received.

    def write(self,vals):
        result=super().write(vals)
        if {'qty_received','qty_received_manual'} & set(vals):self._korv_sync_requirements()
        return result


class Picking(models.Model):
    _inherit='stock.picking'

    def _action_done(self):
        result=super()._action_done()
        self.move_ids.purchase_line_id._korv_sync_requirements()
        return result


class RequirementActions(models.Model):
    _inherit='korv.mad.requirement'

    def action_mark_received(self):
        self.check_access_rights('write');self.check_access_rule('write')
        for r in self:
            if r.state not in ('planned','ordered') or not (r.reference or r.proof):
                raise UserError(_('Référence ou justificatif administratif de réception requis.'))
        self.write({'state':'received'})
        return True

    def write(self,vals):
        protected={'handover_signature','handover_date','received_by','proof','proof_name','quantity','purchase_line_id','assignment_id','category','company_id','start_date','expiry_date','reference'}
        if protected&set(vals) and any(r.state in ('active','ended') for r in self):
            raise UserError(_('Conservez la preuve et l’historique d’une fiche en vigueur. Créez un renouvellement ou une nouvelle fiche.'))
        if 'state' in vals and any(r.state in ('active','ended') and vals['state'] not in (r.state,'ended') for r in self):
            raise UserError(_('Une couverture en vigueur ou terminée ne peut pas être remise en brouillon.'))
        return super().write(vals)

    def action_print_handover(self):
        self.check_access_rights('read'); self.check_access_rule('read')
        if any(r.category!='ppe' or r.state not in ('received','active') for r in self):
            raise UserError(_('Le bon de remise EPI est disponible après réception.'))
        return self.env.ref('korv_business_v5.report_ppe_handover_action').report_action(self)

    def action_confirm_handover(self):
        self.check_access_rights('write'); self.check_access_rule('write')
        if any(r.state!='received' for r in self):raise UserError(_('Confirmez d’abord la réception.'))
        self.write({'state':'active'})
        return True

    def action_prepare_renewal(self):
        self.ensure_one();self.check_access_rights('read');self.check_access_rule('read')
        if not self.env.user.has_group('purchase.group_purchase_user'):
            raise AccessError(_('Profil achats requis.'))
        if not self.expiry_date or not self.renewal_months or not self.purchase_line_id or self.state!='active':
            raise UserError(_('Fiche en vigueur liée à un achat, échéance et fréquence requises.'))
        self.env.cr.execute('SELECT id FROM korv_mad_requirement WHERE id=%s FOR UPDATE',[self.id]);self.invalidate_recordset()
        if self.renewal_order_id:
            return {'type':'ir.actions.act_window','res_model':'purchase.order','res_id':self.renewal_order_id.id,'view_mode':'form'}
        start=self.expiry_date+relativedelta(days=1)
        line=self.purchase_line_id
        if line.currency_id!=self.company_id.currency_id:raise UserError(_('Renouvelez manuellement un achat en devise étrangère.'))
        wizard=self.env['korv.mad.collective.purchase'].create({'company_id':self.company_id.id,'partner_id':self.partner_id.id,
            'supplier_id':self.supplier_id.id or line.order_id.partner_id.id,'product_id':line.product_id.id,
            'category':self.category,'treatment':line.korv_cost_treatment,'all_active':False,
            'assignment_ids':[(6,0,self.assignment_id.ids)],'quantity':self.quantity,'unit_price':line.price_unit,
            'start_date':start,'expiry_date':start+relativedelta(months=int(self.renewal_months),days=-1),
            'renewal_months':self.renewal_months,'renewal_of_id':self.id,'auto_prepare_renewal':self.auto_prepare_renewal,'make_requirements':True})
        return {'type':'ir.actions.act_window','name':_('Renouvellement à contrôler'),'res_model':wizard._name,'res_id':wizard.id,'view_mode':'form','target':'new'}

    def action_prepare_renewals_batch(self):
        if not self or not self.env.user.has_group('purchase.group_purchase_user'):
            raise AccessError(_('Sélection et profil achats requis.'))
        self.check_access_rights('write');self.check_access_rule('write')
        self.flush_recordset()
        self.env.cr.execute('SELECT id FROM korv_mad_requirement WHERE id IN %s ORDER BY id FOR UPDATE',[tuple(self.ids)])
        self.invalidate_recordset()
        batches=defaultdict(lambda:self.env[self._name])
        for r in self:
            line=r.purchase_line_id
            if r.renewal_order_id:raise UserError(_('Un renouvellement existe déjà pour %s.',r.display_name))
            if r.state!='active' or not r.expiry_date or not r.renewal_months or not line or line.currency_id!=r.company_id.currency_id or not line.product_id.purchase_ok:
                raise UserError(_('Fiche en vigueur, achat, fréquence et échéance requis ; devise société uniquement.'))
            start=r.expiry_date+relativedelta(days=1)
            if r.assignment_id.state!='in_progress' or not r.assignment_id.active or r.assignment_id.date_start>start or (r.assignment_id.date_end and r.assignment_id.date_end<start):
                raise UserError(_('Affectation inactive à la date de renouvellement : %s.',r.display_name))
            if r.company_id not in self.env.companies:raise AccessError(_('Société non autorisée.'))
            batches[(r.company_id,r.partner_id,r.supplier_id or line.order_id.partner_id,start)] |= r
        orders=self.env['purchase.order']
        for (company,client,supplier,start),batch in batches.items():
            entries=[]
            for r in batch:
                old=r.purchase_line_id
                end=start+relativedelta(months=int(r.renewal_months),days=-1)
                entries.append((0,0,{'product_id':old.product_id.id,'name':old.product_id.display_name+' — '+r.employee_id.name,
                    'product_qty':r.quantity,'product_uom':old.product_uom.id,'price_unit':old.price_unit,'date_planned':fields.Datetime.to_datetime(start),
                    'korv_assignment_id':r.assignment_id.id,'korv_mad_category':r.category,'korv_cost_treatment':old.korv_cost_treatment,
                    'korv_coverage_start':start,'korv_coverage_expiry':end,'korv_renewal_months':r.renewal_months}))
            order=self.env['purchase.order'].with_company(company).create({'partner_id':supplier.id,'company_id':company.id,'currency_id':company.currency_id.id,'order_line':entries})
            if order.currency_id!=company.currency_id:raise UserError(_('Devise fournisseur différente de la devise société.'))
            # Link by explicit ordering of created lines (one line per previous coverage).
            for source,new_line in zip(batch,order.order_line.sorted('id')):
                self.with_company(company).create({'name':new_line.product_id.display_name,'company_id':company.id,'assignment_id':source.assignment_id.id,
                    'category':source.category,'supplier_id':supplier.id,'purchase_line_id':new_line.id,'start_date':start,'expiry_date':new_line.korv_coverage_expiry,
                    'quantity':source.quantity,'state':'planned','renewal_months':source.renewal_months,'renewal_of_id':source.id,
                    'renewal_responsible_id':source.renewal_responsible_id.id,'auto_prepare_renewal':source.auto_prepare_renewal})
                source.write({'renewal_order_id':order.id})
            orders |= order
        return {'type':'ir.actions.act_window','name':_('Renouvellements fournisseurs à contrôler'),'res_model':'purchase.order','view_mode':'tree,form','domain':[('id','in',orders.ids)]}

    @api.model
    def _cron_renewal_alerts(self):
        today=fields.Date.today()
        todo=self.env.ref('mail.mail_activity_data_todo')
        model_id=self.env['ir.model']._get_id(self._name)
        for r in self.sudo().search([('state','in',('active','received')),('expiry_date','!=',False),('expiry_date','<=',today+relativedelta(days=30)),('renewal_responsible_id','!=',False)]):
            user=r.renewal_responsible_id
            if not user.active or r.company_id not in user.company_ids:continue
            if not r.with_user(user).check_access_rights('read',raise_exception=False):continue
            try:r.with_user(user).with_context(allowed_company_ids=[r.company_id.id]).check_access_rule('read')
            except AccessError:continue
            summary='KORV — échéance %s'%r.expiry_date
            if r.renewal_alerted_for!=r.expiry_date and not self.env['mail.activity'].sudo().search_count([('res_model_id','=',model_id),('res_id','=',r.id),('summary','=',summary)]):
                r.activity_schedule(activity_type_id=todo.id,summary=summary,date_deadline=max(today,r.expiry_date),user_id=user.id)
                r.write({'renewal_alerted_for':r.expiry_date})
        # Optional automatic preparation, one native RFQ per eligible batch. Never confirms or pays.
        groups=defaultdict(lambda:self.env[self._name])
        for r in self.sudo().search([('state','=','active'),('auto_prepare_renewal','=',True),('renewal_order_id','=',False),('renewal_months','!=',False),('expiry_date','!=',False),('expiry_date','<=',today+relativedelta(days=30)),('renewal_responsible_id','!=',False)]):
            u=r.renewal_responsible_id
            if u.active and r.company_id in u.company_ids and u.has_group('purchase.group_purchase_user'):
                groups[(u,r.company_id)] |= r
        for (u,c),batch in groups.items():
            try:
                with self.env.cr.savepoint():batch.with_user(u).with_context(allowed_company_ids=[c.id]).with_company(c).action_prepare_renewals_batch()
            except (UserError,ValidationError,AccessError) as exc:
                _logger.warning('Renouvellement MAD automatique à contrôler (société %s) : %s',c.id,exc)


class AssignmentHistory(models.Model):
    _inherit='korv.assignment'

    def action_korv_purchase_history(self):
        self.ensure_one();self.check_access_rights('read');self.check_access_rule('read')
        if not self.env.user.has_group('purchase.group_purchase_user'):raise AccessError(_('Profil achats requis.'))
        action=self.env['ir.actions.act_window']._for_xml_id('korv_business_v5.action_mad_purchase_lines')
        action.update(name=_('Historique achats du MAD'),domain=[('korv_assignment_id.employee_id','=',self.employee_id.id),('company_id','=',self.company_id.id)])
        return action


class PurchaseFromCustomer(models.Model):
    _inherit='res.partner'
    def action_korv_collective_purchase(self):
        self.ensure_one();self.check_access_rights('read');self.check_access_rule('read')
        if not self.env.user.has_group('purchase.group_purchase_user'):raise AccessError(_('Profil achats requis.'))
        action=self.env['ir.actions.act_window']._for_xml_id('korv_business_v5.action_collective_purchase')
        action['context']={'default_partner_id':self.commercial_partner_id.id,'default_company_id':self.env.company.id}
        return action


class PurchaseFromAssignment(models.Model):
    _inherit='korv.assignment'
    def action_korv_new_purchase(self):
        self.ensure_one();self.check_access_rights('read');self.check_access_rule('read')
        if not self.env.user.has_group('purchase.group_purchase_user'):raise AccessError(_('Profil achats requis.'))
        action=self.env['ir.actions.act_window']._for_xml_id('korv_business_v5.action_collective_purchase')
        action['context']={'default_partner_id':self.partner_id.id,'default_company_id':self.company_id.id,'default_all_active':False,'default_assignment_ids':[(6,0,self.ids)]}
        return action


class EmployeePurchaseHistory(models.Model):
    _inherit='hr.employee'
    def action_korv_employee_purchase_history(self):
        self.ensure_one();self.check_access_rights('read');self.check_access_rule('read')
        if not self.env.user.has_group('purchase.group_purchase_user'):raise AccessError(_('Profil achats requis.'))
        action=self.env['ir.actions.act_window']._for_xml_id('korv_business_v5.action_mad_purchase_lines')
        action.update(name=_('Historique achats du MAD'),domain=[('korv_assignment_id.employee_id','=',self.id),('company_id','=',self.company_id.id)])
        return action
