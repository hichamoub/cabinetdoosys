from odoo import api, fields, models


class Rapport9421Config(models.Model):
    _name = "rapport.9421.config"
    _description = "Configuration de l'état 9421"
    _rec_name = "company_id"

    company_id = fields.Many2one("res.company", string="Société", required=True, default=lambda self: self.env.company)
    _company_uniq = models.Constraint("unique(company_id)", "Une seule configuration 9421 par société.")

    # Codes des rubriques salariales (défauts = structure « Paie Maroc » de hr_parametrage)
    code_salaire_brut = fields.Char(string="Code salaire brut", default="SBrut", required=True)
    code_transport = fields.Char(string="Code transport", default="TRANSPORT", required=True)
    code_sbi = fields.Char(string="Code SBI", default="SBI", required=True)
    code_cnss = fields.Char(string="Code CNSS", default="CNSS", required=True)
    code_amo = fields.Char(string="Code AMO", default="AMO", required=True)
    code_cimr = fields.Char(string="Code CIMR", default="CIMR", required=True)
    code_frais_pro = fields.Char(string="Code frais professionnels", default="FRAIS_PROF", required=True)
    code_sni = fields.Char(string="Code SNI", default="SNI", required=True)
    code_irs_net = fields.Char(string="Code IR net", default="IRS_NET", required=True)
    code_sn = fields.Char(string="Code salaire net", default="SN", required=True)
    code_exonere = fields.Char(string="Code éléments exonérés", default="EXONERE", required=True)
    code_avantage = fields.Char(string="Code avantages en nature", default="AVANTAGE", required=True)

    taux_frais_pro = fields.Float(
        string="Taux frais professionnels par défaut (%)", default=35.0, required=True,
        help="Affiché quand le taux ne peut pas être déduit des bulletins (SBI nul).",
    )
    jours_defaut = fields.Integer(string="Jours par défaut", default=26, required=True)
    code_structure = fields.Char(
        string="Code de la structure salariale", default="PAIE_MA", required=True,
        help="Seuls les bulletins de cette structure sont pris en compte.",
    )

    def get_codes(self):
        self.ensure_one()
        return {
            "SBRUT": self.code_salaire_brut,
            "TRANSPORT": self.code_transport,
            "SBI": self.code_sbi,
            "CNSS": self.code_cnss,
            "AMO": self.code_amo,
            "CIMR": self.code_cimr,
            "FRAIS_PRO": self.code_frais_pro,
            "SNI": self.code_sni,
            "IRS_NET": self.code_irs_net,
            "SN": self.code_sn,
            "EXONERE": self.code_exonere,
            "AVANTAGE": self.code_avantage,
        }

    @api.model
    def get_for_company(self, company_id):
        config = self.search([("company_id", "=", company_id)], limit=1)
        if not config:
            config = self.new({"company_id": company_id})
        return config
