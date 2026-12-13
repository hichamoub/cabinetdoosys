from odoo import api, fields, models

FLOWS = [
    ('up_partners', "↑ Tiers"), ('up_products', "↑ Produits"), ('up_moves', "↑ Factures et écritures"),
    ('up_payments', "↑ Paiements"), ('up_statements', "↑ Relevés bancaires"), ('up_attachments', "↑ Pièces jointes"),
    ('down_coa', "↓ Plan comptable"), ('down_taxes', "↓ Taxes"), ('down_journals', "↓ Journaux"),
    ('down_partners', "↓ Tiers validés"), ('down_lock_dates', "↓ Dates de verrouillage"), ('down_od', "↓ Écritures d'OD"),
]


class CabinetSyncJob(models.Model):
    _name = 'cabinet.sync.job'
    _description = "Exécution d'un flux de synchronisation"
    _order = 'id desc'

    endpoint_id = fields.Many2one('cabinet.sync.endpoint', required=True, ondelete='cascade', index=True)
    dossier_id = fields.Many2one(related='endpoint_id.dossier_id', store=True)
    company_id = fields.Many2one(related='endpoint_id.company_id', store=True)
    flow = fields.Selection(FLOWS, required=True)
    direction = fields.Selection([('up', "Montant"), ('down', "Descendant")], compute='_compute_direction', store=True)
    date_start = fields.Datetime(default=fields.Datetime.now, required=True)
    date_end = fields.Datetime()
    state = fields.Selection([('running', "En cours"), ('done', "Terminé"), ('warning', "Terminé avec erreurs"),
                              ('error', "Échec")], default='running', required=True, index=True)
    count_read = fields.Integer("Lus")
    count_created = fields.Integer("Créés")
    count_updated = fields.Integer("Modifiés")
    count_skipped = fields.Integer("Inchangés")
    count_error = fields.Integer("En erreur")
    log = fields.Text("Journal")
    error = fields.Text("Erreur")

    @api.depends('flow')
    def _compute_direction(self):
        for job in self:
            job.direction = 'down' if (job.flow or '').startswith('down') else 'up'

    @property
    def display_name_flow(self):
        return dict(FLOWS).get(self.flow, self.flow)

    @api.depends('flow', 'date_start')
    def _compute_display_name(self):
        for job in self:
            job.display_name = "%s — %s" % (dict(FLOWS).get(job.flow, job.flow), job.date_start or '')

    def _log(self, message):
        self.ensure_one()
        self.log = ((self.log or '') + message + "\n")[-100000:]

    def _record_error(self, reference, exc):
        self.ensure_one()
        self.count_error += 1
        self._log("ERREUR %s : %s" % (reference, str(exc)[:500]))

    def _finish(self, exc=None):
        self.ensure_one()
        vals = {'date_end': fields.Datetime.now()}
        if exc is not None:
            vals.update(state='error', error=str(exc)[:4000])
        else:
            vals['state'] = 'warning' if self.count_error else 'done'
        self.write(vals)
