from odoo import _, api, fields, models

STATES = [('todo', "À faire"), ('in_progress', "En cours"), ('done', "Déposée"), ('paid', "Payée"), ('na', "Sans objet")]


class CabinetObligation(models.Model):
    _name = 'cabinet.obligation'
    _description = "Obligation / échéance d'un dossier"
    _inherit = ['mail.thread', 'mail.activity.mixin']
    _order = 'date_deadline, dossier_id'

    name = fields.Char(compute='_compute_name', store=True)
    dossier_id = fields.Many2one('cabinet.dossier', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one(related='dossier_id.company_id', store=True)
    cabinet_company_id = fields.Many2one(related='dossier_id.cabinet_company_id', store=True)
    partner_id = fields.Many2one(related='dossier_id.partner_id', store=True)
    type_id = fields.Many2one('cabinet.obligation.type', required=True, ondelete='restrict', index=True)
    category = fields.Selection(related='type_id.category', store=True)
    period_start = fields.Date(required=True)
    period_end = fields.Date(required=True)
    period_label = fields.Char("Période")
    date_deadline = fields.Date("Échéance", required=True, index=True, tracking=True)
    state = fields.Selection(STATES, default='todo', required=True, tracking=True, index=True)
    user_id = fields.Many2one('res.users', string="Responsable", tracking=True)
    amount = fields.Monetary("Montant", currency_field='currency_id', help="Montant déclaré / à payer.")
    currency_id = fields.Many2one('res.currency', default=lambda self: self.env.ref('base.MAD').id)
    date_done = fields.Date("Date de dépôt")
    done_by_id = fields.Many2one('res.users', string="Déposée par", readonly=True)
    reference = fields.Char("Référence de dépôt", help="Numéro d'accusé SIMPL, DAMANCOM…")
    attachment_ids = fields.Many2many('ir.attachment', string="Pièces (déclaration, accusé, quittance)")
    task_id = fields.Many2one('project.task', string="Tâche", copy=False)
    is_overdue = fields.Boolean(compute='_compute_is_overdue', store=True)
    days_left = fields.Integer(compute='_compute_days_left')
    note = fields.Text("Note")

    _period_uniq = models.Constraint('UNIQUE(dossier_id, type_id, period_start)',
                                     "Cette obligation existe déjà pour ce dossier et cette période.")

    @api.depends('type_id.name', 'period_label', 'dossier_id.name')
    def _compute_name(self):
        for obl in self:
            obl.name = f"{obl.type_id.name} — {obl.period_label or ''}".strip(" —")

    @api.depends('date_deadline', 'state')
    def _compute_is_overdue(self):
        today = fields.Date.context_today(self)
        for obl in self:
            obl.is_overdue = obl.state in ('todo', 'in_progress') and bool(obl.date_deadline) and obl.date_deadline < today

    def _compute_days_left(self):
        today = fields.Date.context_today(self)
        for obl in self:
            obl.days_left = (obl.date_deadline - today).days if obl.date_deadline else 0

    # ------------------------------------------------------------------ actions
    def action_start(self):
        self.write({'state': 'in_progress'})

    def action_mark_done(self):
        for obl in self:
            obl.write({'state': 'done', 'date_done': fields.Date.context_today(self), 'done_by_id': self.env.user.id})
            if obl.task_id and obl.task_id.state not in ('1_done', '1_canceled'):
                obl.task_id.state = '1_done'

    def action_mark_paid(self):
        self.write({'state': 'paid'})

    def action_not_applicable(self):
        self.write({'state': 'na'})
        self.task_id.filtered(lambda t: t.state not in ('1_done', '1_canceled')).write({'state': '1_canceled'})

    def action_reopen(self):
        self.write({'state': 'todo', 'date_done': False, 'done_by_id': False})

    def action_open_declaration(self):
        self.ensure_one()
        xmlid = self.type_id.declaration_action_xmlid
        if not xmlid or not self.env.ref(xmlid, raise_if_not_found=False):
            return False
        action = self.env['ir.actions.act_window']._for_xml_id(xmlid)
        action['context'] = dict(self.env.context, cabinet_obligation_id=self.id,
                                 default_date_from=self.period_start, default_date_to=self.period_end,
                                 allowed_company_ids=[self.company_id.id] if self.company_id else None)
        return action

    def _create_tasks(self):
        Task = self.env['project.task']
        for obl in self.filtered(lambda o: o.type_id.create_task and not o.task_id):
            project = obl.dossier_id._ensure_project()
            obl.task_id = Task.create({
                'name': f"{obl.dossier_id.code} — {obl.name}",
                'project_id': project.id,
                'company_id': project.company_id.id,
                'user_ids': [(6, 0, obl.user_id.ids)],
                'date_deadline': fields.Datetime.to_datetime(obl.date_deadline),
                'cabinet_obligation_id': obl.id,
                'description': obl.type_id.description or False,
            })
        return True
