from odoo import fields, models


class RasDeclaration(models.Model):
    _inherit = 'ras.declaration'

    cabinet_obligation_id = fields.Many2one('cabinet.obligation', string="Obligation du cabinet", readonly=True,
                                            ondelete='set null', copy=False)
    cabinet_dossier_id = fields.Many2one(related='cabinet_obligation_id.dossier_id', store=True, string="Dossier")
