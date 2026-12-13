from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # Les identifiants marocains (ma_ice, ma_if, ma_rc, ma_rc_city, ma_cnss, ma_tp) et la page
    # « Identifiants Maroc » viennent du module socle doosys_ma_identifiers.
    cabinet_dossier_ids = fields.One2many('cabinet.dossier', 'partner_id', string="Dossiers cabinet")
    cabinet_dossier_count = fields.Integer(compute='_compute_cabinet_dossier_count')

    @api.depends('cabinet_dossier_ids')
    def _compute_cabinet_dossier_count(self):
        for partner in self:
            partner.cabinet_dossier_count = len(partner.cabinet_dossier_ids)
