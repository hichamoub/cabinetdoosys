from odoo import fields, models


class DeclarationTvaEdi(models.Model):
    _inherit = 'declaration.tva.edi'

    cabinet_obligation_id = fields.Many2one('cabinet.obligation', string="Obligation du cabinet", readonly=True,
                                            ondelete='set null', copy=False)
    cabinet_dossier_id = fields.Many2one(related='cabinet_obligation_id.dossier_id', store=True, string="Dossier")
