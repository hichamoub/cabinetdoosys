from odoo import fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    cabinet_piece_ids = fields.One2many('cabinet.piece', 'move_id', string="Pièces cabinet")
    cabinet_piece_count = fields.Integer(compute='_compute_cabinet_piece_count')

    def _compute_cabinet_piece_count(self):
        for move in self:
            move.cabinet_piece_count = len(move.cabinet_piece_ids)

    def action_view_cabinet_pieces(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'cabinet.piece', 'name': "Pièces", 'views': [(False, 'list'), (False, 'form')],
                'domain': [('move_id', '=', self.id)]}
