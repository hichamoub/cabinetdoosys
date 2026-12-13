from odoo import api, models
from odoo.exceptions import UserError
from odoo.tools.translate import _


class RasDeclarationWizard(models.TransientModel):
    _inherit = 'ras.declaration.wizard'

    def _cabinet_obligation(self):
        obl_id = self.env.context.get('cabinet_obligation_id')
        return self.env['cabinet.obligation'].browse(obl_id) if obl_id else self.env['cabinet.obligation']

    @api.model
    def _obligation_moves(self, obligation):
        """Factures fournisseurs comptabilisées de la société portant une retenue (tous types) : l'assistant ne garde
        ensuite que celles payées dans la période déclarée."""
        return self.env['account.move'].search([
            ('company_id', '=', obligation.company_id.id), ('move_type', 'in', ('in_invoice', 'in_refund')),
            ('state', '=', 'posted'), ('ras_amount', '!=', 0),
        ])

    @api.model
    def default_get(self, fields_list):
        obligation = self._cabinet_obligation()
        if obligation and not obligation.company_id:
            raise UserError(_("Le dossier %s n'a pas de société Odoo : la déclaration RAS ne peut pas être préparée ici.",
                              obligation.dossier_id.name))
        # active_ids ne désigne des factures que depuis la liste des factures : depuis une obligation, c'est l'obligation.
        if obligation and self.env.context.get('active_model') != 'account.move':
            self = self.with_context(active_ids=self._obligation_moves(obligation).ids, active_model='account.move')
        res = super(RasDeclarationWizard, self).default_get(fields_list)
        if obligation:
            start = obligation.period_start
            quarterly = (obligation.period_end - obligation.period_start).days > 45
            res.update({
                'annee': str(start.year),
                'regime': '2' if quarterly else '1',
                'periode_mois': str(start.month),
                'periode_trimestre': str((start.month - 1) // 3 + 1),
            })
        return res

    def action_generer(self):
        res = super().action_generer()
        obligation = self._cabinet_obligation()
        if obligation and self.declaration_id:
            self.declaration_id.cabinet_obligation_id = obligation.id
            obligation.ras_declaration_ids = [(4, self.declaration_id.id)]
            if self.declaration_id.fichier:
                obligation._attach_declaration_file(self.declaration_id.nom_fichier or 'RAS.zip',
                                                    self.declaration_id.with_context(bin_size=False).fichier.content,
                                                    mimetype='application/zip')
        return res
