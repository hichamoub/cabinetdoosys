from odoo import api, models
from odoo.exceptions import UserError
from odoo.tools.translate import _


class WizardDeclarationTva(models.TransientModel):
    _inherit = 'wizard.declaration.tva'

    def _cabinet_obligation(self):
        obl_id = self.env.context.get('cabinet_obligation_id')
        return self.env['cabinet.obligation'].browse(obl_id) if obl_id else self.env['cabinet.obligation']

    def _moves_from_context(self):
        """Factures sélectionnées en liste (active_ids ne vaut que pour account.move : depuis une obligation,
        active_ids désigne l'obligation elle-même)."""
        if self.env.context.get('active_model') == 'account.move':
            return self.env.context.get('active_ids') or []
        return []

    @api.model
    def _obligation_moves(self, obligation):
        """Factures fournisseurs comptabilisées de la période, non encore déclarées."""
        return self.env['account.move'].search([
            ('company_id', '=', obligation.company_id.id), ('move_type', '=', 'in_invoice'), ('state', '=', 'posted'),
            ('invoice_date', '>=', obligation.period_start), ('invoice_date', '<=', obligation.period_end),
            ('tva_declared', '=', False),
        ])

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        obligation = self._cabinet_obligation()
        if not obligation:
            return res
        if not obligation.company_id:
            raise UserError(_("Le dossier %s n'a pas de société Odoo : la déclaration TVA ne peut pas être préparée ici.",
                              obligation.dossier_id.name))
        quarterly = obligation.type_id.code == 'TVA_T' or (obligation.period_end - obligation.period_start).days > 45
        start = obligation.period_start
        res.update({
            'company_id': obligation.company_id.id,
            'annee': start.year,
            'regime': '2' if quarterly else '1',
            'periode_mensuelle': False if quarterly else str(start.month),
            'periode_trimestrielle': str((start.month - 1) // 3 + 1) if quarterly else False,
        })
        if obligation.dossier_id.tva_regime:
            res['tva_regime'] = obligation.dossier_id.tva_regime
        if not self._moves_from_context():
            res['move_ids_context'] = [(6, 0, self._obligation_moves(obligation).ids)]
        return res

    @api.onchange('regime')
    def _onchange_regime(self):
        # L'onchange d'origine vide la période ; depuis une obligation, on la repose (le formulaire déclenche
        # l'onchange sur les valeurs par défaut).
        super()._onchange_regime()
        obligation = self._cabinet_obligation()
        if obligation and obligation.period_start:
            start = obligation.period_start
            if self.regime == '2':
                self.periode_trimestrielle = str((start.month - 1) // 3 + 1)
            else:
                self.periode_mensuelle = str(start.month)

    def action_generer_declaration(self):
        # Depuis une obligation, les factures viennent de la période (pas de la sélection de liste).
        obligation = self._cabinet_obligation()
        if obligation and not self._moves_from_context():
            moves = self.move_ids_context or self._obligation_moves(obligation)
            self = self.with_context(active_ids=moves.ids, active_model='account.move')
        return super(WizardDeclarationTva, self).action_generer_declaration()

    def action_confirmer_et_generer(self):
        action = super().action_confirmer_et_generer()
        obligation = self._cabinet_obligation()
        declaration_id = action.get('res_id') if isinstance(action, dict) else False
        if obligation and declaration_id:
            declaration = self.env['declaration.tva.edi'].browse(declaration_id)
            declaration.cabinet_obligation_id = obligation.id
            obligation.tva_declaration_id = declaration.id
            if declaration.xml_file:
                obligation._attach_declaration_file(declaration.xml_filename or 'TVA_EDI.zip',
                                                    declaration.with_context(bin_size=False).xml_file.content,
                                                    mimetype='application/zip')
        return action
