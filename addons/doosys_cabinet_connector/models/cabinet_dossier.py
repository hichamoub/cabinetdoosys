from odoo import api, fields, models


class CabinetDossier(models.Model):
    _inherit = 'cabinet.dossier'

    sync_endpoint_ids = fields.One2many('cabinet.sync.endpoint', 'dossier_id', string="Points de synchronisation")
    sync_endpoint_count = fields.Integer(compute='_compute_sync_state')
    sync_state = fields.Selection([('none', "Aucun"), ('ok', "Synchronisé"), ('error', "En erreur")],
                                  compute='_compute_sync_state', string="Synchronisation")
    sync_last = fields.Datetime(compute='_compute_sync_state', string="Dernière synchronisation")

    @api.depends('sync_endpoint_ids.state', 'sync_endpoint_ids.last_sync')
    def _compute_sync_state(self):
        for dossier in self:
            eps = dossier.sync_endpoint_ids
            dossier.sync_endpoint_count = len(eps)
            dossier.sync_last = max(eps.mapped('last_sync') or [False])
            dossier.sync_state = 'none' if not eps else ('error' if any(e.state == 'error' for e in eps) else 'ok')

    def action_view_sync_endpoints(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'cabinet.sync.endpoint', 'view_mode': 'list,form',
                'domain': [('dossier_id', '=', self.id)], 'name': "Connecteur",
                'context': {'default_dossier_id': self.id, 'default_name': "%s — Odoo client" % self.name}}

    @api.model
    def get_dashboard_data(self):
        data = super().get_dashboard_data()
        Endpoint = self.env['cabinet.sync.endpoint']
        errors = Endpoint.search([('state', '=', 'error')])
        data['sync'] = {
            'endpoints': Endpoint.search_count([]),
            'errors': [{'id': e.id, 'name': e.name, 'dossier': e.dossier_id.display_name, 'error': (e.last_error or '')[:160]}
                       for e in errors],
        }
        return data
