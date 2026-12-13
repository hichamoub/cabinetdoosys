from odoo import fields, models


class ProjectProject(models.Model):
    _inherit = 'project.project'

    cabinet_dossier_id = fields.Many2one('cabinet.dossier', string="Dossier cabinet", index=True, ondelete='set null')


class ProjectTask(models.Model):
    _inherit = 'project.task'

    cabinet_dossier_id = fields.Many2one(related='project_id.cabinet_dossier_id', store=True, index=True)
    cabinet_obligation_id = fields.Many2one('cabinet.obligation', string="Obligation", ondelete='set null')
