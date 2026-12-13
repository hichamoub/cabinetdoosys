from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = 'res.partner'

    # ICE : identifiant natif d'Odoo 20 (additional_identifiers['MA_ICE']), exposé comme champ pour les vues et les recherches.
    ma_ice = fields.Char("ICE", compute='_compute_ma_ice', inverse='_inverse_ma_ice', search='_search_ma_ice',
                         help="Identifiant Commun de l'Entreprise (15 chiffres). Stocké dans les identifiants additionnels d'Odoo.")
    ma_if = fields.Char("IF", help="Identifiant fiscal (DGI).")
    ma_rc = fields.Char("RC", help="Numéro au registre du commerce.")
    ma_rc_city = fields.Char("Tribunal du RC", help="Ville du tribunal de commerce d'immatriculation.")
    ma_cnss = fields.Char("CNSS", help="Numéro d'affiliation CNSS.")
    ma_tp = fields.Char("Taxe professionnelle", help="Numéro de taxe professionnelle (ex-patente).")
    cabinet_dossier_ids = fields.One2many('cabinet.dossier', 'partner_id', string="Dossiers cabinet")
    cabinet_dossier_count = fields.Integer(compute='_compute_cabinet_dossier_count')

    @api.depends('additional_identifiers')
    def _compute_ma_ice(self):
        for partner in self:
            partner.ma_ice = partner._get_additional_identifier('MA_ICE') or False

    def _inverse_ma_ice(self):
        for partner in self:
            partner._set_additional_identifier('MA_ICE', partner.ma_ice or False)

    def _search_ma_ice(self, operator, value):
        if not value or operator not in ('=', '!=', 'ilike', 'like', '=ilike', 'in'):
            return [('id', 'in', [])] if operator in ('=', 'ilike', 'like', '=ilike', 'in') else []
        values = [value] if isinstance(value, str) else [v for v in value if v]  # Odoo 20 réécrit '=' en 'in' avec un set
        self.flush_model()  # déclenche aussi l'inverse de ma_ice en attente
        if operator in ('=', '!=', 'in'):
            self.env.cr.execute("SELECT id FROM res_partner WHERE additional_identifiers->>'MA_ICE' = ANY(%s)", (list(map(str, values)),))
        else:
            self.env.cr.execute("SELECT id FROM res_partner WHERE additional_identifiers->>'MA_ICE' ILIKE %s", (f"%{values[0]}%",))
        ids = [r[0] for r in self.env.cr.fetchall()]
        return [('id', 'not in' if operator == '!=' else 'in', ids)]

    @api.depends('cabinet_dossier_ids')
    def _compute_cabinet_dossier_count(self):
        for partner in self:
            partner.cabinet_dossier_count = len(partner.cabinet_dossier_ids)
