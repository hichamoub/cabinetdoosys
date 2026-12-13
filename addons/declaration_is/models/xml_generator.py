# -*- coding: utf-8 -*-
import io
import zipfile
from xml.dom import minidom
from xml.etree import ElementTree as ET

from odoo.exceptions import ValidationError

from odoo.addons.balance_doosys.cgnc_rubriques import TABLEAU_DGI_TO_CODE

from .mapping_dgi import MappingDGI
from .tableau_is import BilanActif, BilanPassif, Cpc, Esg, ImmobilisationsNonFinancieres


class XmlGenerator:
    """Construit la liasse SIMPL-IS (XML puis ZIP) d'une société pour un exercice.

    Les valeurs des rubriques viennent des états CGNC de Balance Doosys
    (rapports mis_builder, service ``balance.doosys.cgnc``) : une cellule du
    tableur 18.0 (clé de ``MappingDGI``) correspond à un KPI / sous-KPI / colonne
    (N ou N-1) du gabarit mis_builder de l'état.
    """

    def __init__(self, env, company, date_debut_n, date_fin_n):
        self._env = env
        self._company = company
        self._date_debut_n = date_debut_n
        self._date_fin_n = date_fin_n

        self._tableau_bilan_actif = BilanActif()
        self._tableau_bilan_passif = BilanPassif()
        self._tableau_cpc = Cpc()
        self._tableau_t04 = ImmobilisationsNonFinancieres()
        self._tableau_t05 = Esg()

        self._xml_bytes = None

    # ── Point d'entrée principal ──────────────────────────────────────────────

    def build(self) -> bytes:
        self._load_and_fill_tableaux()
        self._generate_xml()
        return self._generate_zip()

    # ── Chargement et remplissage des tableaux ────────────────────────────────

    def _tableaux(self):
        return (
            (self._tableau_bilan_actif, MappingDGI.BilanActif),
            (self._tableau_bilan_passif, MappingDGI.BilanPassif),
            (self._tableau_cpc, MappingDGI.Cpc),
            (self._tableau_t04, MappingDGI.T04),
            (self._tableau_t05, MappingDGI.T05),
        )

    def _load_and_fill_tableaux(self):
        for tableau, mapping in self._tableaux():
            self._fill_tableau(tableau, mapping)

    def _fill_tableau(self, tableau, mapping: dict):
        """Lit les valeurs de l'état CGNC correspondant au tableau DGI et remplit
        ses cellules selon la correspondance DGI."""
        code = TABLEAU_DGI_TO_CODE.get(tableau.id_tableau)
        if not code:
            raise ValidationError(
                "Tableau DGI id=%d sans état CGNC correspondant (connus : %s)."
                % (tableau.id_tableau, sorted(TABLEAU_DGI_TO_CODE)))
        valeurs = self._env["balance.doosys.cgnc"].get_statement_values(
            code, self._company, self._date_debut_n, self._date_fin_n, list(mapping))
        tableau.remplir_valeurs(valeurs, mapping)

    # ── Génération XML ────────────────────────────────────────────────────────

    @property
    def identifiant_fiscal(self):
        return self._company.partner_id.ma_if or ""

    def _generate_xml(self) -> bytes:
        root = ET.Element('Liasse')
        modele = ET.SubElement(root, 'modele')
        ET.SubElement(modele, 'id').text = '6'

        resultat = ET.SubElement(root, 'resultatFiscal')
        ET.SubElement(resultat, 'identifiantFiscal').text = self.identifiant_fiscal
        ET.SubElement(resultat, 'exerciceFiscalDu').text = self._date_debut_n.strftime('%Y-%m-%d')
        ET.SubElement(resultat, 'exerciceFiscalAu').text = self._date_fin_n.strftime('%Y-%m-%d')

        groupe = ET.SubElement(root, 'groupeValeursTableau')
        for tableau, _mapping in self._tableaux():
            groupe.append(tableau.to_xml())

        raw = ET.tostring(root, encoding='utf-8', xml_declaration=True)
        reparsed = minidom.parseString(raw)
        self._xml_bytes = reparsed.toprettyxml(indent='  ', encoding='utf-8')
        return self._xml_bytes

    # ── Génération ZIP ────────────────────────────────────────────────────────

    def _generate_zip(self) -> bytes:
        if self._xml_bytes is None:
            raise ValidationError("_generate_xml() doit être appelé avant _generate_zip().")
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(self.xml_filename, self._xml_bytes)
        return buf.getvalue()

    @property
    def xml_filename(self) -> str:
        return "liasse_IS_%s_%d.xml" % (self.identifiant_fiscal, self._date_debut_n.year)
