from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    cabinet_dossier_id = fields.Many2one('cabinet.dossier', string="Dossier cabinet", readonly=True,
                                         help="Dossier du cabinet dont cette société est le client.")
    is_cabinet_office = fields.Boolean("Société du cabinet", help="Coché sur la société du cabinet lui-même.")
