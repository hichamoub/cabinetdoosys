from odoo.tests import tagged

from odoo.addons.balance_doosys.tests.common import CgncCase


@tagged('post_install', '-at_install')
class TestFiscalIs(CgncCase):
    """Obligation IS_LIASSE du cabinet → assistant liasse IS pré-rempli → ZIP attaché à l'obligation."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.sudo().write({'group_ids': [(4, cls.env.ref('doosys_cabinet.group_cabinet_chef').id)]})
        cls.company.partner_id.ma_if = '40123456'
        cls.dossier = cls.env['cabinet.dossier'].create({
            'name': "Client IS", 'partner_id': cls.company.partner_id.id, 'regime': 'is', 'tva_periodicity': 'monthly',
            'date_start': cls.date_from, 'fy_last_month': '12', 'fy_last_day': 31, 'company_id': cls.company.id,
        })
        cls.company.sudo().cabinet_dossier_id = cls.dossier
        cls.obligation = cls.env['cabinet.obligation'].create({
            'dossier_id': cls.dossier.id, 'type_id': cls.env.ref('doosys_cabinet.obl_is_liasse').id,
            'period_start': cls.date_from, 'period_end': cls.date_to,
            'date_deadline': cls.date_to.replace(year=cls.date_to.year + 1, month=3, day=31),
        })

    def test_liasse_from_obligation(self):
        action = self.obligation.action_open_declaration()
        self.assertEqual(action['res_model'], 'declaration.is.wizard')
        wizard = self.env['declaration.is.wizard'].with_context(action['context']).create({})
        self.assertEqual(wizard.company_id, self.company)
        self.assertEqual((wizard.date_debut_n, wizard.date_fin_n), (self.date_from, self.date_to))
        self.assertEqual(wizard.identifiant_fiscal, '40123456')
        result = wizard.action_generer_declaration()
        self.assertEqual(result['type'], 'ir.actions.act_url')
        self.assertTrue(self.obligation.is_history_id)
        self.assertEqual(self.obligation.is_history_id.cabinet_obligation_id, self.obligation)
        self.assertEqual(self.obligation.is_history_id.cabinet_dossier_id, self.dossier)
        self.assertEqual(self.obligation.state, 'in_progress')
        self.assertEqual(len(self.obligation.attachment_ids), 1)
        self.assertTrue(self.obligation.attachment_ids.name.startswith('liasse_IS_'))
