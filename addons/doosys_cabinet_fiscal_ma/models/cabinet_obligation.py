from odoo import api, fields, models
from odoo.tools.translate import _


class CabinetObligation(models.Model):
    _inherit = 'cabinet.obligation'

    tva_declaration_id = fields.Many2one('declaration.tva.edi', string="Déclaration TVA", readonly=True, copy=False)
    tva_declaration_count = fields.Integer(compute='_compute_declaration_counts')
    ras_declaration_ids = fields.Many2many('ras.declaration', 'cabinet_obligation_ras_declaration_rel', 'obligation_id',
                                           'declaration_id', string="Déclarations RAS", readonly=True, copy=False)
    ras_declaration_count = fields.Integer(compute='_compute_declaration_counts')
    is_history_id = fields.Many2one('declaration.is.history', string="Liasse IS", readonly=True, copy=False)
    is_history_count = fields.Integer(compute='_compute_declaration_counts')

    @api.depends('tva_declaration_id', 'ras_declaration_ids', 'is_history_id')
    def _compute_declaration_counts(self):
        for obl in self:
            obl.tva_declaration_count = 1 if obl.tva_declaration_id else 0
            obl.ras_declaration_count = len(obl.ras_declaration_ids)
            obl.is_history_count = 1 if obl.is_history_id else 0

    def _attach_declaration_file(self, filename, content, mimetype='application/octet-stream'):
        """Attache un fichier produit par un assistant à l'obligation (visible au portail) et la passe « En cours »."""
        self.ensure_one()
        attachment = self.env['ir.attachment'].sudo().create({
            'name': filename, 'raw': bytes(content), 'mimetype': mimetype,
            'res_model': self._name, 'res_id': self.id,
        })
        vals = {'attachment_ids': [(4, attachment.id)]}
        if self.state == 'todo':
            vals['state'] = 'in_progress'
        self.write(vals)
        self.message_post(body=_("Fichier de déclaration généré : %s", filename), attachment_ids=[attachment.id])
        return attachment

    def action_view_tva_declaration(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'res_model': 'declaration.tva.edi', 'res_id': self.tva_declaration_id.id,
            'views': [(False, 'form')], 'target': 'current', 'name': _("Déclaration TVA"),
        }

    def action_view_ras_declarations(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('ras_declaration.action_ras_declaration')
        action['domain'] = [('id', 'in', self.ras_declaration_ids.ids)]
        return action

    def action_view_is_history(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_window', 'res_model': 'declaration.is.history', 'res_id': self.is_history_id.id,
            'views': [(False, 'form')], 'target': 'current', 'name': _("Liasse IS"),
        }
