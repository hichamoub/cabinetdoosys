from datetime import date

from odoo.tests import tagged

from odoo.addons.ras_payment.tests.common import RasCommon


@tagged('post_install', '-at_install')
class TestFiscalRas(RasCommon):
    """Obligation RAS du cabinet → assistant RAS pré-rempli → ZIP attaché à l'obligation."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.sudo().write({'group_ids': [(4, cls.env.ref('doosys_cabinet.group_cabinet_chef').id)]})
        cls.dossier = cls.env['cabinet.dossier'].create({
            'name': "Client RAS", 'partner_id': cls.company.partner_id.id, 'regime': 'is', 'tva_periodicity': 'monthly',
            'date_start': date(2026, 1, 1), 'fy_last_month': '12', 'fy_last_day': 31, 'company_id': cls.company.id,
        })
        cls.company.sudo().cabinet_dossier_id = cls.dossier
        cls.obligation = cls.env['cabinet.obligation'].create({
            'dossier_id': cls.dossier.id, 'type_id': cls.env.ref('doosys_cabinet.obl_ras_mensuelle').id,
            'period_start': date(2026, 3, 1), 'period_end': date(2026, 3, 31), 'date_deadline': date(2026, 4, 30),
        })
        cls.facture = cls._creer_facture()
        cls._payer_avec_ras(cls.facture, date(2026, 3, 20))

    def test_ras_from_obligation(self):
        action = self.obligation.action_open_declaration()
        self.assertEqual(action['res_model'], 'ras.declaration.wizard')
        wizard = self.env['ras.declaration.wizard'].with_context(action['context']).create({})
        self.assertEqual(wizard.annee, '2026')
        self.assertEqual(wizard.regime, '1')
        self.assertEqual(wizard.periode_mois, '3')
        self.assertIn(self.facture, wizard.move_ids)
        self.assertEqual(wizard.nb_factures, 1)
        wizard.action_generer()
        self.assertEqual(wizard.etat, 'genere')
        declaration = wizard.declaration_id
        self.assertEqual(declaration.cabinet_obligation_id, self.obligation)
        self.assertEqual(self.obligation.ras_declaration_ids, declaration)
        self.assertEqual(self.obligation.state, 'in_progress')
        self.assertEqual(len(self.obligation.attachment_ids), 1)
        self.assertTrue(self.obligation.attachment_ids.name.endswith('.zip'))
