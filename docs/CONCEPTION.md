# Conception — plateforme experts-comptables doo6.ma

Version 1.0 — 13 décembre 2026. Auteurs : Doosys (H. Oubelkass) avec Claude Code.
Statut : conception validée, aucun code produit. Point de reprise : `ETAT-AVANCEMENT.md`. Décisions : `docs/decisions/`.

## 1. Contexte et objectif

### 1.1 Constat
Aucun projet de gestion de cabinet d'expertise comptable n'existe chez Doosys (vérifié le 13/12/2026 : dépôts locaux, modules Odoo 20, Deck Nextcloud, bases Odoo demo/DOOSYS, 160 projets GitLab, GitHub public). Des briques réutilisables existent :

| Source | Contenu | Version |
|---|---|---|
| GitLab `doosys1/balance_doosys` | `balance_doosys` (Bilan/CPC), `custom_company_ma`, `declaration_tva`, `declaration_is` (liasse IS XML), `rapport_9421`, `payroll`, `hr_parametrage`, `infos_employe`, `spreadsheet_oca` | Odoo 18 (oct. 2026) |
| GitLab `doosys1/ras` | `ras_configuration_fiches`, `ras_payment`, `ras_declaration` (RAS TVA/IS/IR, XML, attestations) | Odoo 18 (déc. 2026) |
| GitLab `doosys_commun/teledeclaration` | `teledeclaration`, `liasse_fiscale` (schémas XML SIMPL) | Odoo 16 |
| GitLab `doosysrd/addons_compta` | liste OCA de référence (clôture, cut-off, relances, lettrage, rapports) | Odoo 12 |
| `odoodoosys` (Odoo 20) | `fs_storage`/`fs_attachment` + `doosys_attachment_nextcloud`, `helpdesk_mgmt`, `contract`/`agreement` portés, `doosys_hr_agents`, `doosys_discuss_claude` + runner, portail `doosys_intervention`, `odoo20_owl3_port.py` | Odoo 20 |
| `hermesdoosys/odoo-mcp` | `odoo_multidb.py` (garde-fou base / VALID FIN), serveurs FastMCP | — |
| Cetmix Tower (`github.com/cetmix/cetmix-tower`, AGPL) | `cetmix_tower_server`, `_git`, `_yaml`, `_monitoring`, `_webhook`, `_ovh`, `_aws` | 16.0 → 19.0 (pas de 20.0) |

### 1.2 Objectif
Une plateforme SaaS **doo6.ma** pour cabinets d'expertise comptable au Maroc :

1. **Gestion du cabinet** : dossiers clients, missions récurrentes, échéancier fiscal et social marocain, pièces comptables, honoraires, tableau de bord.
2. **Portail client** : dépôt de pièces (PDF, photo), saisie simple sans notion comptable, situation (CA, résultat, TVA, échéances, honoraires), documents produits, demandes.
3. **Base de gestion pour les clients sans outil** : achats, ventes, stock, facturation et autres modules Odoo, synchronisés avec le comptable (gestion centralisée par le cabinet).
4. **Plateforme IA du cabinet** : OCR Tesseract et/ou LLM au choix, sous-agents sous forme d'employés « Agent IA » à compétences, bot Telegram, multi-LLM choisi par le cabinet ; indépendante de l'Hermes interne Doosys.
5. **Hébergement souple** : une pile Docker par cabinet, piles d'extension pour un ou plusieurs clients, Nextcloud par client, serveur au choix, orchestration Cetmix Tower, sous-domaines `<cabinet>.doo6.ma` / `<client>.doo6.ma`.

## 2. Décisions fondatrices (13/12/2026)

| Sujet | Décision |
|---|---|
| Topologie | Une **pile Docker par cabinet** (Odoo 20, PostgreSQL, Nextcloud, services IA). Un client = une **société** (défaut) ou une **base dédiée** dans la pile, ou une **pile d'extension** (un Odoo + PostgreSQL pour un ou plusieurs clients lourds). Toute implantation hors base cabinet est **synchronisée** vers la base cabinet : pilotage centralisé. |
| Nextcloud | Un espace par client (dossier de groupe dans le Nextcloud du cabinet) ; Nextcloud **dédié en Docker** pour un client si nécessaire. |
| Hébergement | Serveur au choix (tout VPS Docker). **Cetmix Tower** sur un nœud maître provisionne, sauvegarde, déplace. Piles = compose standards, donc transférables (y compris vers un hébergement Cetmix). |
| Domaines | `<cabinet>.doo6.ma` ; `<client>.doo6.ma` optionnel. Wildcard DNS + Traefik + Let's Encrypt. |
| Version Odoo | **Odoo 20 CE** pour les piles cabinet. Portages confirmés : OCA 19→20, packs Doosys 18→20. **Bascule communautaire** : toute dépendance Enterprise supprimée (`documents_spreadsheet` → `mis_builder` + `spreadsheet_oca`). Nœud maître Tower en **Odoo 19** (dernière version supportée par Cetmix). |
| Périmètre | Tout en v1, livré en 9 lots séquencés (section 9). |
| OCR / LLM | Moteur par cabinet et par type de pièce : `tesseract`, `llm`, `tesseract+llm`. **Multi-LLM** (Anthropic, OpenAI, Google, Mistral, Ollama local) choisi par le cabinet et par compétence. |
| Canaux | **Telegram** seulement en v1 (bot par cabinet). WhatsApp : interface prévue, non implémentée. |
| Sous-agents | **Employés Odoo « Agent IA » avec compétences** (`hr.employee` + `hr.skill` agentique, motif `doosys_hr_agents`). Une compétence = une capacité (déclencheur, prompt, outils, LLM, autonomie). |
| IA séparée | Services IA propres à chaque pile cabinet ; aucune dépendance à `~/.hermes`, aux bots ou aux clés Doosys. |

## 3. Architecture

### 3.1 Vue d'ensemble

```
doo6-master (VPS maître : Odoo 19 + Cetmix Tower + doo6_tower)
 ├─ serveurs enregistrés (SSH) : tout VPS Docker (OVH, Hetzner, Contabo, serveur du cabinet…)
 ├─ plans de vol YAML : create_cabinet_stack, add_client_company, add_client_db, add_client_stack,
 │                      add_client_nextcloud, backup, restore, move_to_server, upgrade_image, rotate_secrets
 └─ catalogue : cabinets, clients, bases, piles, serveurs, sous-domaines, quotas, santé

Serveur X                              Traefik (*.doo6.ma, Let's Encrypt)
 ├─ cabinet-a/                         https://a.doo6.ma
 │   ├─ odoo20        (base cabinet « a » + bases clients dédiées, dbfilter par sous-domaine)
 │   ├─ postgres
 │   ├─ nextcloud + redis   (1 dossier de groupe par client, utilisateur technique « odoo »)
 │   └─ ai/ : ocr · mcp · agent · gateway-telegram   (clés, jetons et bots du cabinet A)
 ├─ cabinet-a-ext-1/                   https://k.doo6.ma, https://l.doo6.ma
 │   ├─ odoo20 (1 base par client K, L…)   ← synchronisée avec cabinet-a
 │   └─ postgres
 ├─ nextcloud-client-k/                (Nextcloud dédié, si demandé)
 └─ cabinet-b/ …
```

### 3.2 Modes d'implantation d'un client

| Mode | Où vivent les données | Accès client | Synchro vers la base cabinet |
|---|---|---|---|
| `depot` | société dans la base cabinet | portail | native (même base) |
| `gestion` | société dans la base cabinet | utilisateurs internes limités à leur société | native |
| `base_dediee` | base propre dans la pile cabinet | portail ou internes | connecteur (montant + descendant) |
| `pile` | base dans une pile d'extension (un Odoo pour un ou plusieurs clients) | portail ou internes | connecteur |
| `externe` | Odoo du client (16 → 20) | — | connecteur (montant ; descendant optionnel) |

### 3.3 Synchronisation et gestion centralisée
Module `doosys_cabinet_connector` installé **des deux côtés** (sauf externe où seul le côté cabinet est obligatoire, via JSON-RPC standard).

- **Flux montant** (client → cabinet) : factures clients/fournisseurs, paiements, relevés bancaires, écritures, pièces et fichiers, produits et tiers créés.
- **Flux descendant** (cabinet → client) : plan comptable et taxes, tiers validés, dates de verrouillage, écritures d'OD du comptable, paramétrage des journaux.
- **Mécanique** : `queue_job` ; horodatage `write_date` + table de correspondance d'identifiants ; lots rejouables ; journal avec erreurs par enregistrement ; alerte dans le dashboard cabinet. Une pile d'extension multi-clients = un point de synchronisation par base.
- **Résultat** : dossiers, obligations, dashboard, agents et pièces sont gérés dans la seule base cabinet, quelle que soit l'implantation du client.

### 3.4 Images et services

| Image | Contenu |
|---|---|
| `doo6/odoo20` | `odoo:20` + dépendances (fsspec, webdav4, python-slugify, packaging) + `oca/` + `addons/` |
| `doo6/ocr` | FastAPI, Tesseract (`fra`, `ara`, `eng`), OpenCV, pdf2image, couche multi-LLM |
| `doo6/ai` | `mcp` (FastMCP), `agent` (exécuteur + litellm), `gateway` (python-telegram-bot) |
| officielles | `postgres:17`, `nextcloud:apache`, `redis:7`, `traefik:v3` |

Compose : `deploy/compose/cabinet.yml` (pile complète), `extension.yml` (Odoo + PostgreSQL, N bases), `nextcloud-client.yml`, `traefik.yml` (un par serveur), `master.yml` (Odoo 19 + Tower).

## 4. Inventaire des modules

### 4.1 OCA déjà en 20.0 (copie)
`mis_builder`, `mis_builder_budget`, `date_range`, `report_xlsx`, `report_xlsx_helper`, `account_lock_date_update`, `account_journal_restrict_mode`, `account_move_line_tax_editable`, `account_usability`, `account_tax_balance`, `account_invoice_start_end_dates`, `account_invoice_refund_link`, `account_statement_base`, `account_statement_import_base`, `dms`, `dms_field`, `dms_auto_classification`, `fs_storage`, `fs_attachment`, `fs_folder_webdav`, `web_responsive`, `web_environment_ribbon`, `base_technical_features`, `server_action_mass_edit`, `helpdesk_mgmt`, `contract`, `agreement` (déjà portés dans odoodoosys), `project_task_default_stage`.

### 4.2 OCA à porter 19.0 → 20.0
- Rapports : `account_financial_report`, `mis_builder_cash_flow`.
- Banque : `account_statement_import_file`, `account_statement_import_sheet_file`, `account_statement_import_ofx`, `account_reconcile_oca`, `account_reconcile_model_oca`.
- Clôture : `account_fiscal_year`, `account_cutoff_base`, `account_cutoff_accrual_*`, `account_cutoff_prepaid`.
- Outils : `account_asset_management`, `account_move_name_sequence`, `account_chart_update`, `account_credit_control`, `account_mass_reconcile`, `queue_job`.
Méthode : `odoodoosys/scripts/odoo20_owl3_port.py` puis corrections manuelles ; pièges connus : `ir.access.csv`, `type="jsonrpc"`, Owl 3, `portal.entry`, défauts vs calculs, `BaseCommon` (voir `odoodoosys/docs/2026-12-06-modules-monitoring-ia.md`).

### 4.3 Packs Doosys à porter 18.0 → 20.0 et bascule communautaire

| Module | Rôle | Portage / bascule |
|---|---|---|
| `custom_company_ma` | ICE, IF, RC, TP, CNSS sur la société | fusion avec `res_company.py` de `doosys_marches_publics_ma` si doublon |
| `balance_doosys`, `balance_doosys_demo` | Bilan / CPC / ESG | retirer `documents_spreadsheet` (Enterprise) → gabarits `mis_builder` CGNC ; `spreadsheet_oca` pour l'édition |
| `declaration_tva` | relevé de déduction, SIMPL-TVA XML | régime encaissement/débit par dossier |
| `declaration_is` | liasse IS XML (SIMPL-IS) | dépend de `balance_doosys` porté |
| `ras_configuration_fiches`, `ras_payment`, `ras_declaration` | retenue à la source TVA/IS/IR | — |
| `payroll`, `hr_parametrage`, `infos_employe`, `rapport_9421` | paie MA + état 9421 | lot 8 ; `payroll` dépend de `hr_work_entry_holidays` (CE) |
| `teledeclaration`, `liasse_fiscale` (v16) | SIMPL | schémas XML repris seulement |

### 4.4 Nouveaux modules Odoo 20 `doosys_cabinet_*`

#### `doosys_cabinet` (cœur)
Dépend : `account`, `l10n_ma`, `project`, `hr_timesheet`, `sale_timesheet`, `contract`, `mail`, `custom_company_ma`.

Modèles :
- `cabinet.dossier` — `company_id` (société cliente), `partner_id`, `code`, `forme_juridique`, `regime_is_ir`, `tva_periodicite` (mensuelle/trimestrielle/exonéré), `tva_regime` (encaissement/débit), `exercice_debut`, `responsable_id`, `chef_mission_id`, `mode` (`depot`/`gestion`/`base_dediee`/`pile`/`externe`), `sync_endpoint_id`, `contract_id` (lettre de mission), `nextcloud_folder`, `sante` (calculé : pièces en attente, obligations en retard, dernier relevé), `active`.
- `cabinet.obligation.type` — code (TVA, IS_ACOMPTE, IS_LIASSE, IR_SALAIRES, CNSS, AMO, ETAT_9421, TP, RAS, ETAT_SYNTHESE…), règle de périodicité, règle de date limite (jour du mois, mois suivant, fin d'exercice + N), conditions (régime, périodicité TVA, effectif), modèle de déclaration lié (xmlid vers l'assistant du pack fiscal).
- `cabinet.obligation` — dossier, type, période, date limite, statut (`a_faire`/`en_cours`/`depose`/`paye`/`sans_objet`), responsable, montant, pièce produite (`attachment_id`), `task_id`, rappels envoyés.
- `cabinet.mission.template` → tâches récurrentes `project.task` par dossier (tenue, révision, déclaration, clôture).
- Honoraires : lignes de `contract.contract` par dossier, feuilles de temps, facturation.
- Tableau de bord Owl 3 (`/cabinet/dashboard`, motif `/marches/dashboard`) : échéances J-7/J-0, pièces en attente, dossiers en retard, charge par collaborateur, honoraires, état des synchronisations.
- Sécurité : groupes `Associé`, `Chef de mission`, `Collaborateur`, `Client gestion`, `Client dépôt` ; règles multi-société ; `cabinet.*` visibles du cabinet seulement.

#### `doosys_cabinet_pieces`
Dépend : `doosys_cabinet`, `dms`, `fs_attachment`, `fs_folder_webdav`, `queue_job`.

- `cabinet.piece` — `dossier_id`, `company_id`, `attachment_id`, `type` (achat, vente, banque, caisse, frais, social, juridique, fiscal, autre), `source` (portail, mail, telegram, scan, api, connecteur, saisie), `state` (`recue`/`extraite`/`a_valider`/`comptabilisee`/`rejetee`), champs extraits (`partner_name`, `partner_ice`, `date`, `numero`, `montant_ht`, `tva`, `montant_ttc`, `echeance`, `devise`), `extraction_json`, `confiance`, `moteur` (tesseract/llm/tesseract+llm), `move_id`, `statement_line_id`, `periode`, `doublon_de_id`, `commentaire_client`.
- `cabinet.piece.rule` — mémoire d'imputation : fournisseur → compte, taxe, journal, libellé.
- `cabinet.piece.manquante` — attendu par période et dossier (relevé mensuel, facture d'un fournisseur récurrent, loyer…), statut, relances.
- Traitements : extraction asynchrone via `cabinet-ocr` ; propositions (facture brouillon, écriture de banque, rapprochement) ; validation en un clic ; alias mail entrant par dossier ; rangement du fichier dans le dossier Nextcloud du client ; détection de doublons (hash + numéro/fournisseur/montant).

#### `doosys_cabinet_portal`
Dépend : `doosys_cabinet_pieces`, `portal`, `helpdesk_mgmt`, `website`.

Routes `/my/cabinet` : accueil et situation (CA, achats, résultat provisoire, TVA estimée, échéances, honoraires dus), `/my/cabinet/pieces` (liste, dépôt multi-fichiers, photo mobile, commentaire), `/my/cabinet/saisie` (vente / achat / frais sans notion comptable → `cabinet.piece` typée + brouillon), `/my/cabinet/banque` (relevés), `/my/cabinet/documents` (déclarations, bilans, attestations produits par le cabinet), `/my/cabinet/demandes` (tickets helpdesk), messages. Motif : `odoodoosys/addons/doosys_intervention/controllers/portal.py`. Sous-domaine client : `website` par société + `dbfilter`.

#### `doosys_cabinet_gestion`
Dépend : `doosys_cabinet`, `sale_management`, `purchase`, `stock`, `account`, `account_lock_date_update`.

Activation du mode « gestion » par dossier : création des utilisateurs internes du client limités à leur société, groupes réduits, menus simplifiés, paramétrage automatique (journaux, séquences, taxes l10n_ma, modes de paiement, produits de base). Revue par le cabinet : marquage « revu », verrouillage de période, OD de correction. Extensions possibles par dossier : `point_of_sale`, `hr_expense`, `project`, `mrp` (installation à la demande).

#### `doosys_cabinet_connector`
Dépend : `doosys_cabinet_pieces`, `queue_job`.

- `cabinet.sync.endpoint` — dossier, URL, base, utilisateur technique, clé API (en variable d'environnement, référence seulement), sens (montant / descendant / les deux), fréquence, dernier passage, état.
- `cabinet.sync.job` — endpoint, horodatage, type de flux, nombre lu/créé/modifié/en erreur, détail.
- `cabinet.sync.map` — modèle, id distant, id local, hash.
Flux : voir 3.3. Pile d'extension multi-clients : un endpoint par base ; supervision groupée.

#### `doosys_cabinet_fiscal_ma`
Dépend : `doosys_cabinet`, `declaration_tva`, `declaration_is`, `ras_declaration`, `balance_doosys` (portés), `mis_builder`.

Relie `cabinet.obligation` à l'assistant de déclaration correspondant ; archive XML/PDF au dossier (visible au portail) ; contrôles : TVA collectée vs encaissée (régime encaissement, logique de `odoodoosys/scripts/compta_2026/load_entries.py`), déductible vs relevé, cohérence CPC/liasse ; gabarits `mis_builder` CGNC : Bilan actif/passif, CPC, ESG, tableau TVA.

#### `doosys_cabinet_ai`
Dépend : `doosys_cabinet_pieces`, `doosys_hr_agents` (copié depuis odoodoosys), `hr`, `hr_skills`, `mail`.

- **Agents = employés** : chaque sous-agent est un `hr.employee` de type « Agent IA » dans un département du cabinet (Tenue, Révision, Fiscal, Social, Relation client, Direction), avec utilisateur Odoo technique et droits dédiés.
- **Compétences** : `hr.skill` agentique (`skill_type_id.is_agentic`) étendue : `trigger` (planification cron, événement Odoo, message), `prompt`, `tools_allowed` (liste d'outils `cab_*`), `llm_provider`, `llm_model`, `autonomy` (`propose` / `execute_with_validation` / `execute`), `budget_mensuel`. Champs existants réutilisés : `schedule`, `run_command`, `location`, `odoo_cron_id`, `trace_ids`, `last_status`.
- **Exécution** : `doosys.agent.run.request` (demande), `doosys.agent.trace` (statut, durée, coût, résumé) réutilisés ; `cabinet.ai.proposal` (motif `mp.agent.proposal`) : action proposée, payload, dossier, validé par / rejeté par.
- `cabinet.ai.config` — moteur OCR par type de pièce, fournisseurs LLM disponibles (clés en variables d'environnement de la pile : `LLM_ANTHROPIC_KEY`, `LLM_OPENAI_KEY`, `LLM_GOOGLE_KEY`, `LLM_MISTRAL_KEY`, `OLLAMA_URL`), quotas, langue.
- Telegram : `cabinet.telegram.link` (code d'appairage, `partner_id`, `chat_id`, dossier), journal des échanges.
- Données par défaut `data/agents.xml` : les 14 agents du catalogue (section 6), désactivés, activables par cabinet ; le cabinet peut créer ses propres agents et compétences depuis la fiche employé.

#### `doosys_cabinet_tenant`
Dépend : `base`. Expose `/doo6/health` (JSON : bases, sociétés, tailles, versions des modules, files en attente) pour Tower ; marque la pile (`cabinet_code`, `stack_kind` cabinet/extension).

### 4.5 Nœud maître (Odoo 19 + Cetmix Tower) — `master/`
- Addon `doo6_tower` : `doo6.cabinet` (code, nom, sous-domaine, serveur, pile, plan, quotas, état), `doo6.client` (cabinet, mode d'implantation, sous-domaine, base, pile d'extension, Nextcloud partagé/dédié), `doo6.server` (lien `cx.tower.server`, capacité, charge), `doo6.stack` (cabinet | extension | nextcloud ; serveur ; version d'image ; santé lue sur `/doo6/health`).
- Plans de vol YAML (`master/flightplans/`) exécutés par `cetmix_tower_server` : `create_cabinet_stack`, `add_client_company`, `add_client_db`, `add_client_stack`, `add_client_nextcloud`, `backup`, `restore`, `move_to_server`, `upgrade_image`, `rotate_secrets`.
- Fusion possible avec l'offre Cetmix (hébergement SaaS plus robuste) : les piles sont des compose standards, transférables vers un serveur géré par Cetmix ou un autre Tower.

## 5. Plateforme IA du cabinet (`ai/`)

| Service | Port interne | Rôle |
|---|---|---|
| `ocr` | 8020 | FastAPI `/extract` : PDF/JPG/PNG → texte Tesseract (`fra+ara+eng`, OpenCV : redressement, binarisation) + règles (ICE, IF, dates, montants, TVA) ; option `llm` (vision pour photos) avec schéma JSON strict ; confiance par champ ; comparaison des moteurs. |
| `mcp` | 8021 | FastMCP streamable-http, outils `cab_*` (dossiers, obligations, pièces en attente, situation client, créer pièce, proposer écriture, envoyer rappel, état des synchros) ; garde-fou copié de `odoo_multidb.py` : base cible obligatoire, `VALID FIN` en production. |
| `agent` | 8022 | Exécuteur des compétences : lit les `hr.skill` actives et leur planification dans Odoo, exécute via la couche multi-LLM (`litellm` : Anthropic, OpenAI, Google, Mistral, Ollama), outils = `mcp`, écrit traces et propositions. Motif `odoodoosys/scripts/discuss_claude_runner.py` généralisé. |
| `gateway` | 8023 | Bot Telegram du cabinet (python-telegram-bot, jeton du cabinet) : appairage par code, photo/PDF → `cabinet.piece`, questions → agent « Assistant client », notifications et relances. Interface `channels/` prête pour WhatsApp (non implémenté). |

Principes : un jeu de services par pile cabinet ; clés et jetons en variables d'environnement de la pile ; aucune dépendance à `~/.hermes` ni aux clés Doosys ; coût suivi par compétence (traces).

## 6. Catalogue des sous-agents (employés « Agent IA »)

| Agent (employé) | Département | Déclencheur | Compétences | Sortie |
|---|---|---|---|---|
| Réception des pièces | Tenue | nouvelle pièce | typage, dédoublonnage, extraction OCR/LLM, rattachement dossier/période | pièce « extraite » |
| Pré-saisie comptable | Tenue | pièce extraite | imputation compte/taxe (mémoire fournisseur), facture ou écriture brouillon | proposition à valider |
| Banque | Tenue | relevé importé | rapprochement, suspens, pièces manquantes correspondantes | propositions de lettrage |
| Pièces manquantes | Relation client | hebdo + J-5 échéance | détection relevés/factures attendus, relance portail/mail/Telegram | relances, liste |
| TVA | Fiscal | mensuel/trimestriel | contrôles collectée/encaissée, déductible, préparation déclaration | brouillon + écarts |
| Échéancier fiscal | Fiscal | quotidien | alertes J-7/J-0, acomptes IS, RAS, TP, liasse | tâches, notifications |
| Révision / clôture | Révision | fin de période | cut-off, lettrage, comptes d'attente, cohérence CPC | points en suspens |
| Assistant client | Relation client | message Telegram/portail | réponses sur situation, échéances, pièces reçues, procédures ; escalade | réponse, ticket |
| Assistant gestion | Relation client | client « gestion » | aide à la saisie devis/achats/stock (motif BotCRM) | brouillons Odoo |
| Honoraires | Direction | mensuel | facturation selon lettre de mission, relances impayés | factures brouillon, relances |
| Onboarding dossier | Direction | nouveau dossier | collecte documents légaux, paramétrage, reprise de balance | dossier paramétré |
| Social / paie | Social | mensuel (lot 8) | variables de paie, CNSS, 9421 | propositions |
| Veille réglementaire | Fiscal | hebdo | LF, notes DGI/CNSS → base de connaissance | fiches, alertes |
| Supervision cabinet | Direction | quotidien | KPI retards, charge, pièces en attente, qualité d'extraction | tableau de bord, résumé |

Niveau d'autonomie par défaut : `propose` (validation humaine). `execute` réservé aux compétences sans écriture comptable (notifications, rapports).

## 7. Sécurité et données
- Multi-société stricte dans la base cabinet ; portail limité à la société du dossier ; tests automatiques des règles.
- Clés LLM, jetons Telegram, mots de passe en variables d'environnement de la pile (jamais en base) ; `cabinet.ai.config` ne stocke que des références.
- `mcp` : écriture refusée sans base cible ; `VALID FIN` en production.
- Sauvegardes par pile (PostgreSQL + filestore + Nextcloud) orchestrées par Tower ; restauration testée au lot 8.
- Journalisation : traces d'agents, journaux de synchronisation, historique des pièces.

## 8. Dépôt et environnement de développement
- Dépôt : `~/cabinetdoosys` ↔ `github.com/hichamoub/cabinetdoosys` (clé `~/.ssh/cabinetdoosys_deploy`, alias `github-cabinetdoosys`). Push après chaque commit.
- Dev : VPS actuel (7,7 Go RAM dont 5,1 utilisés, 18 Go libres) → une pile cabinet de dev allégée (`mem_limit` 1,2 Go, 1 worker) ; maître Tower allégé ; production sur serveurs dédiés.
- Récupération des packs Doosys : API GitLab avec `GITLAB_COM_TOKEN` (`~/testclaued/.env`), motif `testclaued/deploy/gitlab/gitlab_sync.py`.

## 9. Lots et livrables

| Lot | Contenu | Livrable vérifiable |
|---|---|---|
| 0 Socle | dépôt ; images `doo6/odoo20`, `doo6/ocr`, `doo6/ai` ; compose cabinet / extension / nextcloud client / traefik ; pile de dev `cab-demo` ; `ETAT-AVANCEMENT.md` | `demo.doo6.ma` répond, base avec l10n_ma, Nextcloud joignable, services IA « healthy » |
| 1 Communautaire | copie OCA 20.0 ; portages 19→20 ; `oca/SOURCES.md` ; retrait Enterprise | installation sans erreur, tests OCA au vert |
| 2 Cœur | `doosys_cabinet`, `custom_company_ma` porté, `doosys_cabinet_tenant` | 3 dossiers démo, échéancier 12 mois, dashboard |
| 3 Pièces + OCR | `doosys_cabinet_pieces`, `ocr` (Tesseract puis LLM), mail entrant, Nextcloud par client | 10 pièces extraites ; comparaison des moteurs ; fichiers rangés par client |
| 4 Portail | `doosys_cabinet_portal`, sous-domaine client | parcours client complet ; isolation A/B ; `clienta.doo6.ma` |
| 5 Fiscal MA | portages `declaration_tva`, `declaration_is`, `ras_*`, `balance_doosys` → mis_builder ; `doosys_cabinet_fiscal_ma` | XML TVA et IS sur dossier démo ; obligations clôturées ; documents au portail |
| 6 Gestion + connecteur | `doosys_cabinet_gestion`, `doosys_cabinet_connector`, `extension.yml` | client « gestion » saisit, cabinet verrouille ; pile d'extension à 2 bases synchronisée dans les deux sens ; 20 factures importées depuis la base `demo` d'odoodoosys |
| 7 Plateforme IA | `doosys_cabinet_ai` (agents-employés), `mcp`, `agent` multi-LLM, `gateway` Telegram ; 6 premiers agents | fiches employés avec compétences et traces ; photo Telegram → pièce ; relances → propositions validées ; bascule Anthropic → Ollama depuis la compétence |
| 8 Maître Tower + paie | Odoo 19 + Cetmix Tower + `doo6_tower` + plans de vol ; paie/9421 portés ; sauvegarde/restauration ; migration de serveur | 2e cabinet provisionné sur un autre serveur en 1 action ; client déplacé en pile d'extension ; bulletin et 9421 ; restauration testée |

## 10. Vérification de bout en bout (fin de v1)
1. Depuis Tower : cabinet `test` sur le serveur de dev → `test.doo6.ma`, connexion associé.
2. Dossiers A (dépôt), B (gestion), C (base dédiée), D (pile d'extension), E (externe → base `demo` d'odoodoosys) ; Nextcloud dédié pour D.
3. A : 5 PDF + 2 photos au portail, 1 photo par Telegram → extraction Tesseract puis +LLM, validation, écritures, situation au portail, fichiers dans Nextcloud A.
4. B : produit, devis, facture, réception ; le collaborateur voit tout, verrouille le mois ; B ne modifie plus.
5. C, D, E : import factures/paiements ; journal sans erreur ; D déplacé de serveur par Tower, synchro reprend.
6. Clôture : obligations TVA A–E « déposées » avec XML ; IS et 9421 sur B.
7. Sécurité : A sans accès à B/C ; `mcp` refuse l'écriture sans base / VALID FIN ; aucune clé LLM en base.
8. Multi-LLM : même pièce extraite avec Anthropic puis Ollama, résultats comparés.
9. Sauvegarde/restauration de `test` depuis Tower ; charge mémoire mesurée.

## 11. Risques et points ouverts
- Capacité du VPS actuel : dev allégé ; production sur serveurs dédiés à prévoir.
- Cetmix Tower : 19.0 seulement → maître en Odoo 19 ; revoir à la sortie d'une 20.0.
- Portages OCA 19→20 : 15 à 20 modules ; les plus lourds : `account_financial_report`, `account_reconcile_oca`, `queue_job`.
- `balance_doosys` : bascule `documents_spreadsheet` → `mis_builder` à confirmer avec l'auteur côté Doosys.
- DNS `doo6.ma` : accès registrar/API DNS pour le wildcard et Let's Encrypt (utilisateur).
- Clés LLM par cabinet ; Ollama local exige un serveur adapté (GPU ou CPU costaud).
- Jeton Telegram : un bot par cabinet (BotFather), créé à l'onboarding.
- Paie marocaine : périmètre lourd, dernier lot ; dépend de la qualité du pack `payroll` 18.
