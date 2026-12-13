from odoo import _, api, fields, models
from odoo.exceptions import UserError


class CabinetDossier(models.Model):
    _inherit = 'cabinet.dossier'

    gestion_enabled = fields.Boolean("Gestion activée", copy=False, tracking=True)
    gestion_user_ids = fields.One2many('res.users', 'cabinet_gestion_dossier_id', string="Utilisateurs du client")
    gestion_user_count = fields.Integer(compute='_compute_gestion_counts')
    review_ids = fields.One2many('cabinet.period.review', 'dossier_id', string="Revues de période")
    review_open_count = fields.Integer(compute='_compute_gestion_counts')
    last_locked_period = fields.Date(compute='_compute_gestion_counts', string="Dernière période verrouillée")

    def _compute_gestion_counts(self):
        for dossier in self:
            dossier.gestion_user_count = len(dossier.gestion_user_ids)
            dossier.review_open_count = len(dossier.review_ids.filtered(lambda r: r.state != 'locked'))
            locked = dossier.review_ids.filtered(lambda r: r.state == 'locked').mapped('period_end')
            dossier.last_locked_period = max(locked) if locked else False

    def action_enable_gestion(self):
        """Active le mode gestion : société Odoo requise, groupe client-gestion, revue du mois courant."""
        for dossier in self:
            if dossier.mode not in ('gestion', 'depot'):
                raise UserError(_("Le mode gestion ne s'active que pour un dossier hébergé dans la base du cabinet."))
            if not dossier.company_id:
                dossier.action_create_company()
            dossier.write({'mode': 'gestion', 'gestion_enabled': True})
            today = fields.Date.context_today(self).replace(day=1)
            if not dossier.review_ids.filtered(lambda r: r.period_start == today):
                self.env['cabinet.period.review'].create({'dossier_id': dossier.id, 'period_start': today})
            dossier.message_post(body=_("Mode gestion activé : le client peut saisir dans la société « %s ».", dossier.company_id.name))
        return True

    def action_create_gestion_user(self, partner=None, login=None):
        """Crée (ou rattache) un utilisateur client limité à la société du dossier."""
        self.ensure_one()
        if not self.gestion_enabled:
            raise UserError(_("Activez d'abord le mode gestion."))
        partner = partner or self.partner_id
        login = login or partner.email
        if not login:
            raise UserError(_("Le contact %s n'a pas d'adresse e-mail pour servir d'identifiant.", partner.name))
        user = self.env['res.users'].sudo().search([('login', '=', login)], limit=1)
        group = self.env.ref('doosys_cabinet_gestion.group_cabinet_client_gestion')
        if user:
            user.write({'group_ids': [(4, group.id)], 'company_ids': [(6, 0, self.company_id.ids)], 'company_id': self.company_id.id,
                        'cabinet_gestion_dossier_id': self.id})
        else:
            user = self.env['res.users'].sudo().with_context(no_reset_password=True).create({
                'name': partner.name, 'login': login, 'partner_id': partner.id if partner != self.partner_id else False,
                'company_id': self.company_id.id, 'company_ids': [(6, 0, self.company_id.ids)],
                'group_ids': [(6, 0, [group.id])], 'cabinet_gestion_dossier_id': self.id,
            })
        return user

    def action_open_gestion_user_wizard(self):
        self.ensure_one()
        user = self.action_create_gestion_user()
        return {'type': 'ir.actions.act_window', 'res_model': 'res.users', 'res_id': user.id, 'views': [(False, 'form')], 'target': 'current'}

    def action_view_reviews(self):
        self.ensure_one()
        action = self.env['ir.actions.act_window']._for_xml_id('doosys_cabinet_gestion.action_cabinet_period_review')
        action['domain'] = [('dossier_id', '=', self.id)]
        action['context'] = {'default_dossier_id': self.id}
        return action


class ResUsers(models.Model):
    _inherit = 'res.users'

    cabinet_gestion_dossier_id = fields.Many2one('cabinet.dossier', string="Dossier client (gestion)", ondelete='set null')
