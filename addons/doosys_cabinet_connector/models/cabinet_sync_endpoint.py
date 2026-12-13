import hashlib
import json
import logging
import os

from odoo import _, api, fields, models
from odoo.exceptions import UserError

from .rpc_client import OdooClient, RPCError
from .cabinet_sync_job import FLOWS

_logger = logging.getLogger(__name__)

UP_FLOWS = ['up_partners', 'up_products', 'up_moves', 'up_payments', 'up_statements', 'up_attachments']
DOWN_FLOWS = ['down_coa', 'down_taxes', 'down_journals', 'down_partners', 'down_lock_dates', 'down_od']


class CabinetSyncEndpoint(models.Model):
    _name = 'cabinet.sync.endpoint'
    _description = "Point de synchronisation d'une base cliente"
    _inherit = ['mail.thread']
    _order = 'dossier_id, id'

    name = fields.Char(required=True, tracking=True)
    active = fields.Boolean(default=True)
    dossier_id = fields.Many2one('cabinet.dossier', string="Dossier", required=True, ondelete='restrict', index=True,
                                 tracking=True)
    company_id = fields.Many2one(related='dossier_id.company_id', store=True, string="Société cliente (base cabinet)")
    cabinet_company_id = fields.Many2one(related='dossier_id.cabinet_company_id', store=True)
    url = fields.Char("URL de l'Odoo client", required=True, help="ex. http://doo6-ext1-odoo:8069 ou https://erp.client.ma")
    db = fields.Char("Base", required=True)
    login = fields.Char("Utilisateur technique", required=True, default='cab-sync')
    api_key_env = fields.Char("Variable d'environnement de la clé API",
                              help="Nom de la variable d'environnement du conteneur Odoo qui contient la clé API "
                                   "(ou le mot de passe) de l'utilisateur technique. Conseillé : rien n'est stocké en base.")
    api_key = fields.Char("Clé API (secours)", help="Utilisée seulement si la variable d'environnement est vide.")
    direction = fields.Selection([('up', "Montant (client → cabinet)"), ('down', "Descendant (cabinet → client)"),
                                  ('both', "Les deux")], required=True, default='both', tracking=True)
    interval_hours = fields.Integer("Fréquence (heures)", default=1, required=True)
    since_date = fields.Date("Ignorer avant le", help="Les factures, écritures et paiements antérieurs ne sont pas repris.")
    remote_company_id = fields.Integer("Id de la société distante",
                                       help="Vide : déterminé au test de connexion (société unique ou de même nom).")
    remote_company_name = fields.Char("Société distante", readonly=True)
    remote_version = fields.Char("Version Odoo distante", readonly=True)
    state = fields.Selection([('draft', "Non testé"), ('ok', "Opérationnel"), ('error', "En erreur")],
                             default='draft', required=True, tracking=True)
    last_sync = fields.Datetime("Dernière synchronisation", readonly=True)
    last_error = fields.Text("Dernière erreur", readonly=True)
    watermarks = fields.Json("Horodatages par flux", default=dict)
    # flux activés
    sync_partners = fields.Boolean("Tiers", default=True)
    sync_products = fields.Boolean("Produits", default=True)
    sync_moves = fields.Boolean("Factures et écritures", default=True)
    sync_payments = fields.Boolean("Paiements", default=True)
    sync_statements = fields.Boolean("Relevés bancaires", default=True)
    sync_attachments = fields.Boolean("Pièces jointes des factures", default=True)
    sync_coa = fields.Boolean("Plan comptable", default=True)
    sync_taxes = fields.Boolean("Taxes", default=True)
    sync_journals = fields.Boolean("Journaux", default=True)
    sync_down_partners = fields.Boolean("Tiers validés", default=True)
    sync_lock_dates = fields.Boolean("Dates de verrouillage", default=True)
    sync_od = fields.Boolean("Écritures d'OD du cabinet", default=True)

    job_ids = fields.One2many('cabinet.sync.job', 'endpoint_id', string="Exécutions")
    map_ids = fields.One2many('cabinet.sync.map', 'endpoint_id', string="Correspondances")
    job_count = fields.Integer(compute='_compute_counts')
    map_count = fields.Integer(compute='_compute_counts')
    error_count = fields.Integer(compute='_compute_counts', string="Exécutions en erreur (10 dernières)")

    _dossier_url_db_uniq = models.Constraint('unique(dossier_id, url, db)',
                                             "Ce dossier a déjà un point de synchronisation vers cette base.")

    @api.depends('job_ids.state', 'map_ids')
    def _compute_counts(self):
        for ep in self:
            ep.job_count = len(ep.job_ids)
            ep.map_count = len(ep.map_ids)
            ep.error_count = len(ep.job_ids.sorted('id', reverse=True)[:10].filtered(lambda j: j.state in ('error', 'warning')))

    @api.constrains('dossier_id')
    def _check_dossier_company(self):
        for ep in self:
            if not ep.dossier_id.company_id:
                raise UserError(_("Le dossier %s n'a pas de société Odoo dans la base cabinet : créez-la d'abord "
                                  "(la synchronisation y écrit les factures et écritures).", ep.dossier_id.name))

    # -- connexion -----------------------------------------------------------------------------------------------------
    def _password(self):
        self.ensure_one()
        if self.api_key_env:
            value = os.environ.get(self.api_key_env, '')
            if value:
                return value
        if self.api_key:
            return self.api_key
        raise UserError(_("Aucune clé API pour %s : renseignez la variable d'environnement ou la clé de secours.", self.name))

    def _client(self):
        """Client RPC (surchargé dans les tests par un client local)."""
        self.ensure_one()
        return OdooClient(self.url, self.db, self.login, self._password())

    def _resolve_remote_company(self, client):
        self.ensure_one()
        companies = client.search_read('res.company', [], ['name'])
        if self.remote_company_id:
            match = [c for c in companies if c['id'] == self.remote_company_id]
            if not match:
                raise UserError(_("La société distante %s n'existe pas (sociétés : %s).", self.remote_company_id,
                                  ", ".join("%s=%s" % (c['id'], c['name']) for c in companies)))
            return match[0]
        if len(companies) == 1:
            return companies[0]
        wanted = {(self.company_id.name or '').strip().lower(), (self.dossier_id.partner_id.name or '').strip().lower()}
        match = [c for c in companies if (c['name'] or '').strip().lower() in wanted]
        if len(match) == 1:
            return match[0]
        raise UserError(_("Plusieurs sociétés distantes, aucune ne porte le nom du dossier : indiquez l'identifiant "
                          "(sociétés : %s).", ", ".join("%s=%s" % (c['id'], c['name']) for c in companies)))

    def action_test_connection(self):
        for ep in self:
            try:
                client = ep._client()
                version = client.version()
                client.uid  # authentification
                company = ep._resolve_remote_company(client)
                ep.write({'state': 'ok', 'last_error': False, 'remote_version': version,
                          'remote_company_id': company['id'], 'remote_company_name': company['name']})
                ep.message_post(body=_("Connexion vérifiée : Odoo %s, société « %s ».", version, company['name']))
            except (RPCError, UserError) as exc:
                ep.write({'state': 'error', 'last_error': str(exc)})
                raise UserError(_("Connexion impossible : %s", exc)) from exc
        return True

    # -- orchestration ---------------------------------------------------------------------------------------------------
    def _flows(self, direction):
        self.ensure_one()
        enabled = {
            'up_partners': self.sync_partners, 'up_products': self.sync_products, 'up_moves': self.sync_moves,
            'up_payments': self.sync_payments, 'up_statements': self.sync_statements, 'up_attachments': self.sync_attachments,
            'down_coa': self.sync_coa, 'down_taxes': self.sync_taxes, 'down_journals': self.sync_journals,
            'down_partners': self.sync_down_partners, 'down_lock_dates': self.sync_lock_dates, 'down_od': self.sync_od,
        }
        flows = (UP_FLOWS if direction == 'up' else DOWN_FLOWS)
        return [f for f in flows if enabled[f]]

    def _directions(self):
        self.ensure_one()
        return ['up', 'down'] if self.direction == 'both' else [self.direction]

    def action_sync_now(self):
        """Met en file d'attente (queue_job) une passe complète ; immédiat en test (test_queue_job_no_delay)."""
        for ep in self:
            for direction in ep._directions():
                ep.with_delay(identity_key="cabinet_sync_%s_%s" % (ep.id, direction),
                              description="Synchronisation %s (%s)" % (ep.name, direction)).run_direction(direction)
        return True

    def run_direction(self, direction):
        self.ensure_one()
        results = []
        for flow in self._flows(direction):
            results.append(self.run_flow(flow))
        self.last_sync = fields.Datetime.now()
        if all(j.state in ('done', 'warning') for j in results):
            if self.state != 'ok':
                self.state = 'ok'
        return [j.id for j in results]

    def run_flow(self, flow):
        """Exécute un flux dans une exécution `cabinet.sync.job` ; une exception globale met le point en erreur,
        les erreurs par enregistrement sont consignées dans l'exécution et n'arrêtent pas le lot."""
        self.ensure_one()
        job = self.env['cabinet.sync.job'].create({'endpoint_id': self.id, 'flow': flow})
        try:
            client = self._client()
            if not self.remote_company_id:
                company = self._resolve_remote_company(client)
                self.write({'remote_company_id': company['id'], 'remote_company_name': company['name']})
            self.remote_version = client.version()
            getattr(self, '_flow_' + flow)(job, client)
            job._finish()
            self.last_error = False
        except Exception as exc:  # noqa: BLE001 - le journal doit garder la cause
            _logger.exception("Connecteur cabinet %s, flux %s", self.name, flow)
            job._finish(exc)
            self.write({'state': 'error', 'last_error': "%s : %s" % (dict(FLOWS).get(flow, flow), str(exc)[:1000])})
        return job

    @api.model
    def _cron_sync(self):
        now = fields.Datetime.now()
        for ep in self.search([('state', '!=', 'draft')]):
            due = not ep.last_sync or (now - ep.last_sync).total_seconds() >= ep.interval_hours * 3600
            if due:
                ep.action_sync_now()

    # -- correspondances et horodatages ---------------------------------------------------------------------------------
    @staticmethod
    def _hash(payload):
        return hashlib.sha1(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()

    def _map_get(self, model, remote_id=None, local_id=None):
        self.ensure_one()
        domain = [('endpoint_id', '=', self.id), ('model', '=', model)]
        domain.append(('remote_id', '=', remote_id) if remote_id is not None else ('local_id', '=', local_id))
        return self.env['cabinet.sync.map'].search(domain, limit=1)

    def _map_set(self, model, remote_id, local_id, payload_hash=None, direction='up', remote_write_date=None):
        self.ensure_one()
        entry = self._map_get(model, remote_id=remote_id)
        vals = {'local_id': local_id, 'hash': payload_hash, 'direction': direction,
                'remote_write_date': fields.Datetime.to_datetime(self._dt_string(remote_write_date)) if remote_write_date else False}
        if entry:
            entry.write(vals)
        else:
            entry = self.env['cabinet.sync.map'].create(dict(vals, endpoint_id=self.id, model=model, remote_id=remote_id))
        return entry

    def _local(self, model, remote_id):
        """Enregistrement local correspondant à un id distant (vide si inconnu)."""
        entry = self._map_get(model, remote_id=remote_id)
        rec = self.env[model].browse(entry.local_id) if entry else self.env[model]
        return rec.exists() if rec else rec

    def _remote_id(self, model, local_id):
        entry = self._map_get(model, local_id=local_id)
        return entry.remote_id if entry else False

    def _watermark(self, flow):
        return (self.watermarks or {}).get(flow)

    @staticmethod
    def _dt_string(value):
        """Horodatage distant → chaîne Odoo sans microsecondes (un Odoo réel n'en renvoie pas, un client local si)."""
        if not value:
            return False
        return fields.Datetime.to_string(value).split('.')[0] if not isinstance(value, str) else value.split('.')[0]

    def _set_watermark(self, flow, value):
        value = self._dt_string(value)
        if value:
            marks = dict(self.watermarks or {})
            if not marks.get(flow) or value > str(marks[flow]):
                marks[flow] = value
                self.watermarks = marks

    # -- actions d'affichage ---------------------------------------------------------------------------------------------
    def action_view_jobs(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'cabinet.sync.job', 'view_mode': 'list,form',
                'domain': [('endpoint_id', '=', self.id)], 'name': _("Exécutions"),
                'context': {'default_endpoint_id': self.id}}

    def action_view_maps(self):
        self.ensure_one()
        return {'type': 'ir.actions.act_window', 'res_model': 'cabinet.sync.map', 'view_mode': 'list',
                'domain': [('endpoint_id', '=', self.id)], 'name': _("Correspondances")}
