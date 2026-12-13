from odoo import fields, models


class AccountMove(models.Model):
    _inherit = 'account.move'

    cabinet_sync_endpoint_id = fields.Many2one('cabinet.sync.endpoint', string="Importé par le connecteur", readonly=True,
                                               copy=False, index=True)
    cabinet_sync_remote_name = fields.Char("Numéro chez le client", readonly=True, copy=False)
