from odoo import fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    cabinet_reviewed = fields.Boolean("Revue par le cabinet", copy=False, index=True)
    cabinet_reviewed_by_id = fields.Many2one('res.users', copy=False, readonly=True)
    cabinet_reviewed_on = fields.Datetime(copy=False, readonly=True)

    def action_cabinet_mark_reviewed(self):
        self.filtered(lambda m: m.state == 'posted').write({
            'cabinet_reviewed': True, 'cabinet_reviewed_by_id': self.env.user.id, 'cabinet_reviewed_on': fields.Datetime.now()})
        return True

    def action_cabinet_unmark_reviewed(self):
        self.write({'cabinet_reviewed': False, 'cabinet_reviewed_by_id': False, 'cabinet_reviewed_on': False})
        return True

    def button_draft(self):
        res = super().button_draft()
        self.filtered('cabinet_reviewed').action_cabinet_unmark_reviewed()
        return res
