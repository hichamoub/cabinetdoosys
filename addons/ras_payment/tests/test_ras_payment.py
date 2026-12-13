from datetime import date

from odoo.exceptions import UserError
from odoo.tests import tagged

from .common import RasCommon


@tagged('post_install', '-at_install')
class TestRasPayment(RasCommon):

    def test_01_taxes_et_comptes_par_defaut(self):
        """Le chargement du plan l10n_ma crée les taxes RAS de la société
        et leurs comptes « État - RAS … à reverser »."""
        self.assertTrue(self.ras_tva_75_20)
        self.assertTrue(self.ras_tva_100_20)
        self.assertTrue(self.ras_is_5)
        self.assertTrue(self.ras_ir_10)
        self.assertTrue(self.ras_export_10)
        self.assertAlmostEqual(self.ras_tva_75_20.amount, -15.0)
        self.assertAlmostEqual(self.ras_tva_100_20.amount, -20.0)
        # 4 taux de TVA (20, 14, 10, 7) x 2 taux légaux + IS + IR + export
        taxes = self.env['account.tax'].search([
            ('company_id', '=', self.company.id),
            ('ras_is_retenue_source', '=', True),
        ])
        self.assertGreaterEqual(len(taxes), 11)
        self.assertEqual(
            self.ras_tva_75_20._ras_compte().with_company(self.company).code, '445820')
        self.assertEqual(
            self.ras_is_5._ras_compte().with_company(self.company).code, '445830')
        self.assertEqual(
            self.ras_ir_10._ras_compte().with_company(self.company).code, '445840')
        self.assertEqual(
            self.ras_export_10._ras_compte().with_company(self.company).code, '445850')
        self.assertEqual(self.ras_is_5.tax_group_id.name, "Retenue à la source")
        # Idempotent
        self.assertFalse(self.env['account.tax']._ras_create_default_taxes(self.company))

    def test_02_assistant_preselection(self):
        """Fournisseur personne morale avec ARF valide : RAS TVA 75 % et
        RAS IS 5 % présélectionnées, pas de RAS IR."""
        facture = self._creer_facture()
        self.assertAlmostEqual(facture.amount_total, 12000.0)
        register = self._ouvrir_paiement(facture)
        self.assertEqual(register.ras_move_id, facture)
        wizard = self._assistant_ras(register)
        self.assertEqual(wizard.move_id, facture)
        self.assertEqual(wizard.register_id, register)
        self.assertFalse(wizard.partner_non_resident)
        self.assertEqual(wizard.ras_tva_id, self.ras_tva_75_20)
        self.assertEqual(wizard.ras_is_id, self.ras_is_5)
        self.assertFalse(wizard.ras_ir_id)
        self.assertEqual(len(wizard.line_ids), 1)
        ligne = wizard.line_ids
        self.assertTrue(ligne.ras_tva_applicable)
        self.assertTrue(ligne.ras_is_applicable)
        self.assertTrue(ligne.ras_is)
        self.assertFalse(ligne.ras_ir_applicable)
        self.assertEqual(ligne.tva_reference_id, self.tva20)
        # RAS TVA = 75 % de la TVA (2 000) ; RAS IS = 5 % du HT (10 000)
        self.assertAlmostEqual(wizard.montant_ras_tva, 1500.0)
        self.assertAlmostEqual(wizard.montant_ras_is, 500.0)
        self.assertAlmostEqual(wizard.montant_ras_ir, 0.0)
        self.assertAlmostEqual(wizard.montant_ras, 2000.0)

    def test_03_paiement_avec_retenue(self):
        """Le paiement est réduit de la RAS, qui est comptabilisée sur les
        comptes 4458xx, et la facture est soldée."""
        facture = self._creer_facture()
        register = self._ouvrir_paiement(facture)
        wizard = self._assistant_ras(register)
        wizard.action_enregistrer()

        # Montants RAS reportés sur la facture
        self.assertAlmostEqual(facture.ras_amount_tva, 1500.0)
        self.assertAlmostEqual(facture.ras_amount_is, 500.0)
        self.assertAlmostEqual(facture.ras_amount, 2000.0)
        self.assertAlmostEqual(facture.invoice_line_ids.ras_amount, 2000.0)

        # Fenêtre « Payer » : net à verser et détail de la retenue
        self.assertAlmostEqual(register.amount, 10000.0)
        self.assertAlmostEqual(register.ras_montant, 2000.0)
        self.assertEqual(register.payment_difference_handling, 'reconcile')
        self.assertAlmostEqual(register.payment_difference, 2000.0)
        self.assertEqual(len(register.ras_ligne_ids), 2)
        self.assertEqual(
            set(register.ras_ligne_ids.mapped('tax_id').ids),
            {self.ras_tva_75_20.id, self.ras_is_5.id},
        )

        payments = register._create_payments()
        self.assertEqual(len(payments), 1)
        self.assertAlmostEqual(payments.amount, 10000.0)
        self.assertNotEqual(payments.state, 'draft')
        move = payments.move_id
        self.assertTrue(move)
        ras_tva = self._lignes_compte(move, '445820')
        ras_is = self._lignes_compte(move, '445830')
        self.assertAlmostEqual(sum(ras_tva.mapped('credit')) - sum(ras_tva.mapped('debit')), 1500.0)
        self.assertAlmostEqual(sum(ras_is.mapped('credit')) - sum(ras_is.mapped('debit')), 500.0)
        self.assertEqual(ras_tva.partner_id, self.fournisseur)
        # Le fournisseur est débité du total TTC : net payé + retenue
        payable = move.line_ids.filtered(lambda l: l.account_id.account_type == 'liability_payable')
        self.assertAlmostEqual(sum(payable.mapped('debit')), 12000.0)

        self.assertIn(facture.payment_state, ('paid', 'in_payment'))
        self.assertAlmostEqual(facture.amount_residual, 0.0)
        self.assertAlmostEqual(facture._ras_comptabilisee('tva'), 1500.0)
        self.assertAlmostEqual(facture._ras_comptabilisee('is'), 500.0)
        self.assertAlmostEqual(facture._ras_comptabilisee('ir'), 0.0)

    def test_04_montant_modifie_apres_calcul(self):
        """Modifier le montant après le calcul de la RAS bloque la création
        du paiement."""
        facture = self._creer_facture()
        register = self._ouvrir_paiement(facture)
        self._assistant_ras(register).action_enregistrer()
        register.amount = 11000.0
        with self.assertRaises(UserError):
            register._create_payments()

    def test_05_seuil_tva(self):
        """Sous le seuil TTC (5 000) : pas de RAS TVA, la RAS IS reste due."""
        facture = self._creer_facture(montant_ht=3000.0, ref="F-2026-002")
        wizard = self._assistant_ras(self._ouvrir_paiement(facture))
        self.assertFalse(wizard.line_ids.ras_tva_applicable)
        self.assertFalse(wizard.ras_tva_id)
        self.assertIn("Facture de moins de", wizard.warning_message)
        self.assertAlmostEqual(wizard.montant_ras_tva, 0.0)
        self.assertAlmostEqual(wizard.montant_ras_is, 150.0)

    def test_06_sans_arf_taux_100(self):
        """Fournisseur sans attestation de régularité fiscale : RAS TVA 100 %."""
        self.fournisseur.ras_date_delivrance_attestation = False
        self.assertFalse(self.fournisseur.ras_attestation_fiscale)
        facture = self._creer_facture(ref="F-2026-003")
        wizard = self._assistant_ras(self._ouvrir_paiement(facture))
        self.assertEqual(wizard.ras_tva_id, self.ras_tva_100_20)
        self.assertAlmostEqual(wizard.montant_ras_tva, 2000.0)

    def test_07_personne_physique_ras_ir(self):
        """Personne physique au RNR : RAS IR 10 % sur le HT, pas de RAS IS."""
        facture = self._creer_facture(partner=self.fournisseur_pp, ref="F-2026-004")
        wizard = self._assistant_ras(self._ouvrir_paiement(facture))
        self.assertEqual(wizard.ras_ir_id, self.ras_ir_10)
        self.assertFalse(wizard.ras_is_id)
        # Sans ARF : RAS TVA 100 %
        self.assertEqual(wizard.ras_tva_id, self.ras_tva_100_20)
        self.assertAlmostEqual(wizard.montant_ras_ir, 1000.0)
        self.assertAlmostEqual(wizard.montant_ras_is, 0.0)
        self.assertAlmostEqual(wizard.montant_ras_tva, 2000.0)
        payments, _wizard = self._payer_avec_ras(facture)
        self.assertAlmostEqual(payments.amount, 9000.0)
        ras_ir = self._lignes_compte(payments.move_id, '445840')
        self.assertAlmostEqual(sum(ras_ir.mapped('credit')), 1000.0)
        self.assertAlmostEqual(facture._ras_comptabilisee('ir'), 1000.0)

    def test_08_non_resident(self):
        """Fournisseur non-résident : RAS Non-résident seule (10 % de droit
        commun, ou taux conventionnel avec attestation de résidence)."""
        france = self.env.ref('base.fr')
        france.write({'ras_convention_fiscale': True, 'ras_taux_conventionnel': 5.0})
        # La fiche pays a créé la taxe conventionnelle pour la société
        tax_5 = self.env['account.tax'].search([
            ('company_id', '=', self.company.id),
            ('ras_type', '=', 'export'), ('ras_taux_legal', '=', 5.0),
        ])
        self.assertEqual(len(tax_5), 1)
        fournisseur_fr = self.env['res.partner'].create({
            'name': "Paris Software SAS",
            'is_company': True,
            'country_id': france.id,
            'ma_if': '99999999',
            'ras_type_fournisseur': 'societe',
        })
        self.assertEqual(fournisseur_fr.ras_residence_fiscale, 'non_resident')
        facture = self._creer_facture(partner=fournisseur_fr, ref="F-2026-005")
        wizard = self._assistant_ras(self._ouvrir_paiement(facture))
        self.assertTrue(wizard.partner_non_resident)
        # Pas d'attestation de résidence : droit commun 10 %
        self.assertEqual(wizard.ras_export_id, self.ras_export_10)
        self.assertFalse(wizard.ras_tva_id)
        self.assertAlmostEqual(wizard.montant_ras_export, 1000.0)
        self.assertAlmostEqual(wizard.montant_ras_tva, 0.0)
        # Avec attestation de résidence valide : taux conventionnel
        fournisseur_fr.ras_date_delivrance_attestation_residence = date.today()
        wizard2 = self._assistant_ras(self._ouvrir_paiement(facture))
        self.assertEqual(wizard2.ras_export_id, tax_5)
        self.assertAlmostEqual(wizard2.montant_ras_export, 500.0)
        payments, _w = self._payer_avec_ras(facture)
        self.assertAlmostEqual(payments.amount, 11500.0)
        ras_exp = self._lignes_compte(payments.move_id, '445850')
        self.assertAlmostEqual(sum(ras_exp.mapped('credit')), 500.0)

    def test_09_categorie_produit_propagation(self):
        """La catégorie d'article propage ses réglages RAS aux articles."""
        categ = self.env['product.category'].create({'name': "Honoraires"})
        produit = self.env['product.product'].create({
            'name': "Audit", 'type': 'service', 'categ_id': categ.id,
        })
        categ.write({
            'ras_categorie': 'soumis',
            'ras_categorie_remuneration_id': self.env.ref(
                'ras_configuration_fiches.categ_remun_commissaires_comptes').id,
        })
        self.assertEqual(produit.ras_categorie, 'soumis')
        self.assertEqual(produit.ras_categorie_remuneration_id, categ.ras_categorie_remuneration_id)
        self.assertTrue(produit.ras_soumis_tva and produit.ras_soumis_is)
        # Catégorie de rémunération « LLD » : RAS TVA seule
        categ.ras_categorie_remuneration_id = self.env.ref('ras_configuration_fiches.categ_remun_lld')
        self.assertTrue(produit.ras_soumis_tva)
        self.assertFalse(produit.ras_soumis_is)

    def test_10_cron_attestations(self):
        """La tâche planifiée invalide les attestations échues."""
        self.fournisseur.ras_date_delivrance_attestation = date(2020, 1, 1)
        self.assertEqual(self.fournisseur.ras_attestation_fiscale, 'non_valide')
        self.fournisseur.ras_date_delivrance_attestation = date.today()
        self.assertEqual(self.fournisseur.ras_attestation_fiscale, 'valide')
        self.env['res.partner']._cron_ras_maj_statut_attestations()
        self.assertEqual(self.fournisseur.ras_attestation_fiscale, 'valide')
