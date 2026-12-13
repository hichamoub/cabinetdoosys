#!/usr/bin/env python3
"""Vérification navigateur du widget de lettrage account_reconcile_oca (Owl 3) sur une base de test avec démo.

    python3 -m venv /tmp/pwenv && /tmp/pwenv/bin/pip install playwright && /tmp/pwenv/bin/playwright install chromium
    /tmp/pwenv/bin/python scripts/ui_check_reconcile.py [base=port_c] [url=http://127.0.0.1:8169] [journal_id=6]

Parcours : ouvre les lignes de relevé du journal, applique le modèle « Bank Fees » puis Reconcile, lettre une ligne avec une
facture choisie dans la liste, remet à zéro, ouvre l'onglet Manual operation ; imprime un JSON (compteurs, erreurs JS).
Les tests JS OCA (hoot) ne tournent pas dans l'image (pas de Chrome) : ce script les remplace pour le portage.
"""
import re, json, sys
from playwright.sync_api import sync_playwright
DB = sys.argv[1] if len(sys.argv) > 1 else "port_c"; BASE = sys.argv[2] if len(sys.argv) > 2 else "http://127.0.0.1:8169"
JOURNAL = sys.argv[3] if len(sys.argv) > 3 else "6"; out = {}; errs = []
def txt(l): return re.sub(r"\s+"," ",l.inner_text())
with sync_playwright() as p:
    b=p.chromium.launch(); pg=b.new_context(viewport={"width":1400,"height":900}).new_page()
    pg.on("console", lambda m: errs.append("console: "+m.text[:400]) if m.type=="error" else None)
    pg.on("pageerror", lambda e: errs.append("pageerror: "+str(e)[:400]))
    pg.goto(f"{BASE}/web/login?db={DB}"); pg.fill("input[name=login]","admin"); pg.fill("input[name=password]","admin"); pg.click("button[type=submit]"); pg.wait_for_url("**/odoo**", timeout=60000)
    pg.goto(BASE+"/odoo/action-account_reconcile_oca.action_bank_statement_line_reconcile?active_id=" + JOURNAL); pg.wait_for_selector(".o_kanban_record:not(.o_kanban_ghost)", timeout=30000); pg.wait_for_timeout(2000)
    recs=pg.locator(".o_kanban_record:not(.o_kanban_ghost)"); out["n0"]=recs.count(); first=txt(recs.first)[:60]; out["first"]=first
    recs.first.click(); pg.wait_for_timeout(2500)
    # 1. modèle Bank Fees puis Reconcile
    pg.locator("div[name=manual_model_id] span.o_selection_badge:has-text(\"Bank Fees\")").first.click(); pg.wait_for_timeout(3000)
    pg.locator("button[name=reconcile_bank_line]").first.click(); pg.wait_for_timeout(4000)
    out["n1"]=pg.locator(".o_kanban_record:not(.o_kanban_ghost)").count(); out["errs1"]=list(errs); errs.clear()
    out["first_after"]=txt(pg.locator(".o_kanban_record:not(.o_kanban_ghost)").first)[:60]
    # 2. nouvelle ligne : LightsUp INV/2026/00008 → cliquer la ligne de facture dans la liste
    pg.locator(".o_kanban_record:not(.o_kanban_ghost)").first.click(); pg.wait_for_timeout(2500)
    row=pg.locator(".o_form_view .o_list_table tbody tr:has-text('INV/2026/00008')").first; out["row"]=row.count()
    if row.count():
        row.locator("td").nth(1).click(); pg.wait_for_timeout(3500)
        out["data2"]=txt(pg.locator(".o_form_view div[name=reconcile_data_info]").first)[:400] if pg.locator(".o_form_view div[name=reconcile_data_info]").count() else txt(pg.locator(".o_form_view").first)[:400]
        out["reconcile_cls2"]=pg.locator("button[name=reconcile_bank_line]").first.get_attribute("class")
        out["errs2"]=list(errs); errs.clear()
        pg.screenshot(path="/tmp/ui_check_invoice_selected.png")
        # 3. Reset puis Reconcile
        pg.locator("button[name=clean_reconcile]").first.click(); pg.wait_for_timeout(3000)
        out["reconcile_cls_reset"]=pg.locator("button[name=reconcile_bank_line]").first.get_attribute("class")
        row=pg.locator(".o_form_view .o_list_table tbody tr:has-text('INV/2026/00008')").first
        row.locator("td").nth(1).click(); pg.wait_for_timeout(3500)
        pg.locator("button[name=reconcile_bank_line]").first.click(); pg.wait_for_timeout(4000)
        out["n3"]=pg.locator(".o_kanban_record:not(.o_kanban_ghost)").count(); out["errs3"]=list(errs); errs.clear()
    # 4. onglet Manual operation
    pg.locator(".o_form_view a:has-text('Manual operation'), .o_form_view .nav-link:has-text('Manual operation')").first.click(); pg.wait_for_timeout(2000)
    out["manual_text"]=txt(pg.locator(".o_form_view .tab-pane.active").first)[:300] if pg.locator(".o_form_view .tab-pane.active").count() else ""
    out["errs4"]=list(errs); pg.screenshot(path="/tmp/ui_check_manual.png"); b.close()
print(json.dumps(out,indent=1,ensure_ascii=False))
