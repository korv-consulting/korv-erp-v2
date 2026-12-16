from collections import defaultdict
from datetime import datetime, time

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError, AccessError, ValidationError

MONTHS_FR = ['janvier', 'février', 'mars', 'avril', 'mai', 'juin', 'juillet',
             'août', 'septembre', 'octobre', 'novembre', 'décembre']


def month_label(date):
    return "%s %s" % (MONTHS_FR[date.month - 1], date.year) if date else ''


class KorvTimesheet(models.Model):
    """Relevé mensuel d'activité (CRA) : base de la facturation des missions."""
    _name = 'korv.timesheet'
    _description = "Relevé d'activité (CRA)"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'period_start desc, employee_id'

    name = fields.Char("Référence", compute='_compute_name', store=True)
    assignment_id = fields.Many2one('korv.assignment', "Mission", required=True, ondelete='restrict',
                                    index=True, tracking=True)
    company_id = fields.Many2one(related='assignment_id.company_id', store=True)
    currency_id = fields.Many2one(related='assignment_id.currency_id', store=True)
    employee_id = fields.Many2one(related='assignment_id.employee_id', store=True, string="Consultant")
    partner_id = fields.Many2one(related='assignment_id.partner_id', store=True, string="Client")
    user_id = fields.Many2one(related='assignment_id.user_id', store=True, string="Chargé d'affaires")
    billing_unit = fields.Selection(related='assignment_id.billing_unit')

    period_start = fields.Date("Début de période", required=True)
    period_end = fields.Date("Fin de période", required=True)
    period_label = fields.Char("Période", compute='_compute_name', store=True)

    expected_quantity = fields.Float("Prévu (calendrier)", readonly=True,
                                     help="Jours / heures ouvrés de la période selon le calendrier du consultant, congés déduits.")
    quantity = fields.Float("Quantité facturable", required=True, tracking=True)
    absence_days = fields.Float("Absences (jours)")
    overtime_hours = fields.Float("Heures supplémentaires")
    extra_amount = fields.Monetary("Frais / HS refacturables",
                                   help="Montant HT refacturé en plus (astreintes, déplacements, heures sup).")
    price_unit = fields.Monetary("Prix unitaire", required=True)
    cost_unit = fields.Monetary("Coût unitaire")
    amount_total = fields.Monetary("Montant HT", compute='_compute_amounts', store=True)
    cost_total = fields.Monetary("Coût", compute='_compute_amounts', store=True)
    margin = fields.Monetary("Marge", compute='_compute_amounts', store=True)

    state = fields.Selection([
        ('draft', 'Brouillon'),
        ('submitted', 'Soumis au client'),
        ('validated', 'Validé'),
        ('invoiced', 'Facturé'),
        ('cancel', 'Annulé'),
    ], string="Statut", default='draft', required=True, tracking=True, index=True)
    client_validator = fields.Char("Validé par (client)")
    validation_date = fields.Date("Date de validation")
    signed_file = fields.Binary("CRA signé", attachment=True)
    signed_filename = fields.Char()
    invoice_id = fields.Many2one('account.move', "Facture", readonly=True, copy=False, ondelete='restrict')
    payment_state = fields.Selection(related='invoice_id.payment_state', string="Paiement")
    note = fields.Text("Commentaire")

    _sql_constraints = [
        ('unique_period', 'unique(assignment_id, period_start)', "Un relevé existe déjà pour cette mission et cette période."),
        ('period_check', 'CHECK (period_end >= period_start)', "Période incohérente."),
        ('quantity_positive', 'CHECK (quantity >= 0)', "La quantité doit être positive."),
    ]

    @api.depends('assignment_id.name', 'assignment_id.employee_id', 'period_start', 'period_end')
    def _compute_name(self):
        for rec in self:
            rec.period_label = month_label(rec.period_end or rec.period_start)
            rec.name = "CRA %s - %s" % (rec.assignment_id.employee_id.name or '', rec.period_label)

    @api.depends('quantity', 'price_unit', 'cost_unit', 'extra_amount')
    def _compute_amounts(self):
        for rec in self:
            rec.amount_total = rec.quantity * rec.price_unit + rec.extra_amount
            rec.cost_total = rec.quantity * rec.cost_unit
            rec.margin = rec.amount_total - rec.cost_total

    @api.onchange('assignment_id')
    def _onchange_assignment_id(self):
        if self.assignment_id:
            self.price_unit = self.assignment_id.sale_rate
            self.cost_unit = self.assignment_id.cost_rate

    @api.onchange('period_start')
    def _onchange_period_start(self):
        if self.period_start and not self.period_end:
            self.period_end = self.period_start + relativedelta(months=1, days=-1)

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if vals.get('state','draft') != 'draft' or vals.get('invoice_id'):
                raise UserError(_('Créez le CRA en brouillon.'))
            vals['state'] = 'draft'
            vals['invoice_id'] = False
            mission = self.env['korv.assignment'].browse(vals.get('assignment_id') or self.env.context.get('default_assignment_id'))
            if mission and 'price_unit' not in vals:
                vals['price_unit'] = mission.sale_rate
            if mission and 'cost_unit' not in vals:
                vals['cost_unit'] = mission.cost_rate
        return super().create(vals_list)

    def _lock_records(self):
        self.flush_recordset()
        if self.ids:
            self.env.cr.execute('SELECT id FROM korv_timesheet WHERE id IN %s ORDER BY id FOR UPDATE', [tuple(self.ids)])
            self.invalidate_recordset()

    @api.constrains('assignment_id','period_start','period_end','quantity','price_unit','cost_unit','extra_amount','absence_days','overtime_hours')
    def _check_period_and_values(self):
        # Serialise by mission: check all records, including records hidden by a rule.
        for mission in self.mapped('assignment_id').sorted('id'):
            self.env.cr.execute('SELECT id FROM korv_assignment WHERE id=%s FOR UPDATE',[mission.id])
        for rec in self:
            if not rec.period_start or not rec.period_end or rec.period_end < rec.period_start:
                raise ValidationError(_('Période incorrecte.'))
            if min(rec.quantity, rec.price_unit, rec.cost_unit, rec.extra_amount, rec.absence_days, rec.overtime_hours) < 0:
                raise ValidationError(_('Les quantités et montants doivent être positifs.'))
            if self.sudo().search_count([('id','!=',rec.id),('assignment_id','=',rec.assignment_id.id),('state','!=','cancel'),('period_start','<=',rec.period_end),('period_end','>=',rec.period_start)]) and rec.state != 'cancel':
                raise ValidationError(_('Un CRA existe déjà sur une période qui se chevauche.'))

    def write(self, vals):
        self.check_access_rights('write'); self.check_access_rule('write')
        self._lock_records()
        protected = {'quantity','price_unit','cost_unit','extra_amount','assignment_id','period_start','period_end','absence_days','overtime_hours','signed_file','client_validator','validation_date'}
        if protected.intersection(vals) and any(r.state in ('validated','invoiced') for r in self):
            raise UserError(_('Remettez le CRA en brouillon avant toute correction.'))
        if 'invoice_id' in vals or vals.get('state') == 'invoiced':
            raise AccessError(_('La facturation doit passer par l’action dédiée.'))
        if 'state' in vals:
            transitions={'draft':{'submitted','cancel'},'submitted':{'draft','cancel','validated'},'validated':{'draft','cancel'},'cancel':{'draft'},'invoiced':set()}
            if any(vals['state'] != r.state and vals['state'] not in transitions[r.state] for r in self):
                raise UserError(_('Transition de CRA non autorisée.'))
            if any(r.state=='validated' or vals['state']=='validated' for r in self):
                if not self.env.user.has_group('korv_base.group_korv_manager'):
                    raise AccessError(_('Validation ou réouverture réservée au responsable opérations.'))
                if vals['state']=='validated' and any(r.quantity<=0 and r.extra_amount<=0 for r in self):
                    raise UserError(_('Le CRA est vide.'))
        result=super().write(vals)
        if 'state' in vals and vals['state'] != 'cancel': self._check_period_and_values()
        return result

    def _link_invoice(self, invoice):
        # Private method, inaccessible par RPC. Called only after locking and native invoice creation.
        return super(KorvTimesheet,self).write({'invoice_id':invoice.id,'state':'invoiced'})

    def _release_invoice(self):
        if any(r.invoice_id.state != 'cancel' for r in self):
            raise UserError(_('La facture doit être annulée ou en brouillon avant libération.'))
        return super(KorvTimesheet,self).write({'invoice_id':False,'state':'validated'})

    def unlink(self):
        self.check_access_rights('unlink'); self.check_access_rule('unlink'); self._lock_records()
        if any(r.state in ('validated','invoiced') for r in self):
            raise UserError(_('Impossible de supprimer un CRA validé ou facturé.'))
        return super().unlink()

    # ------------------------------------------------------------------
    # Calcul du prévu
    # ------------------------------------------------------------------
    def _compute_expected_quantity(self):
        for rec in self:
            mission = rec.assignment_id
            if not rec.period_start or not rec.period_end or not mission.date_start:
                rec.expected_quantity = 0
                continue
            start = max(rec.period_start, mission.date_start)
            end = min(rec.period_end, mission.date_end) if mission.date_end else rec.period_end
            if end < start:
                rec.expected_quantity = 0.0
                continue
            if mission.billing_unit == 'month':
                rec.expected_quantity = 1.0
                continue
            data = mission.employee_id._get_work_days_data_batch(
                datetime.combine(start, time.min), datetime.combine(end, time.max))
            figures = data.get(mission.employee_id.id, {'days': 0.0, 'hours': 0.0})
            rec.expected_quantity = figures['hours'] if mission.billing_unit == 'hour' else figures['days']

    @api.model
    def _generate_for_period(self, period_start, assignments=None):
        """Crée (si absents) les relevés brouillon de toutes les missions actives sur le mois."""
        period_start = period_start.replace(day=1)
        period_end = period_start + relativedelta(months=1, days=-1)
        if assignments is None:
            assignments = self.env['korv.assignment'].search([
                ('state', 'in', ('confirmed', 'in_progress', 'done')),
                ('date_start', '<=', period_end),
                '|', ('date_end', '=', False), ('date_end', '>=', period_start),
            ])
        assignments = assignments.filtered(lambda m: m.state in ('confirmed','in_progress','done') and m.date_start <= period_end and (not m.date_end or m.date_end >= period_start))
        for mission in assignments.sorted('id'):
            self.env.cr.execute('SELECT id FROM korv_assignment WHERE id=%s FOR UPDATE',[mission.id])
        existing = self.search([('assignment_id', 'in', assignments.ids), ('period_start', '<=', period_end), ('period_end','>=',period_start)])
        todo = assignments - existing.mapped('assignment_id')
        new = self.create([{
            'assignment_id': mission.id,
            'period_start': period_start,
            'period_end': period_end,
            'quantity': 0.0,
        } for mission in todo])
        new._compute_expected_quantity()
        return new

    # ------------------------------------------------------------------
    # Workflow
    # ------------------------------------------------------------------
    def action_submit(self):
        self.filtered(lambda r: r.state == 'draft').write({'state': 'submitted'})

    def action_validate(self):
        for rec in self:
            if rec.state != 'submitted':
                raise UserError(_('Soumettez d’abord le CRA pour validation.'))
            if rec.quantity <= 0 and rec.extra_amount <= 0:
                raise UserError(_("Le relevé %s est vide.", rec.name))
            rec.write({'state': 'validated', 'validation_date': rec.validation_date or fields.Date.context_today(self)})

    def action_reset_draft(self):
        self.filtered(lambda r: r.state in ('submitted', 'validated', 'cancel')).write({'state': 'draft'})

    def action_cancel(self):
        if self.filtered(lambda r: r.state == 'invoiced'):
            raise UserError(_("Annulez d'abord la facture liée."))
        self.write({'state': 'cancel'})

    def action_recompute_expected(self):
        if any(r.state!='draft' for r in self):
            raise UserError(_('Le prévu ne se recalcule qu’en brouillon.'))
        self._compute_expected_quantity()

    def _prepare_invoice_lines(self):
        self.ensure_one()
        mission = self.assignment_id
        unit_label = dict(mission._fields['billing_unit'].selection).get(mission.billing_unit, '')
        lines = [(0, 0, {
            'product_id': mission.product_id.id,
            'product_uom_id': mission.product_id.uom_id.id,
            'name': _("%(job)s - %(emp)s\nPériode : %(period)s - %(qty)s %(unit)s(s)\nMission %(ref)s%(po)s",
                      job=mission.job_title or mission.product_id.name, emp=mission.employee_id.name,
                      period=self.period_label, qty=self.quantity, unit=unit_label.lower(),
                      ref=mission.name, po=(_(" - BC %s", mission.client_po_ref) if mission.client_po_ref else '')),
            'quantity': self.quantity,
            'price_unit': self.price_unit,
        })]
        if self.extra_amount:
            lines.append((0, 0, {
                'product_id': mission.product_id.id,
                'name': _("Frais / heures supplémentaires refacturés - %s - %s", mission.employee_id.name, self.period_label),
                'quantity': 1.0,
                'price_unit': self.extra_amount,
            }))
        return lines

    def action_create_invoices(self):
        """Une facture brouillon par commande et période, sans double facturation du CRA."""
        if not self.env.user.has_group('account.group_account_invoice'):
            raise AccessError(_('Facturation réservée au service finance.'))
        self.check_access_rights('read'); self.check_access_rule('read')
        orders = self.mapped('assignment_id.sale_order_id')
        orders.check_access_rights('read'); orders.check_access_rule('read'); orders._korv_lock_billing()
        self._lock_records()
        sheets = self.filtered(lambda r: r.state == 'validated' and not r.invoice_id)
        if set(sheets.ids) != set(self.ids):
            raise UserError(_('La sélection contient des CRA non validés ou déjà facturés.'))
        for sheet in sheets:
            order = sheet.assignment_id.sale_order_id
            if not order or order.state != 'sale' or order.korv_billing_mode != 'cra' or order.invoice_ids:
                raise UserError(_('Associez une commande confirmée utilisant exclusivement le circuit CRA, sans facture standard.'))
            sheet.assignment_id.sudo()._check_billing_reference()
        if not sheets:
            raise UserError(_("Aucun relevé validé à facturer dans la sélection."))
        groups = defaultdict(lambda: self.env['korv.timesheet'])
        for sheet in sheets:
            key = (sheet.assignment_id.sale_order_id, sheet.period_start, sheet.period_end)
            groups[key] |= sheet
        invoices = self.env['account.move']
        for (order, period_start, period_end), batch in groups.items():
            partner, currency, company = order.partner_invoice_id, order.currency_id, order.company_id
            lines = []
            for sheet in batch.sorted(lambda s: (s.period_start, s.employee_id.id)):
                lines += sheet.sudo()._prepare_invoice_lines()
            periods = sorted(set(batch.mapped('period_label')))
            vals = {
                'move_type': 'out_invoice',
                'partner_id': partner.id,
                'currency_id': currency.id,
                'company_id': company.id,
                'invoice_origin': order.name,
                'invoice_payment_term_id': order.payment_term_id.id,
                'fiscal_position_id': order.fiscal_position_id.id,
                'korv_cra_order_id': order.id,
                'invoice_user_id': (batch[0].user_id or self.env.user).id,
                'ref': ', '.join(filter(None, set(batch.mapped('assignment_id.client_po_ref')))) or False,
                'invoice_line_ids': lines,
            }
            if 'invoice_subject' in self.env['account.move']._fields:
                vals['invoice_subject'] = _("Prestations de services - %s", ', '.join(periods))
            invoice = self.env['account.move'].with_company(company)._korv_create_cra_invoice(vals)
            batch.sudo()._link_invoice(invoice)
            invoice.message_post(body=_("Facture générée depuis les relevés : %s", ', '.join(batch.mapped('name'))))
            invoices |= invoice
        action = self.env['ir.actions.act_window']._for_xml_id('account.action_move_out_invoice_type')
        if len(invoices) == 1:
            action.update({'views': [(False, 'form')], 'res_id': invoices.id})
        else:
            action['domain'] = [('id', 'in', invoices.ids)]
        return action

    def action_print(self):
        return self.env.ref('korv_staffing.action_report_korv_timesheet').report_action(self)
