from odoo import fields, models


class CabinetSyncMap(models.Model):
    _name = 'cabinet.sync.map'
    _description = "Correspondance d'identifiants cabinet ↔ client"
    _rec_name = 'model'
    _order = 'id desc'

    endpoint_id = fields.Many2one('cabinet.sync.endpoint', required=True, ondelete='cascade', index=True)
    model = fields.Char(required=True, index=True)
    remote_id = fields.Integer("Id distant", required=True, index=True)
    local_id = fields.Integer("Id local", required=True, index=True)
    hash = fields.Char("Empreinte", help="Empreinte des données synchronisées : inchangée = rien à rejouer.")
    remote_write_date = fields.Datetime("Modifié côté client")
    direction = fields.Selection([('up', "Montant"), ('down', "Descendant")], required=True, default='up')

    _endpoint_model_remote_uniq = models.Constraint(
        'unique(endpoint_id, model, remote_id)', "Cet enregistrement distant est déjà mis en correspondance.")
    _endpoint_model_local_uniq = models.Constraint(
        'unique(endpoint_id, model, local_id)', "Cet enregistrement local est déjà mis en correspondance.")
