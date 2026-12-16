from datetime import timedelta
from odoo import api, fields, models, _
from odoo.exceptions import UserError, ValidationError

STATUS = [('pending','À renseigner'),('present','Présent'),('absence','Absent'),('leave','Congé'),('rest','Repos'),('holiday','Férié'),('outside','Hors période travaillée'),('mixed','Partiel')]

class Timesheet(models.Model):
    _inherit = 'korv.timesheet'
    korv_day_ids = fields.One2many('korv.cra.day','cra_id',string='Pointages journaliers', copy=False)
    korv_day_count = fields.Integer('Jours saisis', compute='_compute_day_count')
    korv_hours_normal = fields.Float('Heures normales', compute='_compute_day_count')
    korv_hours_paid = fields.Float('HS retenues pour paie', compute='_compute_day_count')
    korv_hours_billed = fields.Float('HS retenues pour facturation', compute='_compute_day_count')

    @api.depends('korv_day_ids.status','korv_day_ids.normal_hours','korv_day_ids.hs_ids.paid_hours','korv_day_ids.hs_ids.billable_hours')
    def _compute_day_count(self):
        for r in self:
            r.korv_day_count = len(r.korv_day_ids.filtered(lambda l:l.status != 'pending'))
            r.korv_hours_normal = sum(r.korv_day_ids.mapped('normal_hours'))
            r.korv_hours_paid = sum(r.korv_day_ids.hs_ids.mapped('paid_hours'))
            r.korv_hours_billed = sum(r.korv_day_ids.hs_ids.mapped('billable_hours'))

    def _korv_lock_draft(self):
        self.check_access_rights('write'); self.check_access_rule('write')
        self._lock_records()
        if any(r.state != 'draft' for r in self):
            raise UserError(_('Le pointage journalier est modifiable uniquement en brouillon.'))

    def action_korv_generate_days(self):
        self._korv_lock_draft()
        for r in self:
            n = (r.period_end-r.period_start).days+1
            if n>366:
                raise UserError(_('Limitez un CRA à 366 jours.'))
            existing = set(r.korv_day_ids.mapped('day'))
            for i in range(n):
                day = r.period_start+timedelta(days=i)
                if day not in existing:
                    self.env['korv.cra.day'].create({'cra_id':r.id,'day':day})
        return True

    def _korv_check_daily(self):
        for r in self.filtered('korv_day_ids'):
            expected = (r.period_end-r.period_start).days+1
            if len(r.korv_day_ids)!=expected or any(l.status=='pending' for l in r.korv_day_ids):
                raise UserError(_('Renseignez chaque jour de la période, y compris les repos, avant soumission.'))
            if any(not l.approved for l in r.korv_day_ids.hs_ids):
                raise UserError(_('Toutes les lignes HS doivent être contrôlées avant soumission.'))

    def action_korv_sync_daily(self):
        self._korv_lock_draft(); self._korv_check_daily()
        for r in self.filtered('korv_day_ids'):
            vals = {'absence_days':sum(r.korv_day_ids.mapped('absence_days')),
                    'overtime_hours':sum(r.korv_day_ids.hs_ids.mapped('hours'))}
            # Le mensuel reste une quantité contractuelle ; pas de conversion jour/mois implicite.
            if r.billing_unit in ('day','hour'):
                vals['quantity'] = sum(r.korv_day_ids.mapped('billable_qty'))
            r.write(vals)
        return True

    def action_submit(self):
        detailed = self.filtered(lambda r:r.state=='draft' and r.korv_day_ids)
        if detailed:
            detailed.action_korv_sync_daily()
        return super().action_submit()

    def write(self, vals):
        if set(vals)&{'quantity','absence_days','overtime_hours'} and any(r.korv_day_ids and r.state != 'draft' for r in self):
            raise UserError(_('Réouvrez le CRA détaillé avant modification.'))
        if set(vals)&{'period_start','period_end','assignment_id'} and any(r.korv_day_ids for r in self):
            raise UserError(_('Supprimez les lignes journalières en brouillon avant de changer la période ou mission.'))
        # Contrôle aussi la transition RPC directe.
        if vals.get('state') in ('submitted','validated'):
            self._korv_check_daily()
            for r in self.filtered('korv_day_ids'):
                expected = sum(r.korv_day_ids.mapped('billable_qty'))
                if r.billing_unit in ('day','hour') and abs(r.quantity-expected)>0.00001:
                    raise UserError(_('Synchronisez les quantités journalières avant validation.'))
                if abs(r.overtime_hours-sum(r.korv_day_ids.hs_ids.mapped('hours')))>0.00001 or abs(r.absence_days-sum(r.korv_day_ids.mapped('absence_days')))>0.00001:
                    raise UserError(_('Synchronisez les absences et HS avant validation.'))
        return super().write(vals)

    def _korv_collective(self):
        self.check_access_rights('read'); self.check_access_rule('read')
        if not self:
            raise UserError(_('Sélectionnez les CRA à exporter.'))
        first = self[0]
        if any(r.company_id!=first.company_id or r.partner_id!=first.partner_id or r.period_start!=first.period_start or r.period_end!=first.period_end for r in self):
            raise UserError(_('Sélectionnez des CRA du même client, de la même société et de la même période.'))
        if any(r.state not in ('validated','invoiced') for r in self):
            raise UserError(_('Export client réservé aux CRA validés ou facturés.'))
        if any(not r.korv_day_ids for r in self):
            raise UserError(_('Les CRA historiques agrégés ne permettent pas de reconstituer des jours réels. Utilisez leur rapport historique.'))
        self._korv_check_daily()
        return first

    def action_korv_collective_pdf(self):
        self._korv_collective()
        return self.env.ref('korv_business_v5.report_cra_action').report_action(self)

    def action_korv_collective_xlsx(self):
        self._korv_collective()
        return self.env['korv.cra.export']._make_file(self)

    def _korv_export_days(self):
        first=self._korv_collective()
        return [first.period_start+timedelta(days=i) for i in range((first.period_end-first.period_start).days+1)]

    def _korv_grid(self, day):
        self.ensure_one()
        line=self.korv_day_ids.filtered(lambda l:l.day==day)[:1]
        if not line: return ''
        if line.status in ('present','mixed'):
            hours='%g'%line.normal_hours
            return hours+(' + %g HS'%line.overtime_hours if line.overtime_hours else '')
        label={'absence':'A','leave':'C','rest':'R','holiday':'F','outside':'H','pending':'?'}.get(line.status,'')
        return label+(' + %g HS'%line.overtime_hours if line.overtime_hours else '')

class CraDay(models.Model):
    _name='korv.cra.day'
    _description='Pointage journalier MAD / CRA'
    _order='day,employee_id'
    _check_company_auto=True
    cra_id=fields.Many2one('korv.timesheet',required=True,ondelete='cascade',string='CRA',check_company=True,index=True)
    company_id=fields.Many2one(related='cra_id.company_id',store=True,index=True)
    partner_id=fields.Many2one(related='cra_id.partner_id',store=True,string='Client')
    employee_id=fields.Many2one(related='cra_id.employee_id',store=True,string='MAD')
    cra_state=fields.Selection(related='cra_id.state')
    day=fields.Date('Date',required=True,index=True)
    status=fields.Selection(STATUS,string='Présence',required=True,default='pending')
    normal_hours=fields.Float('Heures normales')
    worked_days=fields.Float('Jours travaillés')
    absence_days=fields.Float('Jours absents')
    billable_qty=fields.Float('Quantité facturable (unité CRA)')
    hs_ids=fields.One2many('korv.cra.hs','day_id',string='Détail HS')
    overtime_hours=fields.Float('Total HS',compute='_compute_hs',store=True)
    note=fields.Char('Observation client')
    _sql_constraints=[('one_day','unique(cra_id,day)','Un seul pointage par CRA et date.')]

    @api.depends('hs_ids.hours')
    def _compute_hs(self):
        for r in self:r.overtime_hours=sum(r.hs_ids.mapped('hours'))

    @api.constrains('day','cra_id','normal_hours','worked_days','absence_days','billable_qty','status')
    def _check_values(self):
        for r in self:
            if not r.cra_id.period_start<=r.day<=r.cra_id.period_end:
                raise ValidationError(_('Date hors période du CRA.'))
            if min(r.normal_hours,r.worked_days,r.absence_days,r.billable_qty)<0 or r.worked_days+r.absence_days>1.00001 or r.normal_hours>24:
                raise ValidationError(_('Heures ou fractions de jour incohérentes.'))
            if r.status in ('absence','leave','rest','holiday','outside','pending') and (r.normal_hours or r.worked_days):
                raise ValidationError(_('Les heures normales et jours travaillés nécessitent un statut de présence ou partiel.'))
            if r.status=='outside' and (r.absence_days or r.billable_qty or r.hs_ids):
                raise ValidationError(_('Un jour hors période travaillée ne peut porter ni absence, ni quantité facturable, ni HS.'))
            if r.normal_hours+sum(r.hs_ids.mapped('hours'))>24.00001:
                raise ValidationError(_('Durée totale supérieure à 24 heures.'))

    @api.model_create_multi
    def create(self,vals_list):
        ids={v.get('cra_id') or self.env.context.get('default_cra_id') for v in vals_list}
        self.env['korv.timesheet'].browse([i for i in ids if i])._korv_lock_draft()
        return super().create(vals_list)
    def write(self,vals):
        if 'cra_id' in vals: raise UserError(_('Impossible de déplacer un pointage.'))
        self.mapped('cra_id')._korv_lock_draft()
        return super().write(vals)
    def unlink(self):
        self.mapped('cra_id')._korv_lock_draft()
        if any(self.hs_ids.mapped('approved')):raise UserError(_('Réouvrez les HS contrôlées avant suppression.'))
        return super().unlink()

class CraHS(models.Model):
    _name='korv.cra.hs'
    _description='Détail des heures supplémentaires'
    _order='date,start_hour,id'
    _check_company_auto=True
    day_id=fields.Many2one('korv.cra.day',required=True,ondelete='cascade',check_company=True,string='Pointage')
    company_id=fields.Many2one(related='day_id.company_id',store=True,index=True)
    partner_id=fields.Many2one(related='day_id.partner_id',store=True,string='Client')
    employee_id=fields.Many2one(related='day_id.employee_id',store=True,string='MAD')
    date=fields.Date(related='day_id.day',store=True)
    start_hour=fields.Float('Début',required=True)
    end_hour=fields.Float('Fin',required=True)
    hours=fields.Float('Quantité réelle',compute='_compute_hours',store=True)
    kind=fields.Selection([('ordinary','Ordinaire'),('night','Nuit'),('weekend','Repos / dimanche'),('holiday','Férié')],required=True,default='ordinary',string='Nature')
    rate_percent=fields.Float('Taux retenu (%)',help='Taux de rémunération total, ex. 120. Aucun barème légal imposé par ce module.')
    paid_hours=fields.Float('HS paie')
    billable_hours=fields.Float('HS facturables')
    reason=fields.Char('Motif',required=True)
    approved=fields.Boolean('Contrôlé')
    approved_by=fields.Many2one('res.users',string='Contrôlé par',readonly=True,copy=False)

    @api.depends('start_hour','end_hour')
    def _compute_hours(self):
        for r in self:r.hours=r.end_hour-r.start_hour
    @api.constrains('start_hour','end_hour','paid_hours','billable_hours','rate_percent','day_id','approved')
    def _check_hs(self):
        for r in self:
            if not 0<=r.start_hour<r.end_hour<=24 or min(r.paid_hours,r.billable_hours,r.rate_percent)<0:
                raise ValidationError(_('Tranche HS invalide. Scindez une tranche traversant minuit.'))
            if max(r.paid_hours,r.billable_hours)>r.hours+0.00001:
                raise ValidationError(_('Heures payées ou facturées supérieures aux heures réelles.'))
            if r.approved and (r.rate_percent<=0 or not r.approved_by):
                raise ValidationError(_('Renseignez le taux et le responsable du contrôle.'))
            if self.search_count([('id','!=',r.id),('day_id','=',r.day_id.id),('start_hour','<',r.end_hour),('end_hour','>',r.start_hour)]):
                raise ValidationError(_('Tranches HS qui se chevauchent.'))
            r.day_id._check_values()
    @api.model_create_multi
    def create(self,vals_list):
        ids={v.get('day_id') or self.env.context.get('default_day_id') for v in vals_list}
        self.env['korv.cra.day'].browse([i for i in ids if i]).mapped('cra_id')._korv_lock_draft()
        for v in vals_list:
            if v.get('approved') or v.get('approved_by'):
                raise UserError(_('Utilisez le bouton Contrôler après saisie.'))
        return super().create(vals_list)
    def write(self,vals):
        self.mapped('day_id.cra_id')._korv_lock_draft()
        if set(vals)&{'day_id','approved','approved_by'}:raise UserError(_('Utilisez le circuit de contrôle.'))
        if any(r.approved for r in self):raise UserError(_('Réouvrez le contrôle avant modification.'))
        return super().write(vals)
    def action_approve(self):
        self.mapped('day_id.cra_id')._korv_lock_draft()
        if not self.env.user.has_group('korv_base.group_korv_manager'):raise UserError(_('Responsable opérations requis.'))
        return super().write({'approved':True,'approved_by':self.env.uid})
    def action_reopen(self):
        self.mapped('day_id.cra_id')._korv_lock_draft()
        if not self.env.user.has_group('korv_base.group_korv_manager'):raise UserError(_('Responsable opérations requis.'))
        return super().write({'approved':False,'approved_by':False})
    def unlink(self):
        self.mapped('day_id.cra_id')._korv_lock_draft()
        if any(r.approved for r in self):raise UserError(_('Réouvrez le contrôle avant suppression.'))
        return super().unlink()
