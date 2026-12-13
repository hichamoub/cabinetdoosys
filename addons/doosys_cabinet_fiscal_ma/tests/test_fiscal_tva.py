from datetime import date

from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon


@tagged('post_install', '-at_install')
class TestFiscalTva(AccountTestInvoicingCommon):
    """Obligation TVA du cabinet → assistant SIMPL-TVA pré-rempli → ZIP attaché à l'obligation."""

    @classmethod
    @AccountTestInvoicingCommon.setup_country('ma')
    @AccountTestInvoicingCommon.setup_chart_template('ma')
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.sudo().write({'group_ids': [(4, cls.env.ref('doosys_cabinet.group_cabinet_chef').id)]})
        cls.company = cls.company_data['company']
        cls.company.partner_id.ma_if = '12345678'
        cls.tax_in_20 = cls.env['account.chart.template'].with_company(cls.company).ref('vat_in_20_146')
        cls.supplier = cls.env['res.partner'].create({
            'name': 'Fournisseur Alpha', 'is_company': True, 'ma_ice': '001234567000062', 'ma_if': '40112233',
            'country_id': cls.env.ref('base.ma').id,
        })
        cls.dossier = cls.env['cabinet.dossier'].create({
            'name': "Client Fiscal", 'partner_id': cls.company.partner_id.id, 'regime': 'is',
            'tva_periodicity': 'monthly', 'tva_regime': 'encaissement', 'date_start': date(2026, 1, 1),
            'fy_last_month': '12', 'fy_last_day': 31, 'company_id': cls.company.id,
        })
        cls.company.sudo().cabinet_dossier_id = cls.dossier
        cls.type_tva_m = cls.env.ref('doosys_cabinet.obl_tva_m')
        cls.obligation = cls.env['cabinet.obligation'].create({
            'dossier_id': cls.dossier.id, 'type_id': cls.type_tva_m.id,
            'period_start': date(2026, 3, 1), 'period_end': date(2026, 3, 31), 'date_deadline': date(2026, 4, 20),
        })
        cls.bill = cls._create_invoice(
            move_type='in_invoice', partner_id=cls.supplier, company_id=cls.company, invoice_date=date(2026, 3, 10),
            post=True, invoice_line_ids=[cls._prepare_invoice_line(name='Matériel', price_unit=1000.0, tax_ids=cls.tax_in_20)],
        )
        cls.env['account.payment.register'].with_context(active_model='account.move', active_ids=cls.bill.ids).create({
            'payment_date': date(2026, 3, 15), 'journal_id': cls.company_data['default_journal_bank'].id,
        })._create_payments()

    def test_type_points_to_wizard(self):
        self.assertEqual(self.type_tva_m.declaration_action_xmlid, 'declaration_tva.action_wizard_declaration_tva')
        action = self.obligation.action_open_declaration()
        self.assertEqual(action['res_model'], 'wizard.declaration.tva')
        self.assertEqual(action['context']['cabinet_obligation_id'], self.obligation.id)

    def test_wizard_prefilled_and_zip_attached(self):
        action = self.obligation.action_open_declaration()
        Wizard = self.env['wizard.declaration.tva'].with_company(self.company).with_context(action['context'])
        wizard = Wizard.create({})
        self.assertEqual(wizard.company_id, self.company)
        self.assertEqual(wizard.annee, 2026)
        self.assertEqual(wizard.regime, '1')
        self.assertEqual(wizard.periode_mensuelle, '3')
        self.assertEqual(wizard.tva_regime, 'encaissement')
        self.assertEqual(wizard.move_ids_context, self.bill)
        wizard.action_generer_declaration()
        self.assertEqual(wizard.state, 'preview')
        self.assertEqual(len(wizard.line_ids), 1)
        wizard.action_confirmer_et_generer()
        self.assertTrue(self.obligation.tva_declaration_id)
        self.assertEqual(self.obligation.tva_declaration_id.cabinet_obligation_id, self.obligation)
        self.assertEqual(self.obligation.tva_declaration_id.cabinet_dossier_id, self.dossier)
        self.assertEqual(self.obligation.state, 'in_progress')
        self.assertEqual(len(self.obligation.attachment_ids), 1)
        self.assertTrue(self.obligation.attachment_ids.name.endswith('.zip'))
        self.assertTrue(self.bill.tva_declared)
        # Rejouer : la facture déclarée n'est plus proposée
        wizard2 = Wizard.create({})
        self.assertFalse(wizard2.move_ids_context)

    def test_quarterly_obligation(self):
        obligation = self.env['cabinet.obligation'].create({
            'dossier_id': self.dossier.id, 'type_id': self.env.ref('doosys_cabinet.obl_tva_t').id,
            'period_start': date(2026, 4, 1), 'period_end': date(2026, 6, 30), 'date_deadline': date(2026, 7, 20),
        })
        wizard = self.env['wizard.declaration.tva'].with_company(self.company).with_context(
            obligation.action_open_declaration()['context']).create({})
        self.assertEqual(wizard.regime, '2')
        self.assertEqual(wizard.periode_trimestrielle, '2')
        self.assertFalse(wizard.periode_mensuelle)
