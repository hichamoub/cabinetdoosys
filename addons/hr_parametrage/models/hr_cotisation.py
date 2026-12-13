from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HrCotisation(models.Model):
    _name = "hr.cotisation"
    _description = "Cotisations sociales (part salariale)"
    _order = "code asc, company_id"

    code = fields.Char(required=True)
    designation = fields.Char(string="Désignation", required=True)
    taux_salarial = fields.Float(string="Taux salarial (%)", digits=(16, 2))
    cotisation_plafonnee = fields.Boolean(string="Base plafonnée")
    plafond = fields.Float(
        string="Plafond de la base", digits=(16, 2),
        help="La cotisation est calculée sur min(base, plafond) ; ex. CNSS : 6 000 MAD par mois.",
    )
    company_id = fields.Many2one(
        "res.company", string="Société",
        help="Vide : cotisation commune à toutes les sociétés. Renseignée : propre à la société "
        "(ex. CIMR, dont le taux varie d'un employeur à l'autre) et prioritaire sur la ligne commune.",
    )

    @api.constrains("cotisation_plafonnee", "plafond")
    def _check_plafond(self):
        for rec in self:
            if rec.cotisation_plafonnee and rec.plafond <= 0:
                raise ValidationError(self.env._("Le plafond doit être supérieur à 0 si la base est plafonnée."))

    @api.model
    def _find(self, code, company=None):
        company = company or self.env.company
        recs = self.search([("code", "=", code), ("company_id", "in", [company.id, False])])
        return recs.filtered(lambda r: r.company_id == company)[:1] or recs.filtered(lambda r: not r.company_id)[:1]

    @api.model
    def has_cotisation(self, code, company=None):
        return bool(self._find(code, company))

    @api.model
    def get_cotisation(self, code, base, company=None):
        """Montant (positif) de la cotisation salariale ``code`` sur ``base``.

        Règle salariale : ``result = -payslip.env['hr.cotisation'].get_cotisation('CNSS', categories.SBI, payslip.company_id)``.
        """
        cotisation = self._find(code, company)
        if not cotisation or base <= 0:
            return 0.0
        if cotisation.cotisation_plafonnee and cotisation.plafond > 0:
            base = min(base, cotisation.plafond)
        return base * (cotisation.taux_salarial / 100.0)
