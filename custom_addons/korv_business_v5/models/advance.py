from odoo import api, fields, models, _, Command
from odoo.exceptions import AccessError, UserError, ValidationError
from odoo.tools.float_utils import float_compare

REQUEST_GROUP='korv_business_v5.group_treasury_request'
APPROVE_GROUP='korv_business_v5.group_treasury_approve'
FINANCE_GROUP='korv_business_v5.group_treasury_finance'

def require(env, group):
    if not env.user.has_group(group):
        raise AccessError(_('Profil financier KORV requis pour cette opération.'))

class Company(models.Model):
    _inherit='res.company'
    korv_advance_approval_mode=fields.Selection([('strict','Standard : 3 personnes'),('simple','Simplifié : approbateur et caissier cumulables')], default='strict', required=True, string='Circuit de décaissement', groups='base.group_system')
    korv_advance_simple_limit=fields.Monetary('Plafond du circuit simplifié (0 = sans plafond)',currency_field='currency_id',default=0,groups='base.group_system')
    korv_advance_notify_approver_id=fields.Many2one('res.users',string='Approbateur destinataire des demandes',groups='base.group_system')
    korv_advance_notify_cashier_id=fields.Many2one('res.users',string='Caissier destinataire des approbations',groups='base.group_system')
    korv_advance_account_id=fields.Many2one('account.account', string='Compte transitoire avances MAD', groups=FINANCE_GROUP)
    korv_settlement_journal_id=fields.Many2one('account.journal', string='Journal de justification des avances', groups=FINANCE_GROUP)
    korv_rebill_product_id=fields.Many2one('product.product', string='Article de refacturation des frais', groups=FINANCE_GROUP)
    korv_default_cash_journal_id=fields.Many2one('account.journal', string='Caisse de mission par défaut', groups=FINANCE_GROUP)

class MissionAdvance(models.Model):
    _name='korv.mission.advance'
    _description='Avance de frais de mission'
    _inherit=['mail.thread','mail.activity.mixin']
    _order='request_date desc,id desc'
    _check_company_auto=True

    name=fields.Char('Référence',required=True,readonly=True,default='Nouveau',copy=False,index=True)
    company_id=fields.Many2one('res.company',required=True,default=lambda s:s.env.company,index=True,string='Société')
    currency_id=fields.Many2one(related='company_id.currency_id',store=True)
    assignment_id=fields.Many2one('korv.assignment',required=True,check_company=True,ondelete='restrict',string='Mission / affectation',index=True)
    employee_id=fields.Many2one(related='assignment_id.employee_id',store=True,string='Bénéficiaire')
    partner_id=fields.Many2one(related='assignment_id.partner_id',store=True,string='Client',index=True)
    sale_order_id=fields.Many2one(related='assignment_id.sale_order_id',store=True,string='Contrat')
    requester_id=fields.Many2one('res.users',string='Demandeur',required=True,default=lambda s:s.env.user,readonly=True,copy=False)
    request_date=fields.Date('Date de demande',required=True,default=fields.Date.context_today)
    due_date=fields.Date('Justification attendue le',required=True)
    purpose=fields.Text('Objet et destination',required=True)
    amount=fields.Monetary('Montant demandé / approuvé',required=True,tracking=True)
    payment_method=fields.Selection([('cash','Espèces'),('mobile','Mobile Money'),('bank','Virement'),('cheque','Chèque')],required=True,default='cash',string='Mode de remise')
    state=fields.Selection([('draft','Brouillon'),('submitted','Soumise'),('approved','Approuvée'),('paid','Décaissée'),('closed','Justifiée / clôturée'),('cancel','Annulée')],default='draft',required=True,tracking=True,copy=False,index=True,string='État')
    approver_id=fields.Many2one('res.users',readonly=True,copy=False,string='Approbateur')
    approved_at=fields.Datetime(readonly=True,copy=False,string='Approbation')
    journal_id=fields.Many2one('account.journal',string='Caisse / banque',check_company=True,domain="[('type','in',('cash','bank'))]",copy=False,groups=FINANCE_GROUP)
    advance_account_id=fields.Many2one('account.account',readonly=True,copy=False,check_company=True,string='Compte transitoire utilisé',groups=FINANCE_GROUP)
    disbursement_move_id=fields.Many2one('account.move',readonly=True,copy=False,ondelete='restrict',check_company=True,string='Écriture de décaissement',groups=FINANCE_GROUP)
    disbursement_date=fields.Date('Date effective de remise (comptabilisée)',readonly=True,copy=False)
    proposed_disbursement_date=fields.Date('Date effective à confirmer',copy=False,groups=FINANCE_GROUP)
    delayed_entry_reason=fields.Char('Motif de saisie différée',copy=False,groups=FINANCE_GROUP)
    disbursement_recorded_at=fields.Datetime('Décaissement enregistré le',readonly=True,copy=False)
    disbursement_policy=fields.Selection([('strict','Standard'),('simple','Simplifié')],string='Circuit utilisé',readonly=True,copy=False)
    paid_by=fields.Many2one('res.users',readonly=True,copy=False,string='Caissier')
    payment_reference=fields.Char('Référence de transfert / reçu',copy=False)
    receipt_signature=fields.Binary('Signature manuscrite capturée',attachment=True,copy=False)
    receipt_file=fields.Binary('Reçu signé / preuve de remise',attachment=True,copy=False)
    receipt_filename=fields.Char('Nom du justificatif')
    acknowledged_at=fields.Datetime('Réception constatée le',readonly=True,copy=False)
    acknowledged_by=fields.Many2one('res.users',string='Réception enregistrée par',readonly=True,copy=False)
    operation_ids=fields.One2many('korv.advance.operation','advance_id',string='Justifications et restitutions',copy=False)
    disbursed=fields.Monetary('Décaissé',compute='_compute_amounts')
    justified=fields.Monetary('Justifié',compute='_compute_amounts')
    returned=fields.Monetary('Restitué',compute='_compute_amounts')
    open_amount=fields.Monetary('À justifier',compute='_compute_amounts')
    to_rebill=fields.Monetary('Coût à refacturer',compute='_compute_amounts')
    billed_cost=fields.Monetary('Coût lié à facture',compute='_compute_amounts')
    unsettled_cost=fields.Monetary('Coût facturé non soldé (estim.)',compute='_compute_amounts')
    exposure=fields.Monetary('Préfinancement non récupéré (estim.)',compute='_compute_amounts')
    overdue=fields.Boolean('Justification en retard',compute='_compute_amounts')

    @api.depends('amount','state','due_date','operation_ids.state','operation_ids.kind','operation_ids.amount',
                 'operation_ids.refacturable','operation_ids.invoice_line_id.move_id.state',
                 'operation_ids.invoice_line_id.move_id.amount_residual','operation_ids.invoice_line_id.move_id.amount_total')
    def _compute_amounts(self):
        today=fields.Date.context_today(self)
        for r in self:
            r.disbursed=r.amount if r.state in ('paid','closed') else 0
            ops=r.operation_ids.sudo().filtered(lambda l:l.state=='posted')
            r.justified=sum(ops.filtered(lambda l:l.kind=='expense').mapped('amount'))
            r.returned=sum(ops.filtered(lambda l:l.kind=='return').mapped('amount'))
            r.open_amount=max(0,r.disbursed-r.justified-r.returned)
            eligible=ops.filtered(lambda l:l.kind=='expense' and l.refacturable)
            billed=eligible.filtered(lambda l:l.invoice_line_id and l.invoice_line_id.move_id.state!='cancel')
            r.billed_cost=sum(billed.mapped('amount'))
            r.to_rebill=sum((eligible-billed).mapped('amount'))
            # Un coût est « soldé comptablement », non forcément encaissé en banque.
            # Allocation proportionnelle à la facture, TTC ; avoirs et écarts restent à contrôler.
            r.unsettled_cost=sum(l._unsettled_cost() for l in billed)
            r.exposure=r.open_amount+r.to_rebill+r.unsettled_cost
            r.overdue=bool(r.open_amount and r.due_date and r.due_date<today)

    @api.constrains('amount','request_date','due_date','assignment_id','company_id')
    def _check_request(self):
        for r in self:
            if r.amount<=0 or r.due_date<r.request_date:
                raise ValidationError(_('Montant positif et échéance cohérente requis.'))
            if r.assignment_id.company_id!=r.company_id:
                raise ValidationError(_('La mission doit appartenir à la société.'))

    @api.model_create_multi
    def create(self,vals_list):
        require(self.env,REQUEST_GROUP)
        forbidden={'approver_id','approved_at','advance_account_id','disbursement_move_id','disbursement_date','disbursement_recorded_at','disbursement_policy','paid_by','acknowledged_at','acknowledged_by','receipt_signature','receipt_file','operation_ids','proposed_disbursement_date','delayed_entry_reason'}
        for v in vals_list:
            for k in ('proposed_disbursement_date','delayed_entry_reason'):
                if k in v and not v[k]: v.pop(k)
            if forbidden.intersection(v) or v.get('state','draft')!='draft' or (v.get('requester_id') and v['requester_id']!=self.env.uid):
                raise AccessError(_('Créez une demande en brouillon à votre nom.'))
            v.update(name=self.env['ir.sequence'].next_by_code('korv.mission.advance') or '/',state='draft',requester_id=self.env.uid)
        return super().create(vals_list)

    def _lock(self):
        self.check_access_rights('write'); self.check_access_rule('write')
        self.flush_recordset()
        if self.ids:
            self.env.cr.execute('SELECT id FROM korv_mission_advance WHERE id IN %s ORDER BY id FOR UPDATE',[tuple(self.ids)])
            self.invalidate_recordset()
            self.mapped('operation_ids').invalidate_recordset()

    def write(self,vals):
        self._lock()
        immutable={'name','state','requester_id','approver_id','approved_at','advance_account_id','disbursement_move_id','disbursement_date','disbursement_recorded_at','disbursement_policy','paid_by','acknowledged_at','acknowledged_by','operation_ids'}
        if immutable.intersection(vals): raise AccessError(_('Utilisez les actions du circuit d’avance.'))
        for r in self:
            if r.state!='draft':
                allowed = ({'journal_id','payment_reference','proposed_disbursement_date','delayed_entry_reason'} if r.state=='approved' else {'receipt_signature','receipt_file','receipt_filename','payment_reference'} if r.state=='paid' and not r.acknowledged_at else set())
                if set(vals)-allowed: raise UserError(_('Demande verrouillée ; utilisez les actions du circuit.'))
                if allowed: require(self.env,FINANCE_GROUP)
            elif {'proposed_disbursement_date','delayed_entry_reason'} & set(vals):
                raise UserError(_('Renseignez la date effective après approbation.'))
            elif 'company_id' in vals and vals['company_id']!=r.company_id.id:
                raise UserError(_('La société ne peut pas être changée.'))
        if {'receipt_signature','receipt_file','receipt_filename'}&set(vals) and any(r.state!='paid' for r in self):
            raise UserError(_('Une preuve de réception n’est saisie qu’après décaissement.'))
        return super().write(vals)

    def _notify_advance_role(self,role,summary):
        for r in self:
            c=r.company_id.sudo()
            u=c.korv_advance_notify_approver_id if role=='approve' else c.korv_advance_notify_cashier_id
            group=APPROVE_GROUP if role=='approve' else FINANCE_GROUP
            if not u or not u.active or u==r.requester_id or c not in u.company_ids or not u.has_group(group):continue
            if not self.env['mail.activity'].sudo().search_count([('res_model','=',self._name),('res_id','=',r.id),('summary','=',summary),('user_id','=',u.id)]):
                r.sudo().activity_schedule('mail.mail_activity_data_todo',summary=summary,user_id=u.id,date_deadline=fields.Date.context_today(r))

    def action_submit(self):
        self._lock(); require(self.env,REQUEST_GROUP)
        for r in self:
            if r.state!='draft' or r.requester_id!=self.env.user: raise UserError(_('Seul le demandeur soumet son brouillon.'))
        result=super().write({'state':'submitted'})
        self._notify_advance_role('approve','KORV — Avance à approuver')
        return result
    def action_approve(self):
        self._lock(); require(self.env,APPROVE_GROUP)
        for r in self:
            if r.state!='submitted' or r.requester_id==self.env.user: raise UserError(_('Approbation par une autre personne, après soumission.'))
        result=super().write({'state':'approved','approver_id':self.env.uid,'approved_at':fields.Datetime.now()})
        self._notify_advance_role('cash','KORV — Avance à décaisser')
        return result
    def action_cancel(self):
        self._lock()
        for r in self:
            if r.state not in ('draft','submitted','approved'): raise UserError(_('Une avance décaissée ne peut pas être annulée.'))
            if r.state!='draft' or r.requester_id!=self.env.user: require(self.env,APPROVE_GROUP)
        return super().write({'state':'cancel'})

    def _validate_account(self, account, types):
        self.ensure_one()
        if not account or account.company_id!=self.company_id or account.deprecated or account.account_type not in types:
            raise UserError(_('Vérifiez le compte comptable de la société et son type.'))

    def _validate_journal(self,journal,types):
        self.ensure_one()
        if not journal or not journal.active or journal.company_id!=self.company_id or journal.type not in types or (journal.currency_id and journal.currency_id!=self.currency_id):
            raise UserError(_('Journal actif, de la société et dans sa devise requis.'))

    def _cash_balance(self,journal,as_of=None):
        self.ensure_one()
        self._validate_journal(journal,('cash','bank'))
        self._validate_account(journal.default_account_id,('asset_cash',))
        domain=[('company_id','=',self.company_id.id),('parent_state','=','posted'),('account_id','=',journal.default_account_id.id)]
        if as_of: domain.append(('date','<=',as_of))
        vals=self.env['account.move.line'].read_group(domain,['balance:sum'],[])
        return vals[0]['balance'] if vals else 0

    def _post_entry(self,journal,debit,credit,amount,day,label):
        self.ensure_one(); require(self.env,FINANCE_GROUP)
        if debit==credit or amount<=0: raise UserError(_('Écriture d’avance incohérente.'))
        # Écriture native, en devise société uniquement. Pas de compte codé en dur.
        Move=self.env['account.move'].with_company(self.company_id)
        move=Move.create({'move_type':'entry','journal_id':journal.id,'company_id':self.company_id.id,'date':day,
            'ref':'%s - %s'%(self.name,label),'line_ids':[
                Command.create({'name':label,'account_id':debit.id,'debit':amount,'credit':0}),
                Command.create({'name':label,'account_id':credit.id,'debit':0,'credit':amount})]})
        move.action_post()
        if move.date!=day:
            raise UserError(_('La comptabilité a modifié la date demandée. Vérifiez les dates de verrouillage avant de continuer.'))
        return move

    def action_disburse(self):
        self._lock(); require(self.env,FINANCE_GROUP)
        for r in self:
            if r.state!='approved':raise UserError(_('Approbation préalable obligatoire.'))
            policy=r.company_id.sudo().korv_advance_approval_mode or 'strict'
            limit=r.company_id.sudo().korv_advance_simple_limit
            if policy=='simple' and limit>0 and r.amount>limit:policy='strict'
            if r.requester_id==self.env.user or (policy=='strict' and r.approver_id==self.env.user):
                raise UserError(_('Le caissier doit être distinct du demandeur ; en mode standard il doit aussi être distinct de l’approbateur.'))
            c=r.company_id; journal=r.journal_id or c.korv_default_cash_journal_id; account=c.korv_advance_account_id
            r._validate_journal(journal,('cash','bank')); r._validate_account(account,('asset_current',))
            r._validate_account(journal.default_account_id,('asset_cash',))
            if r.payment_method!='cash' and not r.payment_reference: raise UserError(_('Référence de transfert obligatoire.'))
            # Sérialise les décaissements KORV de ce compte ; les mouvements comptables externes restent à rapprocher.
            self.env.cr.execute('SELECT id FROM account_account WHERE id=%s FOR UPDATE',[journal.default_account_id.id])
            today=fields.Date.context_today(r)
            day=r.proposed_disbursement_date
            if not day or day>today or day<r.request_date:
                raise UserError(_('Renseignez une date de remise comprise entre la demande et aujourd’hui.'))
            if r.approved_at and day<fields.Datetime.context_timestamp(r,r.approved_at).date():
                raise UserError(_('La remise ne peut pas précéder la date d’approbation. Utilisez une régularisation contrôlée pour les anciens décaissements.'))
            if day!=today and not (r.delayed_entry_reason or '').strip():
                raise UserError(_('Indiquez le motif de la saisie différée.'))
            if journal.type=='cash' and float_compare(min(r._cash_balance(journal,day),r._cash_balance(journal,today)),r.amount,precision_rounding=r.currency_id.rounding)<0:
                raise UserError(_('Solde comptable de caisse insuffisant.'))
            move=r._post_entry(journal,account,journal.default_account_id,r.amount,day,_('Remise de fonds'))
            super(MissionAdvance,r).write({'state':'paid','journal_id':journal.id,'advance_account_id':account.id,'disbursement_move_id':move.id,'disbursement_date':day,'disbursement_recorded_at':fields.Datetime.now(),'disbursement_policy':policy,'paid_by':self.env.uid})
        return True
    def action_acknowledge(self):
        self._lock(); require(self.env,FINANCE_GROUP)
        if any(r.state!='paid' or r.acknowledged_at or not (r.receipt_signature or r.receipt_file or r.payment_reference) for r in self):
            raise UserError(_('Avance décaissée, preuve de remise et absence de réception précédente requises.'))
        return super().write({'acknowledged_at':fields.Datetime.now(),'acknowledged_by':self.env.uid})
    def action_close(self):
        self._lock(); require(self.env,FINANCE_GROUP)
        if any(r.state!='paid' or not r.acknowledged_at or not r.currency_id.is_zero(r.open_amount) or any(l.state=='draft' for l in r.operation_ids) for r in self):
            raise UserError(_('Clôture : réception constatée, solde à justifier nul, aucun mouvement en brouillon.'))
        return super().write({'state':'closed'})
    def action_print_authorisation(self):
        self.check_access_rights('read');self.check_access_rule('read')
        if any(r.state!='approved' for r in self):raise UserError(_('Autorisation disponible après approbation et avant décaissement.'))
        return self.env.ref('korv_business_v5.report_authorisation_action').report_action(self)
    def action_print_disbursement(self):
        self.check_access_rights('read');self.check_access_rule('read')
        if any(r.state not in ('paid','closed') for r in self):raise UserError(_('Le bon de décaissement atteste uniquement les fonds remis.'))
        return self.env.ref('korv_business_v5.report_disbursement_action').report_action(self)
    def action_operations(self):
        self.ensure_one();self.check_access_rights('read');self.check_access_rule('read')
        return {'type':'ir.actions.act_window','name':_('Justifications et restitutions'),'res_model':'korv.advance.operation','view_mode':'tree,form','views':[(False,'tree'),(False,'form')],
                'domain':[('advance_id','=',self.id)],'context':{'default_advance_id':self.id,'default_company_id':self.company_id.id}}
    def unlink(self):
        self._lock()
        if any(r.state not in ('draft','cancel') for r in self):raise UserError(_('Conservez l’historique des avances.'))
        return super().unlink()

class AdvanceOperation(models.Model):
    _name='korv.advance.operation'
    _description='Justification ou restitution d’une avance'
    _order='date desc,id desc'
    _check_company_auto=True
    advance_id=fields.Many2one('korv.mission.advance',required=True,ondelete='restrict',check_company=True,string='Avance',index=True)
    company_id=fields.Many2one(related='advance_id.company_id',store=True,index=True)
    currency_id=fields.Many2one(related='advance_id.currency_id',store=True)
    partner_id=fields.Many2one(related='advance_id.partner_id',store=True,string='Client')
    employee_id=fields.Many2one(related='advance_id.employee_id',store=True,string='MAD')
    name=fields.Char('Libellé',required=True)
    date=fields.Date('Date de l’opération',required=True,default=fields.Date.context_today)
    kind=fields.Selection([('expense','Dépense justifiée'),('return','Restitution')],required=True,default='expense',string='Nature')
    category=fields.Selection([('transport','Transport'),('hotel','Hébergement'),('food','Restauration'),('perdiem','Indemnité'),('other','Autres')],default='other',required=True,string='Catégorie')
    amount=fields.Monetary('Montant',required=True)
    refacturable=fields.Boolean('À refacturer au client',default=True)
    proof=fields.Binary('Justificatif',attachment=True)
    proof_name=fields.Char('Nom du justificatif')
    evidence_note=fields.Char('Référence / motif de justification')
    expense_account_id=fields.Many2one('account.account',string='Compte de charge',check_company=True,groups=FINANCE_GROUP)
    return_journal_id=fields.Many2one('account.journal',string='Caisse de restitution',check_company=True,domain="[('type','in',('cash','bank'))]",groups=FINANCE_GROUP)
    state=fields.Selection([('draft','À contrôler'),('posted','Comptabilisé')],required=True,default='draft',readonly=True,copy=False,string='Statut')
    move_id=fields.Many2one('account.move',readonly=True,copy=False,ondelete='restrict',check_company=True,string='Écriture',groups=FINANCE_GROUP)
    invoice_line_id=fields.Many2one('account.move.line',readonly=True,copy=False,ondelete='restrict',check_company=True,string='Ligne facturée',groups=FINANCE_GROUP)
    invoice_id=fields.Many2one(related='invoice_line_id.move_id',string='Facture',groups=FINANCE_GROUP)
    invoice_state=fields.Selection(related='invoice_line_id.move_id.state',string='Statut facture')
    payment_state=fields.Selection(related='invoice_line_id.move_id.payment_state',string='Paiement')
    _sql_constraints=[('one_invoice_line','unique(invoice_line_id)','Ligne de facture déjà rattachée à un frais.')]

    def _unsettled_cost(self):
        self.ensure_one()
        # Finance sees actual invoice. Other roles see no payment estimate; fields restricted in views/model below.
        line=self.sudo().invoice_line_id
        inv=line.move_id
        if not inv or inv.state!='posted' or not inv.amount_total: return self.amount
        return self.amount*min(1,max(0,abs(inv.amount_residual)/abs(inv.amount_total)))

    @api.constrains('amount','date','advance_id','kind','refacturable')
    def _check_amount(self):
        for r in self:
            if r.amount<=0 or not r.advance_id.disbursement_date or r.date<r.advance_id.disbursement_date or r.date>fields.Date.context_today(r):
                raise ValidationError(_('Montant positif et date comprise entre la remise et aujourd’hui.'))
            if r.kind=='return' and r.refacturable:raise ValidationError(_('Une restitution n’est pas refacturable.'))

    @api.onchange('kind')
    def _onchange_kind(self):
        if self.kind=='return':self.refacturable=False

    @api.model_create_multi
    def create(self,vals_list):
        require(self.env,REQUEST_GROUP)
        parents=self.env['korv.mission.advance'].browse([v.get('advance_id') or self.env.context.get('default_advance_id') for v in vals_list if v.get('advance_id') or self.env.context.get('default_advance_id')])
        parents._lock()
        if any(a.state!='paid' for a in parents):raise UserError(_('Avance décaissée requise.'))
        for v in vals_list:
            if v.get('state','draft')!='draft' or {'move_id','invoice_line_id'}&v.keys():raise AccessError(_('Créez une justification en brouillon.'))
            if v.get('kind')=='return':v['refacturable']=False
        return super().create(vals_list)
    def write(self,vals):
        self.mapped('advance_id')._lock()
        if any(r.state!='draft' or r.advance_id.state!='paid' for r in self) or {'advance_id','state','move_id','invoice_line_id'}&vals.keys():raise AccessError(_('Opération verrouillée.'))
        return super().write(vals)
    def unlink(self):
        self.mapped('advance_id')._lock()
        if any(r.state!='draft' or r.advance_id.state!='paid' for r in self):raise UserError(_('Conservez les mouvements comptabilisés.'))
        return super().unlink()
    def action_post(self):
        require(self.env,FINANCE_GROUP)
        self.mapped('advance_id')._lock()
        for r in self:
            a=r.advance_id;c=a.company_id
            if r.state!='draft' or a.state!='paid' or not (r.proof or r.evidence_note):raise UserError(_('Justificatif et avance ouverte requis.'))
            if float_compare(r.amount,a.open_amount,precision_rounding=a.currency_id.rounding)>0:
                raise UserError(_('Montant supérieur au solde à justifier. Demandez une avance complémentaire séparée.'))
            if r.kind=='return':
                j=r.return_journal_id or a.journal_id;a._validate_journal(j,('cash','bank'));a._validate_account(j.default_account_id,('asset_cash',)); debit=j.default_account_id
            else:
                j=c.korv_settlement_journal_id;a._validate_journal(j,('general',));debit=r.expense_account_id
                a._validate_account(debit,('expense','expense_direct_cost','expense_depreciation'))
            a._validate_account(a.advance_account_id,('asset_current',))
            move=a._post_entry(j,debit,a.advance_account_id,r.amount,r.date,r.name)
            super(AdvanceOperation,r).write({'move_id':move.id,'state':'posted'})
            a.invalidate_recordset(['operation_ids','open_amount','justified','returned'])
        return True
    def action_bill(self):
        require(self.env,FINANCE_GROUP)
        self.mapped('advance_id')._lock()
        if not self:raise UserError(_('Sélectionnez des frais.'))
        first=self[0];company=first.company_id
        if any(r.state!='posted' or r.kind!='expense' or not r.refacturable or r.invoice_line_id or r.partner_id!=first.partner_id or r.company_id!=company for r in self):
            raise UserError(_('Sélectionnez des frais justifiés, refacturables, non liés à facture, d’un seul client et société.'))
        product=company.korv_rebill_product_id
        if not product or not product.sale_ok or (product.company_id and product.company_id!=company):raise UserError(_('Configurez l’article de refacturation.'))
        if not self.env['account.journal'].search_count([('company_id','=',company.id),('type','=','sale'),('active','=',True)]):raise UserError(_('Journal de ventes actif requis.'))
        vals=[Command.create({'product_id':product.id,'name':'%s — %s — %s'%(r.advance_id.name,r.employee_id.name,r.name),'quantity':1,'price_unit':r.amount,'sequence':10+i}) for i,r in enumerate(self)]
        inv=self.env['account.move'].with_company(company).create({'move_type':'out_invoice','company_id':company.id,'partner_id':first.partner_id.id,'currency_id':company.currency_id.id,'invoice_origin':', '.join(sorted(set(self.mapped('advance_id.name')))), 'invoice_line_ids':vals})
        lines=inv.invoice_line_ids.filtered(lambda l:l.display_type=='product').sorted('sequence')
        if len(lines)!=len(self):raise UserError(_('Vérifiez les lignes de refacturation.'))
        for r,line in zip(self,lines):
            if not company.currency_id.is_zero(line.price_subtotal-r.amount):raise UserError(_('Le montant HT diffère du coût à refacturer : vérifiez les taxes et prix.'))
            super(AdvanceOperation,r).write({'invoice_line_id':line.id})
        return {'type':'ir.actions.act_window','name':_('Refacturation — à contrôler'),'res_model':'account.move','res_id':inv.id,'view_mode':'form','views':[(False,'form')]}
    def action_release_cancelled_invoice(self):
        require(self.env,FINANCE_GROUP);self.mapped('advance_id')._lock()
        if any(not r.invoice_line_id or r.invoice_line_id.move_id.state!='cancel' for r in self):raise UserError(_('Seule une facture réellement annulée permet de libérer le frais.'))
        return super().write({'invoice_line_id':False})

class AccountMove(models.Model):
    _inherit='account.move'
    def _korv_check_advance_entry(self):
        if self.env['korv.mission.advance'].sudo().search_count([('disbursement_move_id','in',self.ids)]) or self.env['korv.advance.operation'].sudo().search_count([('move_id','in',self.ids)]):
            raise UserError(_('Écriture liée à une avance KORV : ne pas annuler ou réinitialiser sans procédure de régularisation contrôlée.'))
    def button_draft(self):
        self._korv_check_advance_entry();return super().button_draft()
    def button_cancel(self):
        self._korv_check_advance_entry();return super().button_cancel()
    def unlink(self):
        self._korv_check_advance_entry();return super().unlink()
    def _reverse_moves(self,default_values_list=None,cancel=False):
        self._korv_check_advance_entry();return super()._reverse_moves(default_values_list=default_values_list,cancel=cancel)
