from odoo import api, fields, models


class CabinetPieceMemory(models.Model):
    """Mémoire d'imputation : pour un tiers et une société, le compte et la taxe validés les dernières fois."""
    _name = 'cabinet.piece.memory'
    _description = "Mémoire d'imputation par tiers"
    _order = 'use_count desc'

    partner_id = fields.Many2one('res.partner', required=True, ondelete='cascade', index=True)
    company_id = fields.Many2one('res.company', required=True, ondelete='cascade', index=True)
    move_type = fields.Selection([('in_invoice', "Achat"), ('out_invoice', "Vente")], required=True, default='in_invoice')
    account_id = fields.Many2one('account.account', string="Compte", required=True, check_company=True)
    tax_ids = fields.Many2many('account.tax', string="Taxes", check_company=True)
    product_id = fields.Many2one('product.product', string="Article", check_company=True)
    label = fields.Char("Libellé habituel")
    use_count = fields.Integer("Utilisations", default=1)
    last_used = fields.Date(default=fields.Date.context_today)

    _uniq = models.Constraint('UNIQUE(partner_id, company_id, move_type)', "Une seule mémoire par tiers, société et sens.")

    @api.model
    def _learn(self, partner, company, move_type, line):
        """Mémorise (ou renforce) l'imputation d'une ligne de facture validée."""
        if not partner or not line.account_id:
            return
        mem = self.search([('partner_id', '=', partner.id), ('company_id', '=', company.id), ('move_type', '=', move_type)], limit=1)
        vals = {'account_id': line.account_id.id, 'tax_ids': [(6, 0, line.tax_ids.ids)],
                'product_id': line.product_id.id, 'label': line.name, 'last_used': fields.Date.context_today(self)}
        if mem:
            mem.write({**vals, 'use_count': mem.use_count + 1})
        else:
            self.create({**vals, 'partner_id': partner.id, 'company_id': company.id, 'move_type': move_type})

    @api.model
    def _recall(self, partner, company, move_type):
        return self.search([('partner_id', '=', partner.id), ('company_id', '=', company.id), ('move_type', '=', move_type)], limit=1)
