import base64
import io
import os
import zipfile
from datetime import date

from lxml import etree

from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.ras_payment.tests.common import RasCommon


@tagged('post_install', '-at_install')
class TestRasDeclaration(RasCommon):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.facture = cls._creer_facture()
        cls.payments, _wizard = cls._payer_avec_ras(cls.facture, date(2026, 3, 20))

    # ------------------------------------------------------------------
    # Aides
    # ------------------------------------------------------------------
    def _assistant(self, factures, type_declaration='tva', **vals):
        return self.env['ras.declaration.wizard'].with_context(
            active_model='account.move', active_ids=factures.ids,
        ).create(dict({'type_declaration': type_declaration}, **vals))

    def _xml_de(self, declaration):
        """Contenu XML extrait du ZIP de la déclaration (racine lxml, octets)."""
        self.assertTrue(declaration.fichier)
        self.assertTrue(declaration.nom_fichier.endswith('.zip'))
        contenu_zip = declaration.fichier.content
        with zipfile.ZipFile(io.BytesIO(contenu_zip)) as archive:
            noms = archive.namelist()
            self.assertEqual(len(noms), 1)
            self.assertEqual(noms[0], declaration.nom_fichier[:-4] + '.xml')
            xml = archive.read(noms[0])
        racine = etree.fromstring(xml)  # lève si le XML est mal formé
        return racine, xml

    # ------------------------------------------------------------------
    # Tests
    # ------------------------------------------------------------------
    def test_01_valeurs_par_defaut(self):
        self.assertIn(self.facture.payment_state, ('paid', 'in_payment'))
        wizard = self._assistant(self.facture)
        # Période = mois du paiement (mars 2026), pas celui de la facture
        self.assertEqual(wizard.annee, '2026')
        self.assertEqual(wizard.periode_mois, '3')
        self.assertEqual(wizard.periode_trimestre, '1')
        self.assertEqual(wizard.periode, '3')
        self.assertEqual(wizard.move_ids, self.facture)
        self.assertEqual(wizard.nb_factures, 1)
        self.assertAlmostEqual(wizard.total_base, 10000.0)
        self.assertAlmostEqual(wizard.total_retenu, 1500.0)
        self.assertFalse(wizard.message)
        self.assertFalse(wizard.deja_declare)

    def test_02_facture_non_payee_ecartee(self):
        """Une facture non payée n'est pas déclarée (RAS due au paiement)."""
        impayee = self._creer_facture(ref="F-2026-010")
        wizard = self._assistant(self.facture | impayee)
        self.assertEqual(wizard.nb_factures, 1)
        self.assertIn("1 facture(s) écartée(s)", wizard.message)
        self.assertIn(impayee.name, wizard.message)

    def test_03_declaration_tva_xml(self):
        wizard = self._assistant(self.facture)
        wizard.action_generer()
        self.assertEqual(wizard.etat, 'genere')
        declaration = wizard.declaration_id
        self.assertTrue(declaration)
        self.assertEqual(declaration.name, "RAS TVA 2026-03")
        self.assertEqual(declaration.type_declaration, 'tva')
        self.assertEqual(declaration.company_id, self.company)
        self.assertEqual(declaration.periode_libelle, "Mars")
        self.assertEqual(declaration.move_ids, self.facture)
        self.assertEqual(declaration.nb_factures, 1)
        self.assertAlmostEqual(declaration.total_retenu, 1500.0)
        self.assertEqual(declaration.nom_fichier, "RAS_TVA_40123456_2026_03.zip")

        racine, xml = self._xml_de(declaration)
        self.assertEqual(racine.tag, 'VersementRetenueSources')
        self.assertEqual(racine.findtext('identifiantFiscal'), '40123456')
        self.assertEqual(racine.findtext('annee'), '2026')
        self.assertEqual(racine.findtext('periode'), '3')
        self.assertEqual(racine.findtext('regime'), '1')
        fournisseurs = racine.findall('fournisseurs/fournisseur')
        self.assertEqual(len(fournisseurs), 1)
        f = fournisseurs[0]
        self.assertEqual(f.findtext('ifuFournisseur'), '12345678')
        self.assertEqual(f.findtext('numFacture'), 'F-2026-001')
        self.assertEqual(f.findtext('datePaiement'), '2026-03-20')
        self.assertEqual(f.findtext('dateOperation'), '2026-03-10')
        self.assertEqual(f.findtext('refNatOpt'), '3')
        self.assertEqual(f.findtext('montantHT'), '10000.00')
        self.assertEqual(f.findtext('tauxTva'), '20')
        self.assertEqual(f.findtext('tauxRetenuSource'), '75')

        # Fichier d'exemple pour la documentation (chemin via RAS_XML_DUMP)
        chemin = os.environ.get('RAS_XML_DUMP')
        if chemin:
            with open(chemin, 'wb') as fichier:
                fichier.write(xml)

    def test_04_redeclaration(self):
        self._assistant(self.facture).action_generer()
        wizard = self._assistant(self.facture)
        self.assertTrue(wizard.deja_declare)
        self.assertIn(self.facture.name, wizard.message_deja_declare)
        self.assertIn("RAS TVA 2026-03", wizard.message_deja_declare)
        with self.assertRaises(UserError):
            wizard.action_generer()
        wizard.action_forcer_redeclaration()
        self.assertEqual(wizard.etat, 'genere')
        self.assertEqual(
            self.env['ras.declaration'].search_count([
                ('move_ids', 'in', self.facture.ids), ('type_declaration', '=', 'tva'),
            ]), 2)

    def test_05_controles(self):
        # IF de la société obligatoire
        self.company.partner_id.ma_if = False
        with self.assertRaises(UserError):
            self._assistant(self.facture).action_generer()
        self.company.partner_id.ma_if = '40123456'
        # IF du fournisseur obligatoire
        self.fournisseur.ma_if = False
        with self.assertRaises(UserError):
            self._assistant(self.facture).action_generer()
        self.fournisseur.ma_if = '12345678'
        # Aucune facture déclarable
        impayee = self._creer_facture(ref="F-2026-011")
        with self.assertRaises(UserError):
            self._assistant(impayee).action_generer()
        # RAS IS : régime mensuel imposé
        with self.assertRaises(UserError):
            self._assistant(self.facture, 'is', regime='2', periode_trimestre='1').action_generer()

    def test_06_declaration_is_xml(self):
        wizard = self._assistant(self.facture, 'is')
        self.assertEqual(wizard.regime, '1')
        self.assertAlmostEqual(wizard.total_retenu, 500.0)
        wizard.action_generer()
        declaration = wizard.declaration_id
        self.assertEqual(declaration.name, "RAS IS 2026-03")
        self.assertEqual(declaration.nom_fichier, "RAS_IS_40123456_2026_03.zip")
        racine, _xml = self._xml_de(declaration)
        self.assertEqual(racine.tag, 'EDI')
        self.assertEqual(racine.findtext('Entete/IdFiscal'), '40123456')
        self.assertEqual(racine.findtext('Entete/Reference'), '202603')
        self.assertEqual(racine.findtext('Declaration/RAS/CodeImpot'), 'IS')
        lignes = racine.findall('Declaration/RAS/LigneRAS')
        self.assertEqual(len(lignes), 1)
        ligne = lignes[0]
        self.assertEqual(ligne.findtext('NomBeneficiaire'), "Atlas Conseil SARL")
        self.assertEqual(ligne.findtext('IFBeneficiaire'), '12345678')
        self.assertEqual(ligne.findtext('ICEBeneficiaire'), '001561191000066')
        self.assertEqual(ligne.findtext('TypeBeneficiaire'), 'PM')
        self.assertEqual(ligne.findtext('BaseImposable'), '10000.00')
        self.assertEqual(ligne.findtext('TauxRetenue'), '5')
        self.assertEqual(ligne.findtext('MontantRetenue'), '500.00')
        self.assertEqual(ligne.findtext('DatePaiement'), '2026-03-20')
        self.assertEqual(racine.findtext('Declaration/RAS/TotalBaseImposable'), '10000.00')
        self.assertEqual(racine.findtext('Declaration/RAS/TotalMontantRetenue'), '500.00')

    def test_07_attestation(self):
        self._assistant(self.facture).action_generer()
        declaration = self.env['ras.declaration'].search([
            ('move_ids', 'in', self.facture.ids), ('type_declaration', '=', 'tva'),
        ], limit=1)
        # Données de l'attestation
        groupes = declaration.attestation_par_fournisseur()
        self.assertEqual(len(groupes), 1)
        self.assertEqual(groupes[0]['partner'], self.fournisseur)
        lignes = groupes[0]['lignes']
        self.assertEqual(len(lignes), 1)
        self.assertEqual(lignes[0]['mois_paiement'], '03/2026')
        self.assertAlmostEqual(lignes[0]['base_calcul'], 2000.0)   # TVA facturée
        self.assertAlmostEqual(lignes[0]['taux_ras'], 75.0)
        self.assertAlmostEqual(lignes[0]['montant_ras'], 1500.0)
        self.assertEqual(lignes[0]['operation'], self.categorie_conseil.name)
        self.assertEqual(declaration._titre_type_ras(), "de la TVA")
        self.assertEqual(declaration._date_en_lettres(date(2026, 4, 27)), "27 avril 2026")

        # Assistant : références du versement
        action = declaration.action_attestation()
        attestation = self.env[action['res_model']].with_context(action['context']).create({
            'date_reversement': date(2026, 4, 25),
            'reference_quittance': "Q-2026-0425-001",
        })
        rapport = attestation.action_generer()
        self.assertEqual(rapport['type'], 'ir.actions.report')
        self.assertEqual(rapport['report_name'], 'ras_declaration.report_ras_attestation')
        self.assertEqual(declaration.date_reversement, date(2026, 4, 25))
        self.assertEqual(declaration.reference_quittance, "Q-2026-0425-001")

        # Rendu du rapport : HTML (contenu) puis PDF (ne doit pas planter)
        Report = self.env['ir.actions.report']
        html = Report._render_qweb_html('ras_declaration.action_report_ras_attestation', declaration.ids)[0]
        texte = html.decode()
        self.assertIn("Attestation de retenue à la source au titre", texte)
        self.assertIn("de la TVA", texte)
        self.assertIn("40123456", texte)          # IF société
        self.assertIn("001234567000062", texte)   # ICE société
        self.assertIn("12345678", texte)          # IF fournisseur
        self.assertIn("001561191000066", texte)   # ICE fournisseur
        self.assertIn("Atlas Conseil SARL", texte)
        self.assertIn("Q-2026-0425-001", texte)
        self.assertIn("03/2026", texte)
        self.assertIn(">75</span>%", texte)
        # montant formaté dans la langue de l'utilisateur (en_US « 1,500.00 », fr_FR « 1 500,00 »)
        lang = self.env["res.lang"]._lang_get(self.env.user.lang or "en_US")
        normalize = lambda t: t.replace("\xa0", " ").replace("\u202f", " ")
        self.assertIn(normalize(lang.format("%.2f", 1500.0, grouping=True)), normalize(texte))
        self.assertEqual(texte.count("<!DOCTYPE html>"), 1)
        contenu, type_contenu = Report._render_qweb_pdf(
            'ras_declaration.action_report_ras_attestation', declaration.ids)
        self.assertTrue(contenu)
        self.assertIn(type_contenu, ('pdf', 'html'))

    def test_08_attestation_pdf_reel(self):
        """Rendu PDF effectif par wkhtmltopdf (hors mode test)."""
        self._assistant(self.facture).action_generer()
        declaration = self.env['ras.declaration'].search([
            ('move_ids', 'in', self.facture.ids), ('type_declaration', '=', 'tva'),
        ], limit=1)
        contenu, type_contenu = self.env['ir.actions.report'].with_context(
            force_report_rendering=True,
        )._render_qweb_pdf('ras_declaration.action_report_ras_attestation', declaration.ids)
        self.assertEqual(type_contenu, 'pdf')
        self.assertTrue(contenu.startswith(b'%PDF'))
