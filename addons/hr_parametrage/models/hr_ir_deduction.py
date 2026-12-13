from odoo import api, fields, models
from odoo.exceptions import ValidationError


class HrIrDeduction(models.Model):
    _name = "hr.ir.deduction"
    _description = "Paramètres IR : charges de famille et frais professionnels"

    deduction_epouse = fields.Float(string="Déduction conjoint (MAD/mois)", required=True, digits=(16, 2))
    deduction_enfant = fields.Float(string="Déduction par enfant (MAD/mois)", required=True, digits=(16, 2))
    plafond = fields.Float(string="Plafond des déductions (MAD/mois)", required=True, digits=(16, 2))
    max_enfants = fields.Integer(string="Nombre maximal d'enfants", default=6)
    taux_frais_pro = fields.Float(
        string="Frais professionnels : taux (%)", default=35.0, digits=(16, 2),
        help="Taux appliqué au salaire brut imposable (hors avantages en nature) jusqu'au seuil.",
    )
    taux_frais_pro_reduit = fields.Float(
        string="Frais professionnels : taux au-delà du seuil (%)", default=25.0, digits=(16, 2)
    )
    seuil_frais_pro = fields.Float(
        string="Frais professionnels : seuil mensuel (MAD)", default=6500.0, digits=(16, 2),
        help="78 000 MAD par an (LF 2023) soit 6 500 MAD par mois.",
    )
    plafond_frais_pro = fields.Float(
        string="Frais professionnels : plafond mensuel (MAD)", default=2916.67, digits=(16, 2),
        help="35 000 MAD par an soit 2 916,67 MAD par mois.",
    )

    @api.constrains("deduction_epouse", "deduction_enfant", "plafond", "taux_frais_pro", "plafond_frais_pro")
    def _check_valeurs(self):
        for rec in self:
            for f in ("deduction_epouse", "deduction_enfant", "plafond", "taux_frais_pro", "plafond_frais_pro"):
                if rec[f] < 0:
                    raise ValidationError(self.env._("La valeur « %s » ne peut pas être négative.", rec._fields[f].string))

    @api.model
    def _get(self):
        return self.search([], limit=1)

    @api.model
    def get_config(self):
        config = self._get()
        if config:
            return {
                "deduction_epouse": config.deduction_epouse,
                "deduction_enfant": config.deduction_enfant,
                "plafond": config.plafond,
            }
        return {"deduction_epouse": 0.0, "deduction_enfant": 0.0, "plafond": 0.0}

    @api.model
    def get_deduction_charges(self, employee):
        """Déduction mensuelle pour charges de famille (conjoint + enfants, plafonnée)."""
        config = self._get()
        if not config:
            return 0.0
        conjoint = 1 if employee.marital == "married" else 0
        enfants = min(employee.children or 0, config.max_enfants or 0)
        return min(conjoint * config.deduction_epouse + enfants * config.deduction_enfant, config.plafond)

    @api.model
    def get_frais_pro(self, sbi):
        """Frais professionnels mensuels (positifs) sur le salaire brut imposable ``sbi``."""
        config = self._get()
        if not config or sbi <= 0:
            return 0.0
        taux = config.taux_frais_pro if sbi <= config.seuil_frais_pro else config.taux_frais_pro_reduit
        return min(sbi * taux / 100.0, config.plafond_frais_pro)
