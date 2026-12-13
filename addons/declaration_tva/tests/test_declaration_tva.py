"""Tests du relevé de déduction TVA (SIMPL-TVA) sur une société au plan comptable marocain (l10n_ma)."""
import base64
import io
import zipfile

from lxml import etree

from odoo import Command, fields
from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.account.tests.common import AccountTestInvoicingCommon

IF_SOCIETE = '12345678'
ICE_A, IF_A = '001234567000062', '40112233'
ICE_B, IF_B = '002345678000031', '40998877'


@tagged('post_install', '-at_install')
class TestDeclarationTva(AccountTestInvoicingCommon):
    _test_user_groups = None  # les tests tournent en admin (pas de rejeu sous un utilisateur limité)

    @classmethod
    @AccountTestInvoicingCommon.setup_country('ma')
    @AccountTestInvoicingCommon.setup_chart_template('ma')
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.company_data['company']
        cls.company.partner_id.ma_if = IF_SOCIETE
        ChartTemplate = cls.env['account.chart.template'].with_company(cls.company)
        # taxes du plan marocain (CGNC) : achats 20 % (146), achats 10 % (150), ventes 20 % (80), ventes 10 % (118)
        cls.tax_in_20 = ChartTemplate.ref('vat_in_20_146')
        cls.tax_in_10 = ChartTemplate.ref('vat_in_10_150')
        cls.tax_out_20 = ChartTemplate.ref('vat_out_20_80')
        cls.tax_out_10 = ChartTemplate.ref('vat_out_10_118')
        # l10n_ma n'a pas de taxe d'achat à 0 % : taxe « exonéré » créée pour le test
        cls.tax_in_exo = cls.env['account.tax'].create({
            'name': 'Achats exonérés 0%',
            'amount': 0.0,
            'amount_type': 'percent',
            'type_tax_use': 'purchase',
            'company_id': cls.company.id,
        })
        cls.supplier_a = cls.env['res.partner'].create({
            'name': 'Fournisseur Alpha', 'is_company': True, 'ma_ice': ICE_A, 'ma_if': IF_A,
            'country_id': cls.env.ref('base.ma').id,
        })
        cls.supplier_b = cls.env['res.partner'].create({
            'name': 'Fournisseur Bêta', 'is_company': True, 'ma_ice': ICE_B, 'ma_if': IF_B,
            'country_id': cls.env.ref('base.ma').id,
        })
        cls.customer = cls.env['res.partner'].create({'name': 'Client Gamma', 'is_company': True})
        cls.bank_journal = cls.company_data['default_journal_bank']
        cls.cash_journal = cls.company_data['default_journal_cash']

    # ------------------------------------------------------------------ aides
    def _invoice(self, move_type, partner, date, amount, tax, label='Prestation'):
        return self._create_invoice(
            move_type=move_type, partner_id=partner, company_id=self.company,
            invoice_date=date, post=True,
            invoice_line_ids=[self._prepare_invoice_line(name=label, price_unit=amount, tax_ids=tax)],
        )

    def _pay(self, invoice, journal, date):
        """Paiement enregistré depuis la facture (assistant standard), lettré avec celle-ci."""
        return self.env['account.payment.register'].with_context(
            active_model='account.move', active_ids=invoice.ids,
        ).create({'payment_date': date, 'journal_id': journal.id})._create_payments()

    def _wizard(self, moves, **vals):
        Wizard = self.env['wizard.declaration.tva'].with_company(self.company).with_context(
            active_model='account.move', active_ids=moves.ids,
        )
        values = {'company_id': self.company.id, 'annee': 2026, 'prorata': 100.0}
        values.update(vals)
        return Wizard.create(values)

    def _create_supplier_invoices(self):
        inv_20 = self._invoice('in_invoice', self.supplier_a, '2026-03-05', 1000.0, self.tax_in_20, 'Matériel')
        inv_10 = self._invoice('in_invoice', self.supplier_b, '2026-03-12', 500.0, self.tax_in_10, 'Hébergement')
        inv_exo = self._invoice('in_invoice', self.supplier_a, '2026-03-20', 300.0, self.tax_in_exo, 'Exonéré')
        return inv_20, inv_10, inv_exo

    @staticmethod
    def _xml_from_declaration(declaration):
        """Dézippe le fichier produit et retourne (nom du XML, arbre lxml)."""
        content = declaration.xml_file.content  # Odoo 20 : BinaryValue → .content = octets bruts
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            names = zf.namelist()
            xml_bytes = zf.read(names[0])
        return names[0], etree.fromstring(xml_bytes)

    # ------------------------------------------------------------------ tests
    def test_01_releve_deduction_encaissement(self):
        inv_20, inv_10, inv_exo = self._create_supplier_invoices()
        # TVA collectée (factures clients) : hors du relevé de déduction, mais bien posée en comptabilité
        out_20 = self._invoice('out_invoice', self.customer, '2026-03-08', 2000.0, self.tax_out_20)
        out_10 = self._invoice('out_invoice', self.customer, '2026-03-09', 1000.0, self.tax_out_10)
        self.assertAlmostEqual(out_20.amount_tax + out_10.amount_tax, 500.0, 2, "TVA collectée attendue 400 + 100")

        payment_bank = self._pay(inv_20, self.bank_journal, '2026-03-15')
        payment_cash = self._pay(inv_10, self.cash_journal, '2026-03-18')
        self.assertEqual(inv_20.payment_state, 'paid')
        self.assertIn(payment_bank, inv_20._get_reconciled_payments())

        all_moves = inv_20 | inv_10 | inv_exo | out_20 | out_10
        wizard = self._wizard(all_moves, regime='1', periode_mensuelle='3')
        self.assertEqual(wizard.tva_regime, 'encaissement', "sans dossier cabinet : régime par défaut")
        wizard.action_generer_declaration()

        self.assertEqual(wizard.state, 'preview')
        self.assertEqual(len(wizard.line_ids), 3, "seules les factures fournisseurs validées")
        self.assertEqual(wizard.move_ids_context, inv_20 | inv_10 | inv_exo)
        lines = {l.move_id: l for l in wizard.line_ids}
        self.assertEqual(sorted(wizard.line_ids.mapped('ord')), [1, 2, 3])

        l20 = lines[inv_20]
        self.assertEqual((l20.mht, l20.tva, l20.ttc, l20.tx), (1000.0, 200.0, 1200.0, 20.0))
        self.assertEqual((l20.partner_if, l20.partner_ice, l20.partner_nom), (IF_A, ICE_A, 'Fournisseur Alpha'))
        self.assertEqual(l20.mp_id, '4', "journal banque + méthode manuelle → virement")
        self.assertEqual(l20.dpai, fields.Date.from_string('2026-03-15'))
        self.assertEqual(l20.dfac, fields.Date.from_string('2026-03-05'))
        self.assertEqual(l20.des, 'Matériel')

        l10 = lines[inv_10]
        self.assertEqual((l10.mht, l10.tva, l10.ttc, l10.tx), (500.0, 50.0, 550.0, 10.0))
        self.assertEqual((l10.partner_if, l10.partner_ice), (IF_B, ICE_B))
        self.assertEqual(l10.mp_id, '1', "journal espèces → espèces")
        self.assertEqual(l10.dpai, payment_cash.date)

        lexo = lines[inv_exo]
        self.assertEqual((lexo.mht, lexo.tva, lexo.ttc, lexo.tx), (300.0, 0.0, 300.0, 0.0))
        self.assertEqual(lexo.mp_id, '7', "non payée → autres")
        self.assertEqual(lexo.dpai, lexo.dfac, "non payée : la date de paiement retombe sur la date de facture")

        self.assertAlmostEqual(sum(wizard.line_ids.mapped('tva')), 250.0, 2, "TVA déductible = 200 + 50 + 0")
        self.assertAlmostEqual(sum(wizard.line_ids.mapped('mht')), 1800.0, 2)
        self.assertFalse(wizard.has_already_declared)

        action = wizard.action_confirmer_et_generer()
        declaration = self.env['declaration.tva.edi'].browse(action['res_id'])
        self.assertEqual(declaration.state, 'done')
        self.assertEqual((declaration.annee, declaration.regime, declaration.periode, declaration.tva_regime),
                         (2026, '1', '3', 'encaissement'))
        self.assertEqual(declaration.nb_factures, 3)
        self.assertTrue(declaration.name.startswith('TVA/EDI/'))
        self.assertEqual(declaration.xml_filename, 'TVA_EDI_2026_Mars_%s.zip' % IF_SOCIETE)

        xml_name, root = self._xml_from_declaration(declaration)
        self.assertEqual(xml_name, 'TVA_EDI_2026_Mars_%s.xml' % IF_SOCIETE)
        self.assertEqual(root.tag, 'DeclarationReleveDeduction')
        self.assertEqual(root.findtext('identifiantFiscal'), IF_SOCIETE)
        self.assertEqual(root.findtext('annee'), '2026')
        self.assertEqual(root.findtext('periode'), '3')
        self.assertEqual(root.findtext('regime'), '1')
        rds = root.findall('releveDeductions/rd')
        self.assertEqual(len(rds), 3)
        self.assertEqual([rd.findtext('ord') for rd in rds], ['1', '2', '3'])
        self.assertEqual(sorted(rd.findtext('refF/ice') for rd in rds), sorted([ICE_A, ICE_B, ICE_A]))
        self.assertEqual(sorted(rd.findtext('refF/if') for rd in rds), sorted([IF_A, IF_B, IF_A]))
        self.assertAlmostEqual(sum(float(rd.findtext('tva')) for rd in rds), 250.0, 2)
        rd_20 = next(rd for rd in rds if rd.findtext('num') == inv_20.name)
        self.assertEqual(rd_20.findtext('mht'), '1000.00')
        self.assertEqual(rd_20.findtext('tva'), '200.00')
        self.assertEqual(rd_20.findtext('ttc'), '1200.00')
        self.assertEqual(rd_20.findtext('tx'), '20.00')
        self.assertEqual(rd_20.findtext('prorata'), '100')
        self.assertEqual(rd_20.findtext('mp/id'), '4')
        self.assertEqual(rd_20.findtext('dpai'), '2026-03-15')
        self.assertEqual(rd_20.findtext('dfac'), '2026-03-05')

        # marquage des factures
        for inv in (inv_20, inv_10, inv_exo):
            self.assertTrue(inv.tva_declared)
            self.assertEqual(inv.tva_declaration_id, declaration)
            self.assertEqual(inv.tva_declaration_period, '2026-Mars')
            self.assertEqual(inv.tva_declaration_date, fields.Date.today())
        self.assertFalse(out_20.tva_declared)
        # informations paiement affichées sur la facture
        self.assertEqual(inv_20.payment_mode_display, 'Virement')
        self.assertEqual(inv_20.payment_date_display, fields.Date.from_string('2026-03-15'))
        self.assertEqual(inv_exo.payment_mode_display, '')

    def test_02_redeclaration_garde_fou(self):
        inv_20, inv_10, _inv_exo = self._create_supplier_invoices()
        first = self._wizard(inv_20, regime='1', periode_mensuelle='3')
        first.action_generer_declaration()
        first.action_confirmer_et_generer()
        self.assertTrue(inv_20.tva_declared)

        second = self._wizard(inv_20 | inv_10, regime='1', periode_mensuelle='4')
        with self.assertRaises(UserError, msg="facture déjà déclarée sans forçage"):
            second.action_generer_declaration()

        third = self._wizard(inv_20 | inv_10, regime='1', periode_mensuelle='4', forcer_redeclaration=True)
        third.action_generer_declaration()
        self.assertTrue(third.has_already_declared)
        self.assertEqual(third.line_ids.filtered('already_declared').move_id, inv_20)
        third.action_retour_params()
        self.assertEqual(third.state, 'params')
        self.assertFalse(third.line_ids)

    def test_03_validations(self):
        inv_20, _inv_10, _inv_exo = self._create_supplier_invoices()
        out = self._invoice('out_invoice', self.customer, '2026-03-08', 2000.0, self.tax_out_20)
        # pas de période
        with self.assertRaises(UserError):
            self._wizard(inv_20, regime='1').action_generer_declaration()
        # que des factures clients
        with self.assertRaises(UserError):
            self._wizard(out, regime='1', periode_mensuelle='3').action_generer_declaration()
        # IF société manquant
        self.company.partner_id.ma_if = False
        with self.assertRaises(UserError):
            self._wizard(inv_20, regime='1', periode_mensuelle='3').action_generer_declaration()
        self.company.partner_id.ma_if = IF_SOCIETE

    def test_04_dossier_cabinet_defaults_regime_debit_trimestriel(self):
        """Société rattachée à un dossier cabinet : périodicité trimestrielle et régime débit par défaut."""
        if 'cabinet.dossier' not in self.env:
            self.skipTest("doosys_cabinet non installé : pas de dossier cabinet (défauts régime/périodicité non testables)")
        dossier = self.env['cabinet.dossier'].sudo().create({  # le test n'est pas dans les groupes cabinet
            'name': 'Dossier test TVA',
            'partner_id': self.company.partner_id.id,
            'company_id': self.company.id,
            'cabinet_company_id': self.company.id,
            'tva_periodicity': 'quarterly',
            'tva_regime': 'debit',
        })
        self.assertEqual(self.company.cabinet_dossier_id, dossier)

        Wizard = self.env['wizard.declaration.tva'].with_company(self.company)
        defaults = Wizard.default_get(['company_id', 'regime', 'tva_regime'])
        self.assertEqual(defaults['company_id'], self.company.id)
        self.assertEqual(defaults['regime'], '2')
        self.assertEqual(defaults['tva_regime'], 'debit')
        # un défaut explicite du contexte garde la priorité
        self.assertEqual(Wizard.with_context(default_regime='1').default_get(['regime'])['regime'], '1')
        # onchange société : une autre société sans dossier ne change rien, retour à la nôtre réapplique le dossier
        wizard = Wizard.new({'company_id': self.company.id})
        wizard._onchange_company_id()
        self.assertEqual((wizard.regime, wizard.tva_regime), ('2', 'debit'))

        inv_20, inv_10, inv_exo = self._create_supplier_invoices()
        self._pay(inv_20, self.bank_journal, '2026-04-02')
        moves = inv_20 | inv_10 | inv_exo
        wizard = self._wizard(moves, periode_trimestrielle='1')
        self.assertEqual((wizard.regime, wizard.tva_regime), ('2', 'debit'))
        wizard.action_generer_declaration()
        self.assertEqual(len(wizard.line_ids), 3)
        action = wizard.action_confirmer_et_generer()
        declaration = self.env['declaration.tva.edi'].browse(action['res_id'])
        self.assertEqual((declaration.regime, declaration.periode, declaration.tva_regime), ('2', '1', 'debit'))
        self.assertEqual(declaration.xml_filename, 'TVA_EDI_2026_T1_Janvier_-_Mars_%s.zip' % IF_SOCIETE)
        _name, root = self._xml_from_declaration(declaration)
        self.assertEqual(root.findtext('regime'), '2')
        self.assertEqual(root.findtext('periode'), '1')
        self.assertEqual(len(root.findall('releveDeductions/rd')), 3)
        self.assertEqual(moves.mapped('tva_declaration_period'), ['2026-T1 (Janvier - Mars)'] * 3)

    def test_05_prorata(self):
        inv_20, _inv_10, _inv_exo = self._create_supplier_invoices()
        wizard = self._wizard(inv_20, regime='1', periode_mensuelle='3', prorata=70.0)
        wizard.action_generer_declaration()
        self.assertEqual(wizard.line_ids.prorata, 70.0)
        action = wizard.action_confirmer_et_generer()
        declaration = self.env['declaration.tva.edi'].browse(action['res_id'])
        self.assertEqual(declaration.prorata, 70.0)
        _name, root = self._xml_from_declaration(declaration)
        self.assertEqual(root.find('releveDeductions/rd').findtext('prorata'), '70')
