from odoo import _, api, fields, models


class CabinetDossier(models.Model):
    _name = 'cabinet.dossier'
    _inherit = ['cabinet.dossier', 'mail.alias.mixin.optional']

    piece_ids = fields.One2many('cabinet.piece', 'dossier_id', string="Pièces")
    piece_count = fields.Integer(compute='_compute_piece_counts')
    piece_to_validate_count = fields.Integer(compute='_compute_piece_counts')
    piece_missing_count = fields.Integer(compute='_compute_piece_missing_count', string="Pièces manquantes")

    def _compute_piece_counts(self):
        data = self.env['cabinet.piece']._read_group([('dossier_id', 'in', self.ids)], ['dossier_id', 'state'], ['__count'])
        totals, to_validate = {}, {}
        for dossier, state, count in data:
            totals[dossier.id] = totals.get(dossier.id, 0) + count
            if state in ('extracted', 'to_validate'):
                to_validate[dossier.id] = to_validate.get(dossier.id, 0) + count
        for dossier in self:
            dossier.piece_count = totals.get(dossier.id, 0)
            dossier.piece_to_validate_count = to_validate.get(dossier.id, 0)

    def _compute_piece_missing_count(self):
        missing = self.env['cabinet.piece']._missing_pieces(self)
        for dossier in self:
            dossier.piece_missing_count = len([m for m in missing if m['dossier'] == dossier])

    # alias mail : pieces-<code>@<domaine> → cabinet.piece du dossier
    def _alias_get_creation_values(self):
        values = super()._alias_get_creation_values()
        values['alias_model_id'] = self.env['ir.model']._get_id('cabinet.piece')
        if self.id:
            values['alias_defaults'] = {'dossier_id': self.id}
        return values

    @api.model_create_multi
    def create(self, vals_list):
        dossiers = super().create(vals_list)
        for dossier in dossiers.filtered(lambda d: not d.alias_name):
            dossier.alias_name = f"pieces-{dossier.code.lower()}"
        return dossiers

    def action_view_pieces(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('doosys_cabinet_pieces.action_cabinet_piece')
        action['domain'] = [('dossier_id', '=', self.id)]
        action['context'] = {'default_dossier_id': self.id, 'search_default_todo': 1}
        return action

    def action_missing_pieces(self):
        self.ensure_one()
        missing = self.env['cabinet.piece']._missing_pieces(self)
        if not missing:
            self.message_post(body=_("Aucune pièce manquante sur les 3 derniers mois."))
            return True
        lines = "".join(f"<li>{m['type'].name} — {m['month'].strftime('%m/%Y')}</li>" for m in missing)
        self.message_post(body=_("Pièces manquantes :") + f"<ul>{lines}</ul>")
        return True
