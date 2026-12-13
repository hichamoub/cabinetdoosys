# -*- coding: utf-8 -*-
"""Service « états CGNC » : création / réutilisation des rapports mis_builder
Bilan actif, Bilan passif, CPC, ESG, T04 pour une société et un exercice, et
relecture des valeurs cellule par cellule (liasse SIMPL-IS)."""
import logging
import re

from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import UserError

from odoo.addons.mis_builder.models.accounting_none import AccountingNone
from odoo.addons.mis_builder.models.data_error import DataError

from .. import cgnc_rubriques as cgnc

_logger = logging.getLogger(__name__)

_RE_CELL = re.compile(r"^([A-Z]+)(\d+)$")


class BalanceDoosysCgnc(models.AbstractModel):
    _name = "balance.doosys.cgnc"
    _description = "États de synthèse CGNC (Bilan, CPC, ESG) sur mis_builder"

    # ------------------------------------------------------------------
    # Table
    # ------------------------------------------------------------------
    @api.model
    def get_statements(self):
        return cgnc.STATEMENTS

    @api.model
    def get_statement_codes(self):
        return list(cgnc.STATEMENT_ORDER)

    @api.model
    def get_report(self, code):
        return self.env.ref("balance_doosys.%s" % cgnc.STATEMENTS[code]["xmlid"])

    # ------------------------------------------------------------------
    # Exercices
    # ------------------------------------------------------------------
    @api.model
    def previous_fiscal_year(self, date_from, date_to):
        return date_from - relativedelta(years=1), date_to - relativedelta(years=1)

    @api.model
    def last_closed_fiscal_year(self, company, today=None):
        """Dates de l'exercice qui précède celui contenant ``today``."""
        today = today or fields.Date.context_today(self)
        current = company.compute_fiscalyear_dates(today)
        previous_end = current["date_from"] - relativedelta(days=1)
        fy = company.compute_fiscalyear_dates(previous_end)
        return fy["date_from"], fy["date_to"]

    @staticmethod
    def _fiscal_year_label(date_from, date_to):
        if date_from.month == 1 and date_from.day == 1 and date_to.month == 12 and date_to.day == 31:
            return str(date_to.year)
        return "%s - %s" % (date_from.strftime("%d/%m/%Y"), date_to.strftime("%d/%m/%Y"))

    # ------------------------------------------------------------------
    # Instances mis_builder
    # ------------------------------------------------------------------
    @api.model
    def _cgnc_key(self, code, company, date_from, date_to):
        return "%s:%d:%s:%s" % (code, company.id, date_from, date_to)

    @api.model
    def get_instance(self, code, company, date_from, date_to):
        """Instance existante pour (état, société, exercice), ou vide."""
        return self.env["mis.report.instance"].sudo().search(
            [("cgnc_key", "=", self._cgnc_key(code, company, date_from, date_to))], limit=1)

    @api.model
    def get_or_create_instance(self, code, company, date_from, date_to):
        """Crée (ou réutilise) le rapport mis_builder de l'état ``code`` pour la
        société et l'exercice [date_from, date_to], avec les colonnes N et N-1."""
        instance = self.get_instance(code, company, date_from, date_to)
        if instance:
            return instance
        statement = cgnc.STATEMENTS[code]
        report = self.get_report(code)
        subkpi_by_name = {s.name: s for s in report.subkpi_ids}
        n1_from, n1_to = self.previous_fiscal_year(date_from, date_to)
        dates = {"n": (date_from, date_to), "n1": (n1_from, n1_to)}
        labels = {"n": self._fiscal_year_label(date_from, date_to),
                  "n1": self._fiscal_year_label(n1_from, n1_to)}
        period_vals = []
        for seq, (pkey, label, subkpis) in enumerate(statement["periods"], 1):
            if pkey == "cmp":
                continue
            vals = {
                "name": "%s (%s)" % (label.replace("Exercice N-1", "Exercice").replace("Exercice N", "Exercice"),
                                     labels[pkey]),
                "mode": "fix",
                "source": "actuals",
                "manual_date_from": dates[pkey][0],
                "manual_date_to": dates[pkey][1],
                "sequence": seq * 10,
            }
            if subkpis:
                vals["subkpi_ids"] = [(6, 0, [subkpi_by_name[s].id for s in subkpis])]
            period_vals.append((0, 0, vals))
        instance = self.env["mis.report.instance"].sudo().with_company(company).create({
            "name": "%s — %s — exercice %s" % (report.name, company.name, labels["n"]),
            "report_id": report.id,
            "company_id": company.id,
            "multi_company": False,
            "target_move": "posted",
            "landscape_pdf": statement["landscape"],
            "cgnc_key": self._cgnc_key(code, company, date_from, date_to),
            "cgnc_statement_code": code,
            "period_ids": period_vals,
        })
        # colonne de comparaison (T04 : acquisitions = fin - début)
        for pkey, label, _subkpis in statement["periods"]:
            if pkey != "cmp":
                continue
            periods = {p.manual_date_from: p for p in instance.period_ids}
            instance.sudo().write({"period_ids": [(0, 0, {
                "name": label,
                "mode": "none",
                "source": "cmpcol",
                "source_cmpcol_from_id": periods[n1_from].id,
                "source_cmpcol_to_id": periods[date_from].id,
                "sequence": 30,
            })]})
        _logger.info("Balance Doosys : état %s créé pour %s (%s)", code, company.name, labels["n"])
        return instance

    @api.model
    def get_or_create_instances(self, company, date_from, date_to, codes=None):
        instances = self.env["mis.report.instance"]
        for code in codes or cgnc.STATEMENT_ORDER:
            instances |= self.get_or_create_instance(code, company, date_from, date_to)
        return instances

    # ------------------------------------------------------------------
    # Valeurs
    # ------------------------------------------------------------------
    @api.model
    def _period_keys(self, instance, date_from):
        n1_from = date_from - relativedelta(years=1)
        keys = {}
        for period in instance.period_ids:
            if period.source != "actuals":
                continue
            if period.manual_date_from == date_from:
                keys[period.id] = "n"
            elif period.manual_date_from == n1_from:
                keys[period.id] = "n1"
        return keys

    @api.model
    def compute_kpi_values(self, code, company, date_from, date_to):
        """``{(kpi, 'n'|'n1', sous-KPI ou None): float}`` pour l'état ``code``."""
        instance = self.get_or_create_instance(code, company, date_from, date_to)
        matrix = instance.sudo().with_company(company)._compute_matrix()
        period_keys = self._period_keys(instance, date_from)
        values = {}
        for row in matrix.iter_rows():
            if row.account_id:
                continue
            for cell in row.iter_cells():
                if cell is None:
                    continue
                pkey = period_keys.get(cell.subcol.col.key)
                if not pkey:
                    continue
                subkpi = cell.subcol.subkpi
                values[(row.kpi.name, pkey, subkpi.name if subkpi else None)] = self._to_float(
                    cell.val, row.kpi.name, cell.subcol.col.label)
        return values

    @staticmethod
    def _to_float(val, kpi_name, col_label):
        if isinstance(val, DataError):
            raise UserError(
                "Erreur de calcul du KPI %s (%s) : %s" % (kpi_name, col_label, val.name))
        if val is None or val is AccountingNone:
            return 0.0
        return float(val)

    @api.model
    def cell_value(self, code, kpi_values, cell):
        """Valeur d'une cellule du tableur d'origine (ex. « C8 ») depuis les KPI."""
        m = _RE_CELL.match(cell)
        if not m:
            return 0.0
        col, row = m.group(1), int(m.group(2))
        statement = cgnc.STATEMENTS[code]
        spec = statement["columns"].get(col)
        if not spec:
            return 0.0
        kpi = cgnc.kpi_name(code, row)
        if spec[0] == "zero":
            return 0.0
        if spec[0] == "diff":
            return kpi_values.get((kpi, "n", None), 0.0) - kpi_values.get((kpi, "n1", None), 0.0)
        pkey, subkpi = spec
        return kpi_values.get((kpi, pkey, subkpi), 0.0)

    @api.model
    def get_statement_values(self, code, company, date_from, date_to, cells):
        """``{cellule: valeur}`` pour les cellules demandées (clés de mapping_dgi)."""
        kpi_values = self.compute_kpi_values(code, company, date_from, date_to)
        return {cell: self.cell_value(code, kpi_values, cell) for cell in cells}

    @api.model
    def cell_is_computed(self, code, cell):
        """Vrai si la cellule correspond à une expression de KPI (hors ``AccountingNone``) ;
        sinon elle vaut 0 dans la liasse."""
        m = _RE_CELL.match(cell)
        if not m:
            return False
        col, row = m.group(1), int(m.group(2))
        statement = cgnc.STATEMENTS[code]
        spec = statement["columns"].get(col)
        if not spec or spec[0] == "zero":
            return False
        kpi = cgnc.kpi_name(code, row)
        for r in statement["rows"]:
            if r["code"] != kpi:
                continue
            expr = r["expr"]
            if isinstance(expr, dict):
                expr = expr.get(spec[1]) if len(spec) > 1 else None
            return bool(expr) and expr != cgnc.NONE
        return False
