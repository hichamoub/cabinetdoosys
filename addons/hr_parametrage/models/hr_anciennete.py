from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HrAnciennete(models.Model):
    _name = "hr.anciennete"
    _description = "Barème ancienneté"
    _order = "debut_tranche asc"

    debut_tranche = fields.Float(
        string="Début tranche (années)", required=True, digits=(16, 2),
        help="Nombre d'années d'ancienneté (début de la tranche, inclus)",
    )
    fin_tranche = fields.Float(
        string="Fin tranche (années)", required=True, digits=(16, 2),
        help="Nombre d'années d'ancienneté (fin de la tranche, exclue)",
    )
    taux = fields.Float(
        string="Taux (%)", required=True, digits=(16, 2),
        help="Taux de la prime d'ancienneté en pourcentage (5 pour 5 %)",
    )

    @api.constrains("debut_tranche", "fin_tranche")
    def _check_tranches(self):
        for rec in self:
            if rec.fin_tranche <= rec.debut_tranche:
                raise ValidationError(self.env._("La fin de tranche doit être supérieure au début de tranche."))

    @api.constrains("taux")
    def _check_taux(self):
        for rec in self:
            if rec.taux < 0:
                raise ValidationError(self.env._("Le taux ne peut pas être négatif."))

    @api.model
    def get_taux_for_anciennete(self, anciennete_annees):
        """Taux (décimal, ex. 0.05) pour un nombre d'années d'ancienneté.

        Règle salariale : ``taux = payslip.env['hr.anciennete'].get_taux_for_anciennete(anc)``.
        """
        bareme = self.search(
            [("debut_tranche", "<=", anciennete_annees), ("fin_tranche", ">", anciennete_annees)], limit=1
        )
        if bareme:
            return bareme.taux / 100.0
        last = self.search([], order="debut_tranche desc", limit=1)
        if last and anciennete_annees >= last.debut_tranche:
            return last.taux / 100.0
        return 0.0

    @api.model
    def get_anciennete_annees(self, contract, date_ref):
        """Ancienneté en années du contrat (hr.version) à la date de référence."""
        debut = contract.employee_id.first_contract_date or contract.contract_date_start or contract.date_start
        if not debut or not date_ref or date_ref < debut:
            return 0.0
        return (date_ref - debut).days / 365.25
