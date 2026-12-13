import logging
from datetime import date

from dateutil.relativedelta import relativedelta

from odoo import _, api, fields, models
from odoo.exceptions import UserError

_logger = logging.getLogger(__name__)

MODES = [
    ('depot', "Dépôt (portail, société dans la base cabinet)"),
    ('gestion', "Gestion (utilisateurs internes, société dans la base cabinet)"),
    ('base_dediee', "Base dédiée (pile cabinet)"),
    ('pile', "Pile d'extension"),
    ('externe', "Odoo externe du client"),
]
MONTH_SELECTION = [(str(i), m) for i, m in enumerate(
    ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"], 1)]


class CabinetDossier(models.Model):
    _name = 'cabinet.dossier'
    _description = "Dossier client du cabinet"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'code, name'
    _check_company_auto = True

    name = fields.Char("Nom du dossier", required=True, tracking=True)
    code = fields.Char("Code", required=True, copy=False, default=lambda self: _("Nouveau"), tracking=True)
    active = fields.Boolean(default=True)
    partner_id = fields.Many2one('res.partner', string="Client", required=True, tracking=True,
                                 domain="[('is_company', '=', True)]")
    company_id = fields.Many2one('res.company', string="Société cliente (Odoo)", tracking=True, copy=False,
                                 help="Société Odoo du client dans la base du cabinet (modes dépôt et gestion).")
    cabinet_company_id = fields.Many2one('res.company', string="Cabinet", required=True,
                                        default=lambda self: self.env.company, help="Société du cabinet qui tient le dossier.")
    mode = fields.Selection(MODES, required=True, default='depot', tracking=True)
    client_subdomain = fields.Char("Sous-domaine client", help="ex. client.doo6.ma (option)")

    # régime
    legal_form = fields.Selection([('sarl', "SARL"), ('sarlau', "SARL AU"), ('sa', "SA"), ('sas', "SAS"), ('snc', "SNC"),
                                   ('pp', "Personne physique / entreprise individuelle"), ('ae', "Auto-entrepreneur"),
                                   ('asso', "Association"), ('autre', "Autre")], string="Forme juridique", default='sarl')
    regime = fields.Selection([('is', "IS"), ('ir', "IR")], string="Régime d'imposition", required=True, default='is', tracking=True)
    tva_periodicity = fields.Selection([('monthly', "Mensuelle"), ('quarterly', "Trimestrielle"), ('none', "Non assujetti / exonéré")],
                                       string="Périodicité TVA", required=True, default='monthly', tracking=True)
    tva_regime = fields.Selection([('encaissement', "Encaissement"), ('debit', "Débit")], string="Régime TVA",
                                  required=True, default='encaissement', tracking=True)
    has_employees = fields.Boolean("Salariés", help="Déclenche les obligations sociales (IR salaires, CNSS, 9421).")
    fy_last_month = fields.Selection(MONTH_SELECTION, string="Mois de clôture", required=True, default='12')
    fy_last_day = fields.Integer("Jour de clôture", required=True, default=31)
    date_start = fields.Date("Début de mission", required=True, default=fields.Date.context_today,
                             help="Les obligations sont générées à partir de cette date.")
    date_end = fields.Date("Fin de mission")

    # équipe et honoraires
    responsable_id = fields.Many2one('res.users', string="Collaborateur responsable", tracking=True,
                                     default=lambda self: self.env.user)
    chef_mission_id = fields.Many2one('res.users', string="Chef de mission", tracking=True)
    contract_id = fields.Many2one('contract.contract', string="Lettre de mission",
                                  domain="[('partner_id', 'child_of', partner_id), ('contract_type', '=', 'sale')]")
    project_id = fields.Many2one('project.project', string="Projet des missions", copy=False)
    nextcloud_folder = fields.Char("Dossier Nextcloud", help="Chemin du dossier du client dans le Nextcloud du cabinet.")
    note = fields.Html("Notes")

    # obligations et santé
    obligation_ids = fields.One2many('cabinet.obligation', 'dossier_id', string="Obligations")
    obligation_open_count = fields.Integer(compute='_compute_obligation_open_count')
    obligation_overdue_count = fields.Integer(compute='_compute_obligation_counts', store=True, string="Échéances en retard")
    obligation_next_date = fields.Date(compute='_compute_obligation_counts', store=True, string="Prochaine échéance")
    health = fields.Selection([('ok', "À jour"), ('warning', "Échéance proche"), ('late', "En retard")],
                              compute='_compute_health', store=True, string="Santé")
    task_count = fields.Integer(compute='_compute_task_count')

    _code_uniq = models.Constraint('UNIQUE(code, cabinet_company_id)', "Le code du dossier doit être unique dans le cabinet.")

    # ------------------------------------------------------------------ calculs
    @api.depends('obligation_ids.state', 'obligation_ids.date_deadline')
    def _compute_obligation_counts(self):
        today = fields.Date.context_today(self)
        for dossier in self:
            open_obl = dossier.obligation_ids.filtered(lambda o: o.state in ('todo', 'in_progress'))
            dossier.obligation_overdue_count = len(open_obl.filtered(lambda o: o.date_deadline < today))
            upcoming = open_obl.filtered(lambda o: o.date_deadline >= today).mapped('date_deadline')
            dossier.obligation_next_date = min(upcoming) if upcoming else False

    @api.depends('obligation_ids.state')
    def _compute_obligation_open_count(self):
        for dossier in self:
            dossier.obligation_open_count = len(dossier.obligation_ids.filtered(lambda o: o.state in ('todo', 'in_progress')))

    @api.depends('obligation_overdue_count', 'obligation_next_date')
    def _compute_health(self):
        today = fields.Date.context_today(self)
        for dossier in self:
            if dossier.obligation_overdue_count:
                dossier.health = 'late'
            elif dossier.obligation_next_date and (dossier.obligation_next_date - today).days <= 7:
                dossier.health = 'warning'
            else:
                dossier.health = 'ok'

    def _compute_task_count(self):
        data = self.env['project.task']._read_group([('cabinet_dossier_id', 'in', self.ids), ('state', 'not in', ('1_done', '1_canceled'))],
                                                    ['cabinet_dossier_id'], ['__count'])
        counts = {d.id: c for d, c in data}
        for dossier in self:
            dossier.task_count = counts.get(dossier.id, 0)

    @api.constrains('fy_last_day', 'fy_last_month')
    def _check_fy(self):
        for dossier in self:
            if not 1 <= dossier.fy_last_day <= 31:
                raise UserError(_("Le jour de clôture doit être compris entre 1 et 31."))

    # ------------------------------------------------------------------ cycle de vie
    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            if not vals.get('code') or vals['code'] == _("Nouveau"):
                vals['code'] = self.env['ir.sequence'].next_by_code('cabinet.dossier') or _("Nouveau")
        dossiers = super().create(vals_list)
        for dossier in dossiers:
            if dossier.company_id:
                dossier.company_id.cabinet_dossier_id = dossier
        return dossiers

    def write(self, vals):
        res = super().write(vals)
        if 'company_id' in vals:
            for dossier in self.filtered('company_id'):
                dossier.company_id.cabinet_dossier_id = dossier
        return res

    # ------------------------------------------------------------------ actions
    def action_create_company(self):
        """Crée la société Odoo du client dans la base du cabinet (modes dépôt / gestion), charge le plan comptable
        marocain et donne l'accès à l'équipe du cabinet."""
        for dossier in self:
            if dossier.company_id:
                raise UserError(_("Le dossier %s a déjà une société Odoo.", dossier.name))
            if dossier.mode not in ('depot', 'gestion'):
                raise UserError(_("Une société dans la base du cabinet ne se crée qu'en mode dépôt ou gestion."))
            company = self.env['res.company'].create({
                'name': dossier.partner_id.name,
                'partner_id': dossier.partner_id.id,
                'country_id': self.env.ref('base.ma').id,
                'currency_id': self.env.ref('base.MAD').id,
                'fiscalyear_last_day': dossier.fy_last_day,
                'fiscalyear_last_month': dossier.fy_last_month,
                'cabinet_dossier_id': dossier.id,
            })
            dossier.company_id = company
            staff = self.env.ref('doosys_cabinet.group_cabinet_collaborateur').all_user_ids
            (staff | self.env.user).write({'company_ids': [(4, company.id)]})
            if not self.env.context.get('cabinet_skip_chart'):
                self.env['account.chart.template'].try_loading('ma', company, install_demo=False)
            dossier.message_post(body=_("Société Odoo « %s » créée (plan comptable marocain).", company.name))
        return True

    def _ensure_project(self):
        Project = self.env['project.project']
        for dossier in self.filtered(lambda d: not d.project_id):
            dossier.project_id = Project.create({
                'name': _("Dossier %s", dossier.name),
                'partner_id': dossier.partner_id.id,
                'company_id': dossier.cabinet_company_id.id,
                'user_id': dossier.responsable_id.id,
                'cabinet_dossier_id': dossier.id,
                'allow_timesheets': True,
            })
        return self.mapped('project_id')

    def action_generate_obligations(self, horizon_months=12):
        """Génère les obligations manquantes jusqu'à aujourd'hui + horizon (idempotent)."""
        Obligation = self.env['cabinet.obligation']
        types = self.env['cabinet.obligation.type'].search([])
        today = fields.Date.context_today(self)
        created = Obligation
        for dossier in self.filtered('active'):
            date_to = today + relativedelta(months=horizon_months)
            if dossier.date_end:
                date_to = min(date_to, dossier.date_end + relativedelta(months=6))
            existing = {(o.type_id.id, o.period_start) for o in dossier.obligation_ids}
            for otype in types.filtered(lambda t: t._matches(dossier)):
                for start, end, deadline, label in otype._periods(dossier, dossier.date_start, date_to):
                    if (otype.id, start) in existing:
                        continue
                    created |= Obligation.create({
                        'dossier_id': dossier.id, 'type_id': otype.id, 'period_start': start, 'period_end': end,
                        'date_deadline': deadline, 'period_label': label,
                        'user_id': dossier.responsable_id.id,
                    })
        created._create_tasks()
        return created

    def action_view_obligations(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('doosys_cabinet.action_cabinet_obligation')
        action['domain'] = [('dossier_id', '=', self.id)]
        action['context'] = {'default_dossier_id': self.id, 'search_default_open': 1}
        return action

    def action_view_tasks(self):
        self.ensure_one()
        self._ensure_project()
        action = self.env['ir.actions.act_window']._for_xml_id('project.action_view_all_task')
        action['domain'] = [('cabinet_dossier_id', '=', self.id)]
        action['context'] = {'default_project_id': self.project_id.id}
        return action

    @api.model
    def get_dashboard_data(self):
        """Données du tableau de bord (Owl) : indicateurs, prochaines échéances, dossiers en retard, charge."""
        Obligation = self.env['cabinet.obligation']
        today = fields.Date.context_today(self)
        week_end = today + relativedelta(days=7)
        month_start = today.replace(day=1)
        open_dom = [('state', 'in', ('todo', 'in_progress'))]
        dossiers = self.search([])
        state_labels = dict(Obligation._fields['state']._description_selection(self.env))
        upcoming = Obligation.search(open_dom, order='date_deadline, dossier_id', limit=25)
        by_user = {}
        for d_user, is_overdue, count in Obligation._read_group(open_dom, ['user_id', 'is_overdue'], ['__count']):
            key = d_user.name if d_user else _("Non affecté")
            entry = by_user.setdefault(key, {'name': key, 'open': 0, 'overdue': 0})
            entry['open'] += count
            if is_overdue:
                entry['overdue'] += count
        max_open = max([u['open'] for u in by_user.values()] or [1])
        for u in by_user.values():
            u['pct'] = round(100 * u['open'] / max_open)
        return {
            'today': fields.Date.to_string(today), 'week_end': fields.Date.to_string(week_end),
            'month_start': fields.Date.to_string(month_start),
            'kpi': {
                'dossiers': len(dossiers),
                'overdue': Obligation.search_count([('is_overdue', '=', True)]),
                'week': Obligation.search_count(open_dom + [('date_deadline', '>=', today), ('date_deadline', '<=', week_end)]),
                'done_month': Obligation.search_count([('state', 'in', ('done', 'paid')), ('date_done', '>=', month_start)]),
            },
            'upcoming': [{
                'id': o.id, 'deadline': fields.Date.to_string(o.date_deadline), 'dossier': o.dossier_id.display_name,
                'type': o.type_id.name, 'period': o.period_label or '', 'user': o.user_id.name or '',
                'state': o.state, 'state_label': state_labels.get(o.state, o.state), 'overdue': o.is_overdue,
            } for o in upcoming],
            'late_dossiers': [{'id': d.id, 'code': d.code, 'name': d.name, 'overdue': d.obligation_overdue_count}
                              for d in dossiers.filtered('obligation_overdue_count').sorted('obligation_overdue_count', reverse=True)[:10]],
            'by_user': sorted(by_user.values(), key=lambda u: -u['open']),
        }

    @api.model
    def _cron_generate_obligations(self):
        dossiers = self.search([('active', '=', True)])
        created = dossiers.action_generate_obligations()
        _logger.info("Échéancier cabinet : %d obligation(s) générée(s) pour %d dossier(s)", len(created), len(dossiers))
        # recalcul des indicateurs stockés (retards du jour)
        self.env['cabinet.obligation'].search([('state', 'in', ('todo', 'in_progress'))])._compute_is_overdue()
        dossiers._compute_obligation_counts()
        dossiers._compute_health()
