#!/usr/bin/env python3
"""Extrait du gabarit de tableur 18.0 (rapports_bilan_cpc.json) la liste
feuille -> cellule -> contenu (libellé ou formule), pour concevoir les KPI
mis_builder. Usage : python3 extract_template.py <rapports_bilan_cpc.json> [feuille]
"""
import json
import re
import sys


def col_letter(idx):
    s = ""
    idx += 1
    while idx:
        idx, r = divmod(idx - 1, 26)
        s = chr(65 + r) + s
    return s


def cell_sort_key(key):
    m = re.match(r"([A-Z]+)(\d+)", key)
    return (int(m.group(2)), len(m.group(1)), m.group(1))


def main():
    path = sys.argv[1]
    only = sys.argv[2] if len(sys.argv) > 2 else None
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    for sheet in data.get("sheets", []):
        name = sheet.get("name")
        if only and name != only:
            continue
        cells = sheet.get("cells", {})
        print("=" * 20, name, "(%d cellules)" % len(cells))
        rows = {}
        for key, cell in cells.items():
            content = cell.get("content") if isinstance(cell, dict) else cell
            if content in (None, ""):
                continue
            rows.setdefault(cell_sort_key(key)[0], []).append((key, content))
        for row in sorted(rows):
            parts = []
            for key, content in sorted(rows[row], key=lambda kc: cell_sort_key(kc[0])):
                parts.append("%s=%s" % (key, content))
            print(" | ".join(parts))


if __name__ == "__main__":
    main()
