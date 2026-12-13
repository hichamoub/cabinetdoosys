#!/usr/bin/env python3
"""Génère data/mis_report_cgnc.xml (gabarits mis.report CGNC) depuis la table
unique cgnc_rubriques.py. À relancer après toute modification de la table :

    python3 addons/balance_doosys/tools/gen_mis_report_xml.py

Le test test_cgnc_reports.TestCgncTemplates vérifie que les gabarits installés
correspondent à la table (détecte un XML non régénéré).
"""
import importlib.util
import os
import sys
from xml.sax.saxutils import escape

HERE = os.path.dirname(os.path.abspath(__file__))
MODULE_DIR = os.path.dirname(HERE)


def load_table():
    spec = importlib.util.spec_from_file_location(
        "cgnc_rubriques", os.path.join(MODULE_DIR, "cgnc_rubriques.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def subkpi_xmlid(statement, subkpi_name):
    return "subkpi_%s_%s" % (statement["code"], subkpi_name)


def kpi_xmlid(kpi_code):
    return "kpi_%s" % kpi_code


def render(table):
    out = ['<?xml version="1.0" encoding="utf-8"?>',
           "<!-- FICHIER GÉNÉRÉ par tools/gen_mis_report_xml.py depuis cgnc_rubriques.py : ne pas éditer à la main. -->",
           "<odoo>"]
    for code in table.STATEMENT_ORDER:
        st = table.STATEMENTS[code]
        out.append("")
        out.append("    <!-- %s (feuille 18.0 « %s », tableau DGI %d) -->" % (st["name"], st["sheet"], st["tableau_dgi"]))
        out.append('    <record id="%s" model="mis.report">' % st["xmlid"])
        out.append('        <field name="name">%s</field>' % escape(st["name"]))
        out.append('        <field name="description">%s</field>' % escape(
            "Gabarit CGNC Doosys, généré depuis cgnc_rubriques.py (feuille « %s » du classeur Bilan/CPC 18.0)." % st["sheet"]))
        out.append('        <field name="style_id" ref="style_cgnc_report"/>')
        out.append("    </record>")
        for seq, (name, description) in enumerate(st["subkpis"], 1):
            out.append('    <record id="%s" model="mis.report.subkpi">' % subkpi_xmlid(st, name))
            out.append('        <field name="report_id" ref="%s"/>' % st["xmlid"])
            out.append('        <field name="name">%s</field>' % name)
            out.append('        <field name="description">%s</field>' % escape(description))
            out.append('        <field name="sequence">%d</field>' % seq)
            out.append("    </record>")
        compare_method = st.get("compare_method")
        for kpi_code, label, style, exprs, multi in table.iter_kpis(st):
            row = next(r for r in st["rows"] if r["code"] == kpi_code)
            out.append('    <record id="%s" model="mis.report.kpi">' % kpi_xmlid(kpi_code))
            out.append('        <field name="report_id" ref="%s"/>' % st["xmlid"])
            out.append('        <field name="name">%s</field>' % kpi_code)
            out.append('        <field name="description">%s</field>' % escape(label))
            out.append('        <field name="sequence">%d</field>' % (row["row"] * 10))
            out.append('        <field name="style_id" ref="%s"/>' % style)
            out.append('        <field name="type">num</field>')
            if compare_method:
                out.append('        <field name="compare_method">%s</field>' % compare_method)
            if multi:
                out.append('        <field name="multi" eval="True"/>')
            else:
                out.append('        <field name="multi" eval="False"/>')
                out.append('        <field name="expression">%s</field>' % escape(exprs[None]))
            out.append("    </record>")
            if multi:
                for subkpi_name, _descr in st["subkpis"]:
                    out.append('    <record id="%s_%s" model="mis.report.kpi.expression">' % (kpi_xmlid(kpi_code), subkpi_name))
                    out.append('        <field name="kpi_id" ref="%s"/>' % kpi_xmlid(kpi_code))
                    out.append('        <field name="subkpi_id" ref="%s"/>' % subkpi_xmlid(st, subkpi_name))
                    out.append('        <field name="name">%s</field>' % escape(exprs[subkpi_name]))
                    out.append("    </record>")
    out.append("</odoo>")
    return "\n".join(out) + "\n"


def main():
    table = load_table()
    target = os.path.join(MODULE_DIR, "data", "mis_report_cgnc.xml")
    content = render(table)
    if "--check" in sys.argv:
        with open(target, encoding="utf-8") as f:
            if f.read() != content:
                print("data/mis_report_cgnc.xml n'est pas à jour : relancer le générateur")
                sys.exit(1)
        print("data/mis_report_cgnc.xml à jour")
        return
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with open(target, "w", encoding="utf-8") as f:
        f.write(content)
    nb = sum(len(s["rows"]) for s in table.STATEMENTS.values())
    print("%s écrit (%d états, %d KPI)" % (target, len(table.STATEMENTS), nb))


if __name__ == "__main__":
    main()
