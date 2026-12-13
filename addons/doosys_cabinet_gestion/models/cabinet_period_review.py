import calendar
from datetime import date

from odoo import _, api, fields, models
from odoo.exceptions import UserError


class CabinetPeriodReview(models.Model):
    _name = 'cabinet.period.review'
    _description = "Revue et verrouillage d'une période"
    _inherit = ['mail.thread']
    _order = 'period_start desc, dossier_id'

    dossier_id = fields.Many2one('cabinet.dossier', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='dossier_id.company_id', store=True)
    cabinet_company_id = fields.Many2one(related='dossier_id.cabinet_company_id', store=True)
    period_start = fields.Date(required=True)
    period_end = fields.Date(compute='_compute_period_end', store=True)
    name = fields.Char(compute='_compute_name', store=True)
    state = fields.Selection([('open', "Ouverte"), ('reviewed', "Revue"), ('locked', "Verrouillée")], default='open', required=True, tracking=True)
    reviewed_by_id = fields.Many2one('res.users', readonly=True)
    reviewed_on = fields.Datetime(readonly=True)
    locked_by_id = fields.Many2one('res.users', readonly=True)
    locked_on = fields.Datetime(readonly=True)
    move_count = fields.Integer(compute='_compute_counts')
    draft_move_count = fields.Integer(compute='_compute_counts')
    unreviewed_move_count = fields.Integer(compute='_compute_counts')
    unreconciled_statement_count = fields.Integer(compute='_compute_counts')
    note = fields.Text()

    _period_uniq = models.Constraint('UNIQUE(dossier_id, period_start)', "Une seule revue par dossier et par période.")

    @api.depends('period_start')
    def _compute_period_end(self):
        for rec in self:
            d = rec.period_start
            rec.period_end = d.replace(day=calendar.monthrange(d.year, d.month)[1]) if d else False

    @api.depends('dossier_id.code', 'period_start')
    def _compute_name(self):
        for rec in self:
            rec.name = f"{rec.dossier_id.code} — {rec.period_start.strftime('%m/%Y')}" if rec.dossier_id and rec.period_start else _("Revue")

    def _moves(self, extra=None):
        self.ensure_one()
        if not self.company_id:
            return self.env['account.move']
        return self.env['account.move'].sudo().search([('company_id', '=', self.company_id.id), ('date', '>=', self.period_start),
                                                       ('date', '<=', self.period_end)] + (extra or []))

    def _compute_counts(self):
        for rec in self:
            moves = rec._moves()
            rec.move_count = len(moves)
            rec.draft_move_count = len(moves.filtered(lambda m: m.state == 'draft'))
            rec.unreviewed_move_count = len(moves.filtered(lambda m: m.state == 'posted' and not m.cabinet_reviewed))
            if rec.company_id:
                rec.unreconciled_statement_count = self.env['account.bank.statement.line'].sudo().search_count([
                    ('company_id', '=', rec.company_id.id), ('date', '>=', rec.period_start), ('date', '<=', rec.period_end), ('is_reconciled', '=', False)])
            else:
                rec.unreconciled_statement_count = 0

    # ------------------------------------------------------------------ actions
    def action_mark_reviewed(self):
        for rec in self:
            moves = rec._moves([('state', '=', 'posted'), ('cabinet_reviewed', '=', False)])
            moves.write({'cabinet_reviewed': True, 'cabinet_reviewed_by_id': self.env.user.id, 'cabinet_reviewed_on': fields.Datetime.now()})
            rec.write({'state': 'reviewed', 'reviewed_by_id': self.env.user.id, 'reviewed_on': fields.Datetime.now()})
            rec.message_post(body=_("%d écriture(s) marquée(s) revues.", len(moves)))
        return True

    def action_lock(self):
        """Verrouille la période côté client : dates de blocage ventes/achats/TVA posées à la fin du mois."""
        for rec in self:
            if not rec.company_id:
                raise UserError(_("Le dossier %s n'a pas de société Odoo : rien à verrouiller.", rec.dossier_id.name))
            if rec.draft_move_count:
                raise UserError(_("%d écriture(s) encore en brouillon sur la période : à comptabiliser ou supprimer avant verrouillage.", rec.draft_move_count))
            company = rec.company_id.sudo()
            vals = {}
            for field in ('sale_lock_date', 'purchase_lock_date', 'tax_lock_date'):
                current = company[field]
                if not current or current < rec.period_end:
                    vals[field] = rec.period_end
            if vals:
                company.write(vals)
            if rec.state == 'open':
                rec.action_mark_reviewed()
            rec.write({'state': 'locked', 'locked_by_id': self.env.user.id, 'locked_on': fields.Datetime.now()})
            rec.message_post(body=_("Période verrouillée : ventes, achats et TVA bloqués jusqu'au %s.", rec.period_end))
        return True

    def action_reopen(self):
        """Réouvre la période : recule les dates de blocage à la fin du mois précédent (si elles pointaient sur cette période)."""
        for rec in self:
            company = rec.company_id.sudo()
            previous_end = rec.period_start - fields.Date.to_date('0001-01-02').__class__.resolution if False else (rec.period_start.replace(day=1) - __import__('datetime').timedelta(days=1))
            vals = {f: previous_end for f in ('sale_lock_date', 'purchase_lock_date', 'tax_lock_date') if company[f] and company[f] >= rec.period_end}
            if vals:
                company.write(vals)
            rec.write({'state': 'open'})
        return True

    def action_view_moves(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'account.move', 'name': self.name, 'views': [(False, 'list'), (False, 'form')],
                'domain': [('id', 'in', self._moves().ids)], 'context': {'allowed_company_ids': self.company_id.ids}}

    @api.model
    def _cron_create_reviews(self):
        """Crée la revue du mois précédent pour chaque dossier en mode gestion ou dépôt avec société."""
        today = fields.Date.context_today(self)
        prev = (today.replace(day=1) - __import__('datetime').timedelta(days=1)).replace(day=1)
        for dossier in self.env['cabinet.dossier'].search([('company_id', '!=', False), ('active', '=', True)]):
            if not self.search_count([('dossier_id', '=', dossier.id), ('period_start', '=', prev)]):
                self.create({'dossier_id': dossier.id, 'period_start': prev})
        return True
