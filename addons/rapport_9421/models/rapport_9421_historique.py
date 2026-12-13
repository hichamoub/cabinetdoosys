from odoo import api, fields, models


class Rapport9421Historique(models.Model):
    """Chaque génération de l'état 9421 est tracée (auteur, date, PDF produit)."""

    _name = "rapport.9421.historique"
    _description = "Historique des états 9421"
    _order = "date_generation desc"

    name = fields.Char(string="Référence", compute="_compute_name", store=True)
    annee = fields.Integer(string="Année", required=True)
    company_id = fields.Many2one("res.company", string="Société", required=True)
    date_generation = fields.Datetime(string="Date de génération", default=fields.Datetime.now, readonly=True)
    user_id = fields.Many2one("res.users", string="Généré par", default=lambda self: self.env.user, readonly=True)
    nb_employes = fields.Integer(string="Nombre d'employés", readonly=True)
    attachment_id = fields.Many2one("ir.attachment", string="Fichier PDF", readonly=True, ondelete="set null")
    state = fields.Selection([("ok", "Succès"), ("error", "Erreur")], string="Statut", default="ok", readonly=True)
    error_message = fields.Text(string="Message d'erreur", readonly=True)

    @api.depends("annee", "company_id")
    def _compute_name(self):
        for rec in self:
            rec.name = "État 9421 - %s - %s" % (rec.annee or "", rec.company_id.name or "")

    def action_telecharger(self):
        self.ensure_one()
        if not self.attachment_id:
            return False
        return {
            "type": "ir.actions.act_url",
            "url": "/web/content/%d?download=true" % self.attachment_id.id,
            "target": "new",
        }

    @api.model
    def enregistrer_generation(self, annee, company_id, nb_employes, attachment_id):
        return self.create(
            {"annee": annee, "company_id": company_id, "nb_employes": nb_employes, "attachment_id": attachment_id, "state": "ok"}
        )

    @api.model
    def enregistrer_erreur(self, annee, company_id, message):
        return self.create({"annee": annee, "company_id": company_id, "state": "error", "error_message": message})
