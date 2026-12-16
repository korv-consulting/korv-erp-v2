from odoo import api, fields, models, _, Command
from odoo.exceptions import UserError, AccessError
from ..models.advance import FINANCE_GROUP, require

class TreasurySnapshot(models.TransientModel):
    _name='korv.treasury.snapshot'
    _description='Situation de trésorerie et avances'
    company_id=fields.Many2one('res.company',required=True,default=lambda s:s.env.company,string='Société')
    currency_id=fields.Many2one(related='company_id.currency_id')
    as_of=fields.Date('Situation au',required=True,default=fields.Date.context_today)
    cash_balance=fields.Monetary('Soldes comptables des comptes de liquidité',readonly=True)
    disbursed=fields.Monetary('Avances versées cumulées',readonly=True)
    justified=fields.Monetary('Dépenses justifiées cumulées',readonly=True)
    returned=fields.Monetary('Reliquats restitués cumulés',readonly=True)
    outstanding=fields.Monetary('Avances à justifier à la date',readonly=True)
    current_exposure=fields.Monetary('Préfinancement non soldé estimé (aujourd’hui)',readonly=True)
    current_to_rebill=fields.Monetary('Frais à refacturer (aujourd’hui)',readonly=True)
    current_unsettled=fields.Monetary('Coût facturé non soldé (aujourd’hui)',readonly=True)
    cash_line_ids=fields.One2many('korv.treasury.cash.line','wizard_id',readonly=True)
    client_line_ids=fields.One2many('korv.treasury.client.line','wizard_id',readonly=True)
    calculated_at=fields.Datetime('Calcul effectué le',readonly=True)

    def action_refresh(self):
        self.ensure_one();require(self.env,FINANCE_GROUP)
        if self.company_id not in self.env.companies or self.as_of>fields.Date.context_today(self):raise AccessError(_('Société autorisée et date non future requises.'))
        company=self.company_id
        journals=self.env['account.journal'].with_company(company).search([('company_id','=',company.id),('type','in',('cash','bank')),('default_account_id','!=',False)])
        ml=self.env['account.move.line'].with_company(company); cash=[]; seen=set()
        for journal in journals:
            acc=journal.default_account_id
            if acc.id in seen:continue
            seen.add(acc.id)
            if acc.account_type!='asset_cash':continue
            vals=ml.read_group([('company_id','=',company.id),('parent_state','=','posted'),('account_id','=',acc.id),('date','<=',self.as_of)],['balance:sum'],[])
            cash.append({'name':journal.name,'account_code':acc.code,'balance':vals[0]['balance'] if vals else 0})
        advances=self.env['korv.mission.advance'].with_company(company).search([('company_id','=',company.id),('state','in',('paid','closed'))])
        clients={}
        for a in advances:
            row=clients.setdefault(a.partner_id.id,{'partner_id':a.partner_id.id,'disbursed':0,'justified':0,'returned':0,'outstanding':0,'to_rebill':0,'unsettled':0,'exposure':0})
            if a.disbursement_date<=self.as_of:
                ops=a.operation_ids.filtered(lambda l:l.state=='posted' and l.date<=self.as_of)
                spent=sum(ops.filtered(lambda l:l.kind=='expense').mapped('amount'))
                returned=sum(ops.filtered(lambda l:l.kind=='return').mapped('amount'))
                row['disbursed']+=a.amount;row['justified']+=spent;row['returned']+=returned;row['outstanding']+=a.amount-spent-returned
            row['to_rebill']+=a.to_rebill;row['unsettled']+=a.unsettled_cost;row['exposure']+=a.exposure
        vals={'cash_balance':sum(c['balance'] for c in cash),'current_exposure':sum(c['exposure'] for c in clients.values()),
              'current_to_rebill':sum(c['to_rebill'] for c in clients.values()),'current_unsettled':sum(c['unsettled'] for c in clients.values()),'calculated_at':fields.Datetime.now(),
              'cash_line_ids':[Command.clear()]+[Command.create(x) for x in cash],
              'client_line_ids':[Command.clear()]+[Command.create(x) for x in clients.values()]}
        vals.update({key:sum(c[key] for c in clients.values()) for key in ('disbursed','justified','returned','outstanding')})
        self.write(vals)
        return {'type':'ir.actions.act_window','name':_('Trésorerie et avances'),'res_model':self._name,'res_id':self.id,'view_mode':'form','views':[(False,'form')],'target':'current'}

class CashLine(models.TransientModel):
    _name='korv.treasury.cash.line'
    _description='Solde de caisse ou banque (devise société)'
    wizard_id=fields.Many2one('korv.treasury.snapshot',required=True,ondelete='cascade')
    currency_id=fields.Many2one(related='wizard_id.currency_id')
    name=fields.Char('Journal')
    account_code=fields.Char('Compte')
    balance=fields.Monetary('Solde comptable')

class ClientLine(models.TransientModel):
    _name='korv.treasury.client.line'
    _description='Situation avances par client'
    wizard_id=fields.Many2one('korv.treasury.snapshot',required=True,ondelete='cascade')
    currency_id=fields.Many2one(related='wizard_id.currency_id')
    partner_id=fields.Many2one('res.partner',string='Client')
    disbursed=fields.Monetary('Versé à date')
    justified=fields.Monetary('Justifié à date')
    returned=fields.Monetary('Restitué à date')
    outstanding=fields.Monetary('À justifier à date')
    to_rebill=fields.Monetary('À refacturer (actuel)')
    unsettled=fields.Monetary('Facturé non soldé (actuel, estim.)')
    exposure=fields.Monetary('Exposition actuelle (estim.)')
