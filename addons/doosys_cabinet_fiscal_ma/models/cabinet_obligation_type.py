from odoo import api, models

DECLARATION_ACTIONS = {
    'TVA_M': 'declaration_tva.action_wizard_declaration_tva',
    'TVA_T': 'declaration_tva.action_wizard_declaration_tva',
    'RAS_M': 'ras_declaration.action_ras_declaration_wizard',
    'IS_LIASSE': 'declaration_is.action_declaration_is_wizard',
}


class CabinetObligationType(models.Model):
    _inherit = 'cabinet.obligation.type'

    @api.model
    def _fiscal_ma_link_declaration_actions(self):
        """Pose l'assistant de déclaration marocain sur les types d'obligation concernés (sans écraser un choix manuel
        vers une autre action existante)."""
        for obl_type in self.with_context(active_test=False).search([('code', 'in', list(DECLARATION_ACTIONS))]):
            xmlid = DECLARATION_ACTIONS[obl_type.code]
            current = obl_type.declaration_action_xmlid
            if current != xmlid and (not current or not self.env.ref(current, raise_if_not_found=False)):
                obl_type.declaration_action_xmlid = xmlid
        return True
