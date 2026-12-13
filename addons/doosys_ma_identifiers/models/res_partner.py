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

    @api.depends('additional_identifiers')
    def _compute_ma_ice(self):
        for partner in self:
            partner.ma_ice = partner._get_additional_identifier('MA_ICE') or False

    def _inverse_ma_ice(self):
        for partner in self:
            partner._set_additional_identifier('MA_ICE', partner.ma_ice or False)

    def _search_ma_ice(self, operator, value):
        # Odoo 20 réécrit '=' en 'in' (ensemble) et '!=' en 'not in' avant d'appeler la méthode de recherche.
        positive = ('=', 'in', 'like', 'ilike', '=like', '=ilike')
        negative = ('!=', 'not in', 'not like', 'not ilike')
        if operator not in positive + negative:
            raise NotImplementedError("Opérateur %r non géré pour la recherche sur l'ICE" % operator)
        self.flush_model()  # déclenche aussi l'inverse de ma_ice en attente
        values = [value] if isinstance(value, str) else [v for v in (value or ()) if v]
        if not values:
            # ('ma_ice', '=', False) → partenaires sans ICE ; ('ma_ice', '!=', False) → partenaires avec ICE
            self.env.cr.execute("SELECT id FROM res_partner WHERE COALESCE(additional_identifiers->>'MA_ICE', '') <> ''")
            ids = [r[0] for r in self.env.cr.fetchall()]
            return [('id', 'in' if operator in negative else 'not in', ids)]
        if operator in ('=', '!=', 'in', 'not in'):
            self.env.cr.execute("SELECT id FROM res_partner WHERE additional_identifiers->>'MA_ICE' = ANY(%s)", (list(map(str, values)),))
        else:
            self.env.cr.execute("SELECT id FROM res_partner WHERE additional_identifiers->>'MA_ICE' ILIKE %s", (f"%{values[0]}%",))
        ids = [r[0] for r in self.env.cr.fetchall()]
        return [('id', 'not in' if operator in negative else 'in', ids)]
