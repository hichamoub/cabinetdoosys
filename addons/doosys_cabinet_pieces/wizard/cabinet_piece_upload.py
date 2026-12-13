from odoo import fields, models


class CabinetPieceUpload(models.TransientModel):
    _name = 'cabinet.piece.upload'
    _description = "Déposer des pièces"

    dossier_id = fields.Many2one('cabinet.dossier', required=True, default=lambda self: self.env.context.get('default_dossier_id'))
    type_id = fields.Many2one('cabinet.piece.type')
    period_date = fields.Date("Période (mois)")
    source = fields.Selection([('manual', "Saisie cabinet"), ('scan', "Scan"), ('portal', "Portail client")], default='manual', required=True)
    attachment_ids = fields.Many2many('ir.attachment', string="Fichiers", required=True)

    def action_upload(self):
        Piece = self.env['cabinet.piece']
        pieces = Piece
        for att in self.attachment_ids:
            piece = Piece.create({'dossier_id': self.dossier_id.id, 'type_id': self.type_id.id, 'source': self.source,
                                  'period_date': self.period_date and self.period_date.replace(day=1)})
            piece._attach_file(bytes(att.raw), att.name)
            piece._after_receive()
            pieces |= piece
        self.attachment_ids.unlink()
        action = self.env['ir.actions.act_window']._for_xml_id('doosys_cabinet_pieces.action_cabinet_piece')
        action['domain'] = [('id', 'in', pieces.ids)]
        return action
