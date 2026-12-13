# -*- coding: utf-8 -*-
"""Liasse complète d'une société marocaine (plan l10n_ma, écritures de
démonstration Balance Doosys) : XML bien formé, IF, montants connus."""
import io
import zipfile

from lxml import etree

from odoo.tests import tagged

from odoo.addons.balance_doosys import cgnc_rubriques as cgnc
from odoo.addons.balance_doosys.tests.common import YEAR_N, CgncCase

from ..models.mapping_dgi import MappingDGI
from ..models.xml_generator import XmlGenerator


@tagged("post_install", "-at_install")
class TestLiasseMA(CgncCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company.partner_id.ma_if = "40123456"

    def _valeurs(self, root, tableau_id):
        bloc = root.xpath("./groupeValeursTableau/ValeursTableau[tableau/id='%d']" % tableau_id)
        self.assertEqual(len(bloc), 1)
        return {int(c.findtext("./cellule/codeEdi")): float(c.findtext("./valeur"))
                for c in bloc[0].findall("./groupeValeurs/ValeurCellule")}

    def test_liasse_complete(self):
        gen = XmlGenerator(self.env, self.company, self.date_from, self.date_to)
        zip_bytes = gen.build()
        with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
            self.assertEqual(zf.namelist(), ["liasse_IS_40123456_%d.xml" % YEAR_N])
            xml_bytes = zf.read(zf.namelist()[0])
        root = etree.fromstring(xml_bytes)   # lxml : bien formé
        self.assertEqual(root.tag, "Liasse")
        self.assertEqual(root.findtext("./modele/id"), "6")
        self.assertEqual(root.findtext("./resultatFiscal/identifiantFiscal"), "40123456")
        self.assertEqual(root.findtext("./resultatFiscal/exerciceFiscalDu"), "%d-01-01" % YEAR_N)
        self.assertEqual(root.findtext("./resultatFiscal/exerciceFiscalAu"), "%d-12-31" % YEAR_N)
        ids = [int(x) for x in root.xpath("./groupeValeursTableau/ValeursTableau/tableau/id/text()")]
        self.assertEqual(ids, [2, 1, 6, 11, 32])

        # Bilan actif (tableau 2)
        actif = self._valeurs(root, 2)
        self.assertEqual(len(actif), len(MappingDGI.BilanActif))
        self.assertEqual(actif[304], self.bal("514", 1))       # banques brut N
        self.assertEqual(actif[313], self.bal("514", 0))       # banques net N-1
        self.assertEqual(actif[209], self.bal("233", 1))       # installations techniques brut N
        self.assertEqual(actif[216], -self.bal("2833", 1))     # amortissements N (positif)
        self.assertEqual(actif[123], self.bal("342", 1))       # clients brut N
        self.assertEqual(actif[518], 0.0)                      # D29 : somme de lignes sans amortissement
        # Bilan passif (tableau 1)
        passif = self._valeurs(root, 1)
        self.assertEqual(passif[13411], -self.bal("111", 0))   # capital N-1
        self.assertEqual(passif[13400], 0.0)                   # capital N : pas de mouvement
        self.assertEqual(passif[13377], -self.bal("441", 1))   # fournisseurs N
        resultat = -self.bal("7", 1) - self.bal("6", 1)
        self.assertEqual(passif[13409], resultat)              # résultat net N
        self.assertEqual(passif[13402], 0.0)                   # capital appelé : vide
        # CPC (tableau 6)
        cpc = self._valeurs(root, 6)
        self.assertEqual(cpc[11181], -self.bal("711", 1))      # ventes de marchandises, propres
        self.assertEqual(cpc[11182], 0.0)                      # exercices précédents
        self.assertEqual(cpc[11183], -self.bal("711", 1))      # total N
        self.assertEqual(cpc[11184], -self.bal("711", 0))      # total N-1
        self.assertEqual(cpc[11268], self.bal("617", 1))       # charges de personnel total N
        self.assertEqual(cpc[11231], 0.0)                      # résultat d'exploitation, colonne D vide
        self.assertEqual(cpc[11438], resultat)                 # XVI résultat net N
        # T04 (tableau 11)
        t04 = self._valeurs(root, 11)
        self.assertEqual(len(t04), 144)
        self.assertEqual(t04[975], self.bal("233", 0))         # brut début (B20)
        self.assertEqual(t04[1073], self.bal("233", 1))        # brut fin (I20)
        self.assertEqual(t04[989], self.bal("233", 1) - self.bal("233", 0))  # acquisitions (C20)
        self.assertEqual(t04[1003], 0.0)                       # production (saisie)
        self.assertEqual(t04[14052], self.bal("233", 1))       # total brut fin
        # ESG (tableau 32)
        esg = self._valeurs(root, 32)
        self.assertEqual(len(esg), 78)
        self.assertEqual(esg[1308], -self.bal("711", 1))
        self.assertEqual(esg[1332], resultat)
        self.assertEqual(esg[1373], max(resultat, 0))
        self.assertEqual(esg[1383], resultat + self.bal("619", 1))  # CAF
        self.assertEqual(esg[1357], -self.bal("7", 0) - self.bal("6", 0))  # résultat net N-1

    def test_wizard_historique(self):
        wizard = self.env["declaration.is.wizard"].create({
            "company_id": self.company.id, "date_debut_n": self.date_from, "date_fin_n": self.date_to})
        self.assertEqual(wizard.identifiant_fiscal, "40123456")
        action = wizard.action_generer_declaration()
        self.assertEqual(action["type"], "ir.actions.act_url")
        history = self.env["declaration.is.history"].search([("company_id", "=", self.company.id)])
        self.assertEqual(len(history), 1)
        self.assertEqual(history.annee_exercice, str(YEAR_N))
        self.assertEqual(history.xml_filename, "liasse_IS_40123456_%d.xml" % YEAR_N)
        self.assertEqual(history.zip_attachment_id.res_id, history.id)
        self.assertIn(str(YEAR_N), history.display_name)
        with zipfile.ZipFile(io.BytesIO(bytes(history.zip_attachment_id.raw))) as zf:
            etree.fromstring(zf.read(zf.namelist()[0]))
        # les états CGNC ont été créés (ou réutilisés) pour la société et l'exercice
        for code in cgnc.STATEMENT_ORDER:
            self.assertTrue(self.cgnc.get_instance(code, self.company, self.date_from, self.date_to))

    def test_if_obligatoire(self):
        self.company.partner_id.ma_if = False
        wizard = self.env["declaration.is.wizard"].create({
            "company_id": self.company.id, "date_debut_n": self.date_from, "date_fin_n": self.date_to})
        with self.assertRaises(Exception):
            wizard.action_generer_declaration()
