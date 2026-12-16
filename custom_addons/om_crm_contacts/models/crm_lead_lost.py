from odoo import fields, models


class CrmLeadLost(models.TransientModel):
    _inherit = 'crm.lead.lost'

    lost_reason_id = fields.Many2one('crm.lost.reason', string='Motif de perte', required=True)
    loss_date = fields.Date(string="Date de perte", default=fields.Date.context_today)
    winning_competitor = fields.Char(string="Concurrent gagnant")
    price_gap = fields.Float(string="Écart prix")
    lessons_learned = fields.Text(string="Leçons apprises")
    future_recontact_possible = fields.Boolean(string="Recontact futur possible")
    potential_recontact_date = fields.Date(string="Date de recontact potentiel")

    def action_lost_reason_apply(self):
        """Recopie les informations de perte sur les opportunités (auparavant perdues)."""
        self.ensure_one()
        self.lead_ids.write({
            'loss_date': self.loss_date,
            'winning_competitor': self.winning_competitor,
            'price_gap': self.price_gap,
            'lessons_learned': self.lessons_learned,
            'future_recontact_possible': self.future_recontact_possible,
            'potential_recontact_date': self.potential_recontact_date,
        })
        if self.future_recontact_possible and self.potential_recontact_date:
            for lead in self.lead_ids:
                lead.activity_schedule(
                    'mail.mail_activity_data_todo',
                    date_deadline=self.potential_recontact_date,
                    summary="Recontacter (opportunité perdue)",
                    user_id=(lead.user_id or self.env.user).id,
                )
        return super().action_lost_reason_apply()
