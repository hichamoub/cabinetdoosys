from odoo import api, models
from odoo.exceptions import UserError
from odoo.tools.translate import _


class DeclarationIsWizard(models.TransientModel):
    _inherit = 'declaration.is.wizard'

    def _cabinet_obligation(self):
        obl_id = self.env.context.get('cabinet_obligation_id')
        return self.env['cabinet.obligation'].browse(obl_id) if obl_id else self.env['cabinet.obligation']

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        obligation = self._cabinet_obligation()
        if not obligation:
            return res
        if not obligation.company_id:
            raise UserError(_("Le dossier %s n'a pas de société Odoo : la liasse ne peut pas être préparée ici.",
                              obligation.dossier_id.name))
        res.update({'company_id': obligation.company_id.id, 'date_debut_n': obligation.period_start,
                    'date_fin_n': obligation.period_end})
        return res

    @api.onchange('company_id')
    def _onchange_company_id(self):
        # L'onchange d'origine repose le dernier exercice clos ; depuis une obligation, l'exercice est celui de l'obligation.
        super()._onchange_company_id()
        obligation = self._cabinet_obligation()
        if obligation and obligation.company_id == self.company_id:
            self.date_debut_n = obligation.period_start
            self.date_fin_n = obligation.period_end

    def action_generer_declaration(self):
        action = super().action_generer_declaration()
        obligation = self._cabinet_obligation()
        if obligation:
            history = self.env['declaration.is.history'].search([
                ('company_id', '=', self.company_id.id), ('date_fin', '=', self.date_fin_n),
                ('cabinet_obligation_id', '=', False)], order='id desc', limit=1)
            if history:
                history.cabinet_obligation_id = obligation.id
                obligation.is_history_id = history.id
                if history.zip_attachment_id:
                    obligation._attach_declaration_file(history.zip_attachment_id.name,
                                                        history.zip_attachment_id.raw, mimetype='application/zip')
        return action
