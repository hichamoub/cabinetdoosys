from odoo import fields, models


class Wizard9421(models.TransientModel):
    _name = "wizard.rapport.9421"
    _description = "Assistant de génération de l'état 9421"

    annee = fields.Integer(string="Année", required=True, default=lambda self: fields.Date.today().year - 1)
    company_id = fields.Many2one("res.company", string="Société", required=True, default=lambda self: self.env.company)

    def action_generer_rapport(self):
        self.ensure_one()
        # 1. Données métier (UserError si aucun bulletin)
        data = self.env["rapport.9421.service"].calculer_donnees_rapport(self.annee, self.company_id.id)
        # 2. Trace de la génération (document du rapport)
        historique = self.env["rapport.9421.historique"].enregistrer_generation(
            self.annee, self.company_id.id, len(data["employees"]), False
        )
        # 3. PDF par le moteur de rapports (en mode test : HTML, sauf force_report_rendering)
        report = self.env["ir.actions.report"]
        content, fmt = report._render_qweb_pdf("rapport_9421.action_report_9421", res_ids=historique.ids)
        attachment = self.env["ir.attachment"].create(
            {
                "name": "etat_9421_%s_%s.%s" % (self.annee, self.company_id.id, "pdf" if fmt == "pdf" else "html"),
                "type": "binary",
                "raw": content,
                "res_model": historique._name,
                "res_id": historique.id,
                "mimetype": "application/pdf" if fmt == "pdf" else "text/html",
            }
        )
        historique.attachment_id = attachment
        return {
            "type": "ir.actions.act_url",
            "url": "/web/content/%d?download=true" % attachment.id,
            "target": "new",
        }
