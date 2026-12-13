# -*- coding: utf-8 -*-
import html as html_lib
import importlib.util
import io
import os

import openpyxl

from odoo.modules.module import get_module_path
from odoo.tests import tagged

from .. import cgnc_rubriques as cgnc
from .common import YEAR_N, YEAR_N1, CgncCase


def _load_generator():
    path = os.path.join(get_module_path("balance_doosys"), "tools", "gen_mis_report_xml.py")
    spec = importlib.util.spec_from_file_location("balance_doosys_gen_mis_report_xml", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@tagged("post_install", "-at_install")
class TestCgncTemplates(CgncCase):
    """Les gabarits mis.report installés correspondent à la table unique."""

    def test_xml_a_jour(self):
        gen = _load_generator()
        path = os.path.join(get_module_path("balance_doosys"), "data", "mis_report_cgnc.xml")
        with open(path, encoding="utf-8") as f:
            self.assertEqual(f.read(), gen.render(cgnc),
                             "data/mis_report_cgnc.xml n'est pas régénéré depuis cgnc_rubriques.py")

    def test_gabarits_installes(self):
        for code in cgnc.STATEMENT_ORDER:
            statement = cgnc.STATEMENTS[code]
            report = self.cgnc.get_report(code)
            self.assertEqual(report.name, statement["name"])
            self.assertEqual([(s.name, s.description) for s in report.subkpi_ids.sorted("sequence")],
                             statement["subkpis"])
            kpis = {k.name: k for k in report.kpi_ids}
            self.assertEqual(set(kpis), {r["code"] for r in statement["rows"]}, code)
            for kpi_code, label, style, exprs, multi in cgnc.iter_kpis(statement):
                kpi = kpis[kpi_code]
                self.assertEqual(kpi.description, label)
                self.assertEqual(kpi.multi, multi, kpi_code)
                self.assertEqual(kpi.style_id, self.env.ref("balance_doosys." + style))
                installed = {e.subkpi_id.name or None: e.name for e in kpi.expression_ids}
                self.assertEqual(installed, exprs, kpi_code)

    def test_table_coherente(self):
        for code in cgnc.STATEMENT_ORDER:
            statement = cgnc.STATEMENTS[code]
            codes = [r["code"] for r in statement["rows"]]
            self.assertEqual(len(codes), len(set(codes)))
            rows = [r["row"] for r in statement["rows"]]
            self.assertEqual(rows, sorted(rows), "lignes dans l'ordre du tableur")
            for r in statement["rows"]:
                self.assertEqual(r["code"], cgnc.kpi_name(code, r["row"]))
        self.assertEqual(cgnc.TABLEAU_DGI_TO_CODE, {2: "ba", 1: "bp", 6: "cpc", 32: "esg", 11: "t04"})


@tagged("post_install", "-at_install")
class TestCgncValues(CgncCase):

    def _values(self, code):
        return self.cgnc.compute_kpi_values(code, self.company, self.date_from, self.date_to)

    def test_bilan_actif(self):
        v = self._values("ba")
        # Banque 514 : variation de l'exercice
        self.assertEqual(v[("ba55", "n", "brut")], self.bal("514", 1))
        self.assertEqual(v[("ba55", "n1", "net")], self.bal("514", 0))
        # Installations techniques 233 et amortissements 2833
        brut_n, amort_n = self.bal("233", 1), -self.bal("2833", 1)
        self.assertEqual(v[("ba19", "n", "brut")], brut_n)
        self.assertEqual(v[("ba19", "n", "amort")], amort_n)
        expected_net = brut_n - amort_n if cgnc.NET_EQUALS_BRUT_MINUS_AMORT else brut_n + amort_n
        self.assertEqual(v[("ba19", "n", "net")], expected_net)
        # Clients 342 (N-1 : 520000 - 450000)
        self.assertEqual(v[("ba42", "n1", "net")], self.bal("342", 0))
        # Sous-totaux et totaux
        self.assertEqual(v[("ba16", "n", "brut")], brut_n)
        self.assertEqual(v[("ba32", "n", "net")], expected_net)
        self.assertEqual(v[("ba59", "n", "net")],
                         expected_net + self.bal("342", 1) + self.bal("514", 1))
        # colonne N-1 : seul le sous-KPI net
        self.assertNotIn(("ba19", "n1", "brut"), v)
        # lignes sans amortissement : AccountingNone -> 0
        self.assertEqual(v[("ba30", "n", "amort")], 0.0)

    def test_bilan_passif(self):
        v = self._values("bp")
        self.assertEqual(v[("bp8", "n1", None)], -self.bal("111", 0))
        self.assertEqual(v[("bp8", "n", None)], 0.0)
        self.assertEqual(v[("bp25", "n1", None)], -self.bal("148", 0))
        self.assertEqual(v[("bp36", "n", None)], -self.bal("441", 1))
        self.assertEqual(v[("bp39", "n", None)], -self.bal("444", 1))
        resultat = -self.bal("7", 1) - self.bal("6", 1)
        self.assertEqual(v[("bp18", "n", None)], resultat)
        self.assertEqual(v[("bp19", "n", None)], resultat)
        self.assertEqual(v[("bp54", "n", None)],
                         resultat - self.bal("441", 1) - self.bal("444", 1))
        # Équilibre actif net / passif : vrai seulement si Net = Brut - amortissements
        actif = self._values("ba")[("ba59", "n", "net")]
        ecart = actif - v[("bp54", "n", None)]
        if cgnc.NET_EQUALS_BRUT_MINUS_AMORT:
            self.assertAlmostEqual(ecart, 0.0)
        else:
            self.assertAlmostEqual(ecart, 2 * -self.bal("2833", 1))

    def test_cpc(self):
        v = self._values("cpc")
        ventes = -self.bal("711", 1)
        self.assertEqual(v[("cpc10", "n", "total")], ventes)
        self.assertEqual(v[("cpc10", "n", "precedents")], 0.0)
        self.assertEqual(v[("cpc10", "n", "propres")], ventes)
        self.assertEqual(v[("cpc10", "n1", "total")], -self.bal("711", 0))
        self.assertNotIn(("cpc10", "n1", "propres"), v)
        self.assertEqual(v[("cpc12", "n", "total")], ventes)
        self.assertEqual(v[("cpc24", "n", "total")], self.bal("617", 1))
        charges_exploitation = sum(self.bal(p, 1) for p in ("611", "612", "613", "614", "616", "617", "618", "619"))
        self.assertEqual(v[("cpc27", "n", "total")], charges_exploitation)
        self.assertEqual(v[("cpc28", "n", "total")], ventes - charges_exploitation)
        self.assertEqual(v[("cpc28", "n", "propres")], 0.0)
        self.assertEqual(v[("cpc41", "n", "total")], -self.bal("631", 1))
        # XVI : total des produits - total des charges = résultat comptable
        self.assertEqual(v[("cpc74", "n", "total")], -self.bal("7", 1) - self.bal("6", 1))
        # VII d'origine = III + V (voir DOUTES) : reproduit tel quel
        self.assertEqual(v[("cpc42", "n", "total")], v[("cpc28", "n", "total")] + v[("cpc40", "n", "total")])

    def test_esg(self):
        v = self._values("esg")
        self.assertEqual(v[("esg6", "n", None)], -self.bal("711", 1))
        self.assertEqual(v[("esg8", "n", None)], -self.bal("711", 1) - self.bal("611", 1))
        self.assertEqual(v[("esg13", "n", None)], self.bal("613", 1) + self.bal("614", 1))
        resultat = -self.bal("7", 1) - self.bal("6", 1)
        self.assertEqual(v[("esg30", "n", None)], resultat)
        self.assertEqual(v[("esg34", "n", None)], max(resultat, 0))
        self.assertEqual(v[("esg35", "n", None)], max(-resultat, 0))
        self.assertEqual(v[("esg36", "n", None)], self.bal("619", 1))
        self.assertEqual(v[("esg44", "n", None)], resultat + self.bal("619", 1))
        self.assertEqual(v[("esg46", "n", None)], v[("esg44", "n", None)])
        self.assertEqual(v[("esg30", "n1", None)], -self.bal("7", 0) - self.bal("6", 0))

    def test_t04(self):
        v = self._values("t04")
        self.assertEqual(v[("t04_20", "n1", None)], self.bal("233", 0))
        self.assertEqual(v[("t04_20", "n", None)], self.bal("233", 1))
        self.assertEqual(v[("t04_25", "n", None)], self.bal("233", 1))
        values = self.cgnc.get_statement_values("t04", self.company, self.date_from, self.date_to,
                                                ["B20", "C20", "D20", "I20", "B25", "I25"])
        self.assertEqual(values["B20"], self.bal("233", 0))
        self.assertEqual(values["I20"], self.bal("233", 1))
        self.assertEqual(values["C20"], self.bal("233", 1) - self.bal("233", 0))
        self.assertEqual(values["D20"], 0.0)
        # la colonne de comparaison mis_builder donne la même acquisition
        instance = self.cgnc.get_instance("t04", self.company, self.date_from, self.date_to)
        matrix = instance._compute_matrix()
        cmp_col = [c for c in matrix.iter_cols() if "Acquisitions" in c.label]
        self.assertEqual(len(cmp_col), 1)
        row = next(r for r in matrix.iter_rows() if r.kpi.name == "t04_20")
        cell = cmp_col[0].get_cell_tuple_for_row(row)[0]
        self.assertEqual(cell.val, values["C20"])

    def test_cellules_tableur(self):
        values = self.cgnc.get_statement_values("ba", self.company, self.date_from, self.date_to,
                                                ["C55", "D55", "E55", "F55", "D29", "Z9", "C7"])
        self.assertEqual(values["C55"], self.bal("514", 1))
        self.assertEqual(values["F55"], self.bal("514", 0))
        self.assertEqual(values["D29"], 0.0)   # cellule sans formule dans le tableur d'origine
        self.assertEqual(values["Z9"], 0.0)    # hors colonnes
        self.assertTrue(self.cgnc.cell_is_computed("ba", "C55"))
        self.assertFalse(self.cgnc.cell_is_computed("bp", "C10"))
        self.assertFalse(self.cgnc.cell_is_computed("t04", "D20"))

    def test_controle_croise_fetch_debit_credit(self):
        """mis_builder (balp[préfixe%]) = doosys_fetch_debit_credit (débit - crédit)."""
        Account = self.env["account.account"]
        v_bp = self._values("bp")
        v_cpc = self._values("cpc")
        for prefix, kpi, values in (("441", "bp36", v_bp), ("444", "bp39", v_bp), ("111", "bp8", v_bp)):
            for pkey, year in (("n", YEAR_N), ("n1", YEAR_N1)):
                rows = Account.doosys_fetch_debit_credit([
                    {"account_prefix": prefix, "year": year, "company_id": self.company.id}])
                self.assertEqual(values[(kpi, pkey, None)], -(rows[0]["debit"] - rows[0]["credit"]))
        rows = Account.doosys_fetch_debit_credit([{"account_prefix": "617", "date_from": self.date_from,
                                                   "date_to": self.date_to, "company_id": self.company.id}])
        self.assertEqual(v_cpc[("cpc24", "n", "total")], rows[0]["debit"] - rows[0]["credit"])
        # une autre société ne voit pas ces écritures
        other = self.env.ref("base.main_company")
        rows = Account.doosys_fetch_debit_credit([{"account_prefix": "617", "year": YEAR_N, "company_id": other.id}])
        self.assertEqual(rows, [{"debit": 0.0, "credit": 0.0}])


@tagged("post_install", "-at_install")
class TestBilanCpcWizard(CgncCase):

    def _wizard(self, **vals):
        vals.setdefault("company_id", self.company.id)
        vals.setdefault("date_from", self.date_from)
        vals.setdefault("date_to", self.date_to)
        return self.env["bilan.cpc.wizard"].create(vals)

    def test_defauts(self):
        wizard = self.env["bilan.cpc.wizard"].create({"company_id": self.company.id})
        date_from, date_to = self.cgnc.last_closed_fiscal_year(self.company)
        self.assertEqual((wizard.date_from, wizard.date_to), (date_from, date_to))
        self.assertEqual(date_to.year, self.env["bilan.cpc.wizard"]._fields["date_from"].today().year - 1)
        self.assertEqual(wizard.date_from_n1.year, wizard.date_from.year - 1)

    def test_creation_et_reutilisation(self):
        wizard = self._wizard(include_t04=True)
        action = wizard.action_generate_report()
        self.assertEqual(action["res_model"], "mis.report.instance")
        instances = self.env["mis.report.instance"].search(action["domain"])
        self.assertEqual(len(instances), 5)
        self.assertEqual(set(instances.mapped("cgnc_statement_code")), set(cgnc.STATEMENT_ORDER))
        self.assertEqual(instances.mapped("company_id"), self.company)
        ba = instances.filtered(lambda i: i.cgnc_statement_code == "ba")
        self.assertEqual(len(ba.period_ids), 2)
        n1 = ba.period_ids.filtered(lambda p: p.manual_date_from.year == YEAR_N1)
        self.assertEqual(n1.subkpi_ids.mapped("name"), ["net"])
        self.assertTrue(ba.landscape_pdf)
        t04 = instances.filtered(lambda i: i.cgnc_statement_code == "t04")
        self.assertEqual(len(t04.period_ids), 3)
        self.assertEqual(t04.period_ids.filtered(lambda p: p.source == "cmpcol").name, "Acquisitions (fin - début)")
        # second passage : réutilisation
        action2 = self._wizard(include_t04=True).action_generate_report()
        self.assertEqual(set(self.env["mis.report.instance"].search(action2["domain"]).ids), set(instances.ids))
        # un seul état : aperçu direct
        preview = self._wizard(include_ba=True, include_bp=False, include_cpc=False, include_esg=False).action_generate_report()
        self.assertEqual(preview["res_id"], ba.id)

    def test_rendu_html_et_xlsx(self):
        wizard = self._wizard()
        instances = wizard._instances()
        self.assertEqual(len(instances), 4)
        pdf_action = wizard.with_context(discard_logo_check=True).action_print_pdf()
        self.assertEqual(pdf_action["type"], "ir.actions.report")
        self.assertEqual(pdf_action["report_name"], "mis_builder.report_mis_report_instance")
        self.assertEqual(pdf_action["context"]["active_ids"], instances.ids)
        # en mode test, _render_qweb_pdf rend le HTML
        html = html_lib.unescape(self.env["ir.actions.report"]._render_qweb_pdf(
            "mis_builder.qweb_pdf_export", instances.ids, data={"dummy": True})[0].decode())
        for label in ("Frais préliminaires", "Banques, TG et CCP", "Capital social ou personnel (1)",
                      "Ventes de marchandises (en l'état)", "CAPACITÉ D'AUTOFINANCEMENT"):
            self.assertIn(label, html)
        # montant formaté dans la langue de l'utilisateur (en_US « 610,000.00 », fr_FR « 610 000,00 ») ;
        # les espaces insécables (\xa0, \u202f) sont ramenées à une espace simple des deux côtés
        lang = self.env["res.lang"]._lang_get(self.env.user.lang or "en_US")
        expected = lang.format("%.2f", 610000.0, grouping=True)
        normalize = lambda t: t.replace("\xa0", " ").replace("\u202f", " ")
        self.assertIn(normalize(expected), normalize(html))
        xlsx = self.env["ir.actions.report"]._render("mis_builder.xls_export", instances.ids, data={"dummy": True})
        self.assertEqual(xlsx[1], "xlsx")
        wb = openpyxl.load_workbook(io.BytesIO(xlsx[0]), data_only=True)
        self.assertEqual(len(wb.sheetnames), 4)
        labels = set()
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                labels.update(str(c) for c in row if c is not None)
        self.assertIn("Banques, TG et CCP", labels)
        self.assertIn("II. AUTOFINANCEMENT", labels)
