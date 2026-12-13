# cabinetdoosys — plateforme experts-comptables doo6.ma (Odoo 20)

Plateforme SaaS pour cabinets d'expertise comptable au Maroc, par Doosys :

- gestion du cabinet : dossiers clients, missions, échéancier fiscal et social marocain, pièces, honoraires ;
- portail client : dépôt et saisie simple des pièces, suivi de la situation, documents produits ;
- base de gestion Odoo pour les clients sans outil (achats, ventes, stock, facturation) synchronisée avec le comptable ;
- plateforme IA du cabinet : OCR (Tesseract et/ou LLM), sous-agents « employés Agent IA » avec compétences, bot Telegram ;
- hébergement : une pile Docker par cabinet, piles d'extension par client(s), Nextcloud par client, orchestration Cetmix Tower,
  sous-domaines `<cabinet>.doo6.ma` et `<client>.doo6.ma`.

## Lire en premier

1. `docs/CONCEPTION.md` — conception complète (architecture, modules, données, IA, lots).
2. `docs/decisions/` — journal des décisions, une fiche par date.
3. `ETAT-AVANCEMENT.md` — point de reprise : fait, en cours, reste à faire, commandes.

## Arborescence

| Dossier | Contenu |
|---|---|
| `addons/` | modules Odoo 20 `doosys_cabinet_*` (pile cabinet) |
| `oca/` | modules OCA et packs Doosys portés en 20.0, avec `SOURCES.md` (origine, commit, licence) |
| `ai/` | services de la plateforme IA : `ocr/`, `mcp/`, `agent/`, `gateway/` |
| `master/` | nœud maître : addons Odoo 19 (`doo6_tower`) et plans de vol Cetmix Tower (`flightplans/`) |
| `deploy/` | compose (cabinet, extension, nextcloud client), Traefik, images Docker, scripts |
| `docs/` | conception, décisions, notes de portage |

## Dépôts liés

- `odoodoosys` : Odoo 20 Doosys (modules réutilisés : doosys_hr_agents, doosys_discuss_claude, portail interventions, contract/agreement portés).
- `hermesdoosys` : Hermes interne Doosys et MCP Odoo (motif `odoo_multidb.py`, copié, aucune dépendance).
- GitLab Doosys : `doosys1/balance_doosys`, `doosys1/ras`, `doosys_commun/teledeclaration` (packs fiscaux à porter).

Licence des modules : AGPL-3 (modules OCA et packs portés conservent leur licence d'origine).
