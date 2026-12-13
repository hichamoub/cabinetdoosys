#!/usr/bin/env python3
"""Génère oca/SOURCES.md depuis oca/ORIGINS.json et les manifestes : module, version, licence, origine, portage, dépendances."""
import ast, json, os
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); OCA = os.path.join(ROOT, "oca")
origins = json.load(open(os.path.join(OCA, "ORIGINS.json"), encoding="utf-8"))
rows = []
for m in sorted(os.listdir(OCA)):
    mf = os.path.join(OCA, m, "__manifest__.py")
    if not os.path.isfile(mf): continue
    man = ast.literal_eval(open(mf, encoding="utf-8").read()); o = origins.get(m, {})
    rows.append(f"| `{m}` | {man.get('version','?')} | {man.get('license','?')} | {o.get('origine','?')} | {o.get('portage','?')} ({o.get('date','')}) | {', '.join(man.get('depends', []))} |")
out = ["# Sources des modules tiers (oca/)", "", "Généré par `scripts/oca_sources.py` depuis `oca/ORIGINS.json`. Chaque module garde sa licence d'origine.", "",
       "| Module | Version | Licence | Origine | Portage | Dépendances |", "|---|---|---|---|---|---|", *rows, "",
       f"{len(rows)} modules."]
open(os.path.join(OCA, "SOURCES.md"), "w", encoding="utf-8").write("\n".join(out) + "\n")
print(f"SOURCES.md : {len(rows)} modules")
