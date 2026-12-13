from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = 'res.config.settings'

    doo6_tenant_token = fields.Char("Jeton du nœud maître", config_parameter='doo6.tenant_token',
                                    help="Jeton partagé avec le maître doo6 (Tower). Requis par /doo6/health et /doo6/inventory.")
    doo6_cabinet_slug = fields.Char("Identifiant du cabinet (sous-domaine)", config_parameter='doo6.cabinet_slug')
