# -*- coding: utf-8 -*-
"""Port du test 18.0 : correspondance DGI des tableaux 11 (T04) et 32 (T05) et
liasse d'un exercice en perte. Les tests du lecteur de tableur et de la
migration du gabarit Enterprise ont disparu avec le tableur ; la place est
prise par la vérification que chaque cellule déclarée correspond à un KPI
mis_builder (ou à une cellule vide connue du gabarit d'origine)."""
from datetime import date
from xml.etree import ElementTree as ET

from odoo.tests import TransactionCase, tagged

from odoo.addons.balance_doosys.cgnc_rubriques import TABLEAU_DGI_TO_CODE

from ..models.mapping_dgi import MappingDGI
from ..models.xml_generator import XmlGenerator

# Exercice sans autre écriture, pour isoler les soldes du test.
TEST_YEAR = 2093

# Cellules déclarées à la DGI sans formule dans le gabarit 18.0 (valeur 0.00).
CELLULES_VIDES = {
    2: {"D30", "D31", "D49"},                     # Bilan actif : écarts de conversion sans amortissement
    1: {"C10", "C11", "D10", "D11"},              # Bilan passif : capital appelé / dont versé
    6: {"D28", "E28", "D41", "E41", "D42", "E42", "D67", "E67", "D68", "E68", "D70", "E70",
        "D72", "E72", "D73", "E73", "D74", "E74"},  # CPC : lignes de résultat, colonnes D/E vides
    11: set(),
    32: set(),
}


@tagged("post_install", "-at_install")
class TestTableauxT04T05(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env["res.company"].create({
            "name": "Société IS Test", "country_id": cls.env.ref("base.ma").id})
        cls.env.user.write({"company_ids": [(4, cls.company.id)]})
        cls.env["account.chart.template"].try_loading("ma", company=cls.company, install_demo=False)
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=[cls.company.id]))
        cls.company = cls.company.with_env(cls.env)
        cls.company.partner_id.ma_if = "12345678"
        cls.cgnc = cls.env["balance.doosys.cgnc"]

    # ── Correspondance DGI ───────────────────────────────────────────────────

    def test_correspondance_complete(self):
        self.assertEqual(len(MappingDGI.T04), 144)
        self.assertEqual(len(MappingDGI.T05), 78)
        for mapping in (MappingDGI.T04, MappingDGI.T05):
            self.assertEqual(len(set(mapping.values())), len(mapping))
        for key in MappingDGI.T04:
            self.assertNotIn(int(key[1:]), (9, 10, 11))

    def test_cellules_declarees_calculables(self):
        """Chaque cellule DGI correspond à un KPI mis_builder, sauf les vides connues."""
        for tableau_id, mapping in ((2, MappingDGI.BilanActif), (1, MappingDGI.BilanPassif),
                                    (6, MappingDGI.Cpc), (11, MappingDGI.T04), (32, MappingDGI.T05)):
            code = TABLEAU_DGI_TO_CODE[tableau_id]
            for cell in mapping:
                computed = self.cgnc.cell_is_computed(code, cell)
                if cell in CELLULES_VIDES[tableau_id]:
                    self.assertFalse(computed, "%s!%s devrait être vide" % (code, cell))
                elif code == "t04" and cell[0] in "DEFGH":
                    self.assertFalse(computed, "%s!%s est une saisie à 0" % (code, cell))
                else:
                    self.assertTrue(computed, "%s!%s sans KPI" % (code, cell))

    # ── Déclaration XML ──────────────────────────────────────────────────────

    def _account(self, prefix):
        account = self.env["account.account"].with_company(self.company).search([
            ("company_ids", "in", self.company.id), ("code", "=like", prefix + "%")], order="code", limit=1)
        self.assertTrue(account, "compte %s absent du plan marocain" % prefix)
        return account

    def test_xml_contient_tableaux_11_32_exercice_en_perte(self):
        journal = self.env["account.journal"].search(
            [("type", "=", "general"), ("company_id", "=", self.company.id)], limit=1)
        produit = self._account("7111")
        charge = self._account("6171")
        banque = self._account("5141")
        dette = self._account("4432")
        move = self.env["account.move"].create({
            "journal_id": journal.id,
            "company_id": self.company.id,
            "date": date(TEST_YEAR, 6, 30),
            "line_ids": [
                (0, 0, {"account_id": banque.id, "debit": 1000.0, "credit": 0.0}),
                (0, 0, {"account_id": produit.id, "debit": 0.0, "credit": 1000.0}),
                (0, 0, {"account_id": charge.id, "debit": 3000.0, "credit": 0.0}),
                (0, 0, {"account_id": dette.id, "debit": 0.0, "credit": 3000.0}),
            ],
        })
        move.action_post()

        generator = XmlGenerator(self.env, self.company, date(TEST_YEAR, 1, 1), date(TEST_YEAR, 12, 31))
        generator._load_and_fill_tableaux()
        root = ET.fromstring(generator._generate_xml())

        self.assertEqual(root.findtext("./resultatFiscal/identifiantFiscal"), "12345678")
        blocs = root.findall("./groupeValeursTableau/ValeursTableau")
        self.assertEqual([b.findtext("./tableau/id") for b in blocs], ["2", "1", "6", "11", "32"])
        valeurs = {}
        for bloc in blocs:
            cellules = bloc.findall("./groupeValeurs/ValeurCellule")
            tableau_id = bloc.findtext("./tableau/id")
            if tableau_id == "11":
                self.assertEqual(len(cellules), 144)
            if tableau_id == "32":
                self.assertEqual(len(cellules), 78)
                valeurs = {c.findtext("./cellule/codeEdi"): c.findtext("./valeur") for c in cellules}
        self.assertEqual(valeurs["1308"], "1000.00")   # ventes de marchandises
        self.assertEqual(valeurs["1321"], "3000.00")   # charges de personnel
        self.assertEqual(valeurs["1332"], "-2000.00")  # résultat net
        self.assertEqual(valeurs["1373"], "0.00")      # bénéfice
        self.assertEqual(valeurs["1374"], "2000.00")   # perte
        self.assertEqual(generator.xml_filename, "liasse_IS_12345678_%d.xml" % TEST_YEAR)
