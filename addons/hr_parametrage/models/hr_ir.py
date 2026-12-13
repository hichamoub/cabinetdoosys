from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HrIr(models.Model):
    _name = "hr.ir"
    _description = "Barème IR mensuel"
    _order = "debut_tranche asc"

    debut_tranche = fields.Float(string="Début de tranche", required=True, digits=(16, 2))
    fin_tranche = fields.Float(string="Fin de tranche", required=True, digits=(16, 2))
    taux = fields.Float(string="Taux (%)", required=True, digits=(16, 2))
    somme_a_deduire = fields.Float(string="Somme à déduire", required=True, digits=(16, 2))

    @api.constrains("debut_tranche", "fin_tranche")
    def _check_tranches(self):
        for rec in self:
            if rec.fin_tranche <= rec.debut_tranche:
                raise ValidationError(self.env._("La fin de tranche doit être supérieure au début."))

    @api.model
    def get_ir(self, sni_mensuel):
        """IR mensuel brut (avant déductions pour charges de famille), positif.

        Règle salariale : ``payslip.env['hr.ir'].get_ir(categories.SNI)``.
        """
        if sni_mensuel <= 0:
            return 0.0
        bareme = self.search(
            [("debut_tranche", "<=", sni_mensuel), ("fin_tranche", ">=", sni_mensuel)], limit=1
        )
        if not bareme:
            bareme = self.search([], order="debut_tranche desc", limit=1)
            if not bareme:
                return 0.0
        ir = (sni_mensuel * (bareme.taux / 100.0)) - bareme.somme_a_deduire
        return max(ir, 0.0)
