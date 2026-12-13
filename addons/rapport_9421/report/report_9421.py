from odoo import api, models


class Report9421(models.AbstractModel):
    _name = "report.rapport_9421.report_9421_template"
    _description = "État 9421 (rendu)"

    @api.model
    def _get_report_values(self, docids, data=None):
        docs = self.env["rapport.9421.historique"].browse(docids)
        service = self.env["rapport.9421.service"]
        return {
            "doc_ids": docids,
            "doc_model": "rapport.9421.historique",
            "docs": docs,
            "donnees": {doc.id: service.calculer_donnees_rapport(doc.annee, doc.company_id.id) for doc in docs},
        }
