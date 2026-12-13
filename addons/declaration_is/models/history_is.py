# -*- coding: utf-8 -*-
from odoo import api, fields, models
from odoo.exceptions import UserError


class DeclarationIsHistory(models.Model):
    _name = 'declaration.is.history'
    _description = 'Historique des déclarations IS'
    _order = 'date_generation DESC, id DESC'

    company_id = fields.Many2one('res.company', string='Société', required=True, ondelete='cascade')
    annee_exercice = fields.Char(string='Année exercice', required=True,
                                 help="Année de l'exercice fiscal (ex : 2025)")
    date_debut = fields.Date(string="Début de l'exercice")
    date_fin = fields.Date(string="Fin de l'exercice")
    date_generation = fields.Date(string='Date de génération', default=fields.Date.today, required=True)
    statut = fields.Selection(
        selection=[('draft', 'Brouillon'), ('generated', 'Générée')],
        string='Statut', default='generated', required=True)
    xml_filename = fields.Char(string='Nom du fichier XML')
    zip_attachment_id = fields.Many2one('ir.attachment', string='Fichier ZIP', ondelete='set null')

    @api.depends('company_id.name', 'annee_exercice', 'date_generation')
    def _compute_display_name(self):
        for rec in self:
            rec.display_name = "%s - %s (%s)" % (rec.company_id.name, rec.annee_exercice, rec.date_generation)

    def action_download_zip(self):
        """Télécharger à nouveau le fichier ZIP associé."""
        self.ensure_one()
        if not self.zip_attachment_id:
            raise UserError("Aucun fichier ZIP associé à cette déclaration.")
        return {
            'type': 'ir.actions.act_url',
            'url': '/web/content/%d?download=true' % self.zip_attachment_id.id,
            'target': '_self',
        }
