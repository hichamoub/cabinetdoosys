# État d'avancement — plateforme experts-comptables doo6.ma

Dernière mise à jour : 2026-12-13 fin d'après-midi (session Claude Code), lot 5 terminé, lot 6 entamé (gestion). Sections datées en bas de fichier, la plus récente en dernier. Lire d'abord `docs/CONCEPTION.md`, puis ce fichier.

## Fait
- 13/12 : vérification de l'existant (aucun projet cabinet comptable ; packs fiscaux Doosys trouvés sur GitLab : `doosys1/balance_doosys`, `doosys1/ras`, `doosys_commun/teledeclaration`).
- 13/12 : conception validée (`docs/CONCEPTION.md`), décisions consignées (`docs/decisions/2026-12-13-choix-fondateurs.md`).
- 13/12 : dépôt créé, arborescence, clé de déploiement `~/.ssh/cabinetdoosys_deploy` (alias SSH `github-cabinetdoosys`).

- 13/12 : **lot 0 Socle terminé** — images `doo6/odoo20:dev` (3,5 Go), `doo6/ocr:dev` (1,6 Go), `doo6/ai:dev` (0,8 Go) ;
  compose `cabinet.yml` (profils nextcloud, ai), `extension.yml`, `nextcloud-client.yml`, `traefik.yml` ; scripts
  `new-stack.sh`, `stack.sh`, `init-db.sh`, `ai-user.sh` ; pile de dev **demo** (`deploy/stacks/demo/.env`, hors git) :
  Odoo 127.0.0.1:8169 (base `demo`, société « Cabinet Démo », MA/MAD, fr_FR), Nextcloud 127.0.0.1:8180 (installé, Redis),
  ocr :8120, mcp :8121 (outils cab_list_databases, cab_health, cab_read), agent :8122, gateway :8123 (veille, pas de jeton).
  Vérifié : OCR Tesseract sur une facture de test (confiance 0,92, ICE/numéro/date/HT/TTC/taux extraits), appel MCP
  `cab_health` et `cab_read` via streamable-http, utilisateur technique `cab-ai` + clé API (groupe « doo6 Assistant IA »).
  Mémoire de la pile complète : ~0,5 Go.

## En cours
- Lot 5 (fiscal MA) : modules copiés en 18.0 non portés ; lot 6 : `doosys_cabinet_gestion` écrit, non testé. Voir la dernière section.

## Pièges rencontrés (Odoo 20 / images)
- `--without-demo` est booléen depuis 19.0 (`--without-demo=all` → avertissement).
- Clé API : scope **exactement `rpc`** (la vérification fait `scope = 'rpc'`), date d'expiration obligatoire, durée bornée par
  `api_key_duration` des groupes de l'utilisateur (1 jour par défaut) → groupe dédié à 3650 jours (`ai-user.sh`).
- `addons_path` : un dossier sans module est « invalid … skipped » (sans gravité tant que `oca/` et `addons/` sont vides).
- Image Nextcloud : l'installateur ne crée pas la base PostgreSQL → service one-shot `nc-dbinit` dans `cabinet.yml`.
  Si l'auto-installation a déjà échoué (« Installing of nextcloud failed! »), installer avec `occ maintenance:install`
  (voir deploy/README.md) ; sur une pile neuve l'auto-installation suffit.
- `docker compose config --quiet` renvoie 1 à cause d'un avertissement : valider sans `--quiet`.

## Reste à faire (ordre)
Lot 0 Socle → 1 Communautaire → 2 Cœur → 3 Pièces + OCR → 4 Portail → 5 Fiscal MA → 6 Gestion + connecteur → 7 Plateforme IA → 8 Maître Tower + paie. Détail et livrables : `docs/CONCEPTION.md` § 9.

## Points en attente de l'utilisateur
- Accès DNS `doo6.ma` (wildcard, Let's Encrypt).
- Confirmer avec l'auteur de `balance_doosys` la bascule `documents_spreadsheet` → `mis_builder` (faite, 19 tests ; voir les
  doutes métier listés dans `docs/portage/2026-12-13-lot5-balance-is.md` : Net = Brut + |amort.|, Résultat courant = III + V,
  6 cellules N-1 alignées sur N).
- `declaration_tva` : un `rd` par facture au premier taux de taxe, factures non payées en régime encaissement → à valider métier.
- `ras_*` : règles de retenue (taux, assiette, paiements partiels) non validées par un fiscaliste.

## Commandes utiles
```bash
cd ~/cabinetdoosys
deploy/scripts/stack.sh demo ps | logs -f odoo | up -d | down       # pile de dev
deploy/scripts/init-db.sh demo <base> "<Société>"                   # nouvelle base (l10n_ma, fr_FR)
deploy/scripts/ai-user.sh demo <base>                                # utilisateur cab-ai + clé API → .env, redémarre l'IA
docker build -f deploy/images/odoo20/Dockerfile -t doo6/odoo20:dev . # reconstruire une image (ocr, ai idem)
curl -s http://127.0.0.1:8121/health ; curl -s http://127.0.0.1:8120/health
```

## 2026-12-13 nuit — lot 1 (suite) et lot 2 (cœur) : point d'arrêt (limite d'usage atteinte)

- **Lot 1** : 36 modules communautaires installés sur `demo` et committés (497d60c). Les 19 portages 19.0/18.0 → 20 (mis_builder ×3, account_financial_report, banque/lettrage ×6, clôture/immos/fs_folder ×9) ont été **commencés par 4 agents parallèles et interrompus** par la limite d'usage : les dossiers `oca/<module>` existent mais sont **partiels et non committés** (ne pas les installer tels quels). À reprendre module par module : `scripts/oca_19_to_20_convert.py oca <modules>` puis `odoo20_owl3_port.py`, test sur base dédiée (`port_a`…`port_d`, à supprimer ensuite), puis ORIGINS.json + `scripts/oca_sources.py`.
- **Lot 2** : `addons/doosys_cabinet` (dossiers, types d'obligations MA ×13, échéancier généré, tâches projet, groupes Collaborateur/Chef/Associé, identifiants ICE natif + IF/RC/CNSS/TP, tableau de bord Owl 3, cron) et `addons/doosys_cabinet_tenant` (`/doo6/health`, `/doo6/inventory` avec jeton) : installés sur `cab_core` et `cab_demo`, **6 tests au vert**. Reste : vérifier le chargement des données de démo (`demo/cabinet_demo.xml` : 3 dossiers dépôt/gestion/base dédiée ; sur `cab_demo` aucun dossier n'apparaît → à diagnostiquer), tester le dashboard dans le navigateur et `/doo6/health`, puis commit.
- Pièges Odoo 20 relevés : `res.groups.users` → `user_ids` ; `<group string=…>` interdit dans une vue search (utiliser `<group>` nu) ; un `fields.Selection` de mois est une chaîne (`int()` avant arithmétique) ; champs calculés stockés et non stockés doivent avoir des méthodes compute distinctes ; un second processus `odoo` dans le conteneur doit recevoir `--no-http` (port 8069 pris).
- Bases de test à nettoyer : `cab_core`, `cab_demo`, `port_a`, `port_b`, `port_c`, `port_d`.

## 2026-12-13 matin — lots 1, 2, 3

- **Lot 1** : 13 des 19 portages terminés et committés : mis_builder ×3 (125 tests), account_financial_report (30 tests, 6 rapports PDF/XLSX), clôture/immos/numérotation/fs_folder ×9 (125 tests, dossier WebDAV créé dans Nextcloud). **Reste le groupe C** (banque/lettrage : account_statement_import_file, _sheet_file, _ofx, account_reconcile_oca, account_reconcile_model_oca, account_mass_reconcile), agent en cours sur `port_c`. Pièges consolidés dans `docs/portage/PIEGES-ODOO20-doo6.md`.
- **Lot 2** terminé : démo chargée (`--with-demo` obligatoire) = 3 dossiers (dépôt, gestion, base dédiée), 278 échéances, 192 tâches, 2 sociétés clientes avec plan comptable MA. Tableau de bord Owl 3 natif (`cabinet_dashboard`). Reste à vérifier dans un navigateur.
- **Lot 3** : `doosys_cabinet_pieces` committé (5291b50). Testé de bout en bout sur la pile demo : facture image → service `ocr` (Tesseract, confiance 0,93, ICE/IF/n°/date/HT/TTC/taux) → fournisseur créé avec ICE → facture fournisseur brouillon 1 800 MAD → doublon détecté → comptabilisée → mémoire d'imputation reprise sur la 2e pièce ; alias mail `pieces-d0001@…` → une pièce par pièce jointe + jobs `queue_job` ; archivage Nextcloud `Clients/D0001 Atlas Négoce/2026/11/achat/…` via `fs.storage` WebDAV (code `nextcloud`, paramètre `doo6.pieces.storage_code`). 8 + 8 tests au vert (`cab_test`).
  - Image `doo6/odoo20:dev` reconstruite avec `server_wide_modules = base,web,queue_job` + section `[queue_job]` (canaux `root:2,root.cabinet:1`) : **recréer le conteneur odoo** (`deploy/scripts/stack.sh demo up -d odoo`) une fois le groupe C fini, puis vérifier que les jobs « Extraction / Archivage » passent à `done`.
  - Mise en service par cabinet : créer le `fs.storage` WebDAV (code `nextcloud`), un `mail.alias.domain`, régler Configuration → Pièces cabinet (URL OCR, moteur, archivage). À scripter dans `deploy/scripts/` (lot 4/7).
- Bases : `cab_demo` (démo, à jour), `cab_test` (tests, supprimable), `port_c` (agent C) ; `cab_core` supprimée.

## 2026-12-13 ~04:30 UTC — point avant pause éventuelle

- Lots 0 → 4 terminés, committés et poussés (dernier : 68ee72b, portail client).
- Lot 1 : reste le groupe C (banque/lettrage, 6 modules) — agent en cours, dossiers `oca/account_*reconcile*`, `oca/account_statement_import_*` **non committés, partiels**.
- Lot 5 : 3 agents en cours → `addons/declaration_tva`, `addons/ras_*`, `addons/doosys_fiscal_ma_etats` (non committés tant que le rapport n'est pas rendu).
- Lot 6 : `addons/doosys_cabinet_gestion` écrit (revue de période, verrouillage, utilisateurs client, 3 tests) mais **pas encore installé ni testé** ; connecteur non commencé.
- Pile demo : conteneur odoo recréé sur l'image avec queue_job ; bases `demo`, `cab_demo` (démo complète + portail, utilisateur karim@…), `cab_test` (tests), `port_c/e/f/g` (agents).
- Reprise : lire ce fichier, vérifier les rapports des agents (ou relancer les portages module par module), installer/tester `doosys_cabinet_gestion` sur `cab_test`, puis connecteur (lot 6), IA (lot 7), maître Tower + paie (lot 8).

## 2026-12-13 après-midi — lot 1 terminé (groupe C banque / lettrage)

- **Lot 1 terminé** : les 6 modules du groupe C (`account_statement_import_file`, `_sheet_file`, `_ofx`, `account_reconcile_model_oca`,
  `account_reconcile_oca`, `account_mass_reconcile`) sont portés, **136 tests au vert** (`--test-tags` restreint aux 6 modules), inscrits
  dans `oca/ORIGINS.json` / `SOURCES.md` (55 modules tiers). Origines : account-reconcile 19.0 (reconcile_oca) et 18.0 (model_oca,
  mass_reconcile : pas de 19.0), bank-statement-import 19.0.
- **Widget de lettrage Owl 3 vérifié dans un vrai navigateur** (Playwright sur l'hôte, `scripts/ui_check_reconcile.py`, base `port_c`
  avec démo + `l10n_generic_coa`) : kanban des lignes, formulaire de lettrage, badges de modèles (ligne « Bank Fees » ajoutée par onchange),
  lettrage avec une facture choisie dans la liste, remise à zéro, onglet Manual operation, vues mass reconcile / historique, assistant
  d'import, modèles de lettrage : 0 erreur JS, 0 erreur serveur, 2 lignes lettrées (9 → 7). Les tests JS hoot d'OCA ne tournent pas dans
  l'image (pas de Chrome) : ce script les remplace.
- **Cohabitation** : les 55 modules d'`oca/` installés ensemble sur `port_c` (131 modules au total) sans erreur ; vues de lettrage
  rechargées ensuite sans erreur.
- Pièges ajoutés dans `docs/portage/PIEGES-ODOO20-doo6.md` (badges_selection many2one, parseDate, review_state, Registry, account_number,
  BinaryValue, `active_id` des actions de lettrage, `--test-tags`, tests JS ignorés).
- Accès de test (tailnet uniquement, Tailscale Serve) : `https://vps-c96a8b1b.tail6dd455.ts.net:10169/web/login?db=cab_demo`
  (désactiver : `sudo tailscale serve --https=10169 off`). Le VPS ne peut pas exposer 80/443 (Nextcloud AIO).
- Bases : `port_c` supprimée après vérification ; restent `demo`, `cab_demo`, `cab_test`.

### Reprise (ordre)
1. Lot 5 Fiscal MA : porter `addons/declaration_tva`, `ras_configuration_fiches`, `ras_declaration`, `ras_payment` (copies 18.0 non
   committées, `installable=False` tant que la version reste 18.0), écrire `doosys_fiscal_ma_etats`, bascule `balance_doosys` → mis_builder.
2. Lot 6 : installer/tester `doosys_cabinet_gestion` sur `cab_test`, puis `doosys_cabinet_connector` + `extension.yml`.
3. Lot 7 IA (le conteneur `mcp` de la pile demo est marqué unhealthy : à regarder en ouvrant le lot), lot 8 Tower + paie.

## 2026-12-13 fin d'après-midi — lot 5 terminé, lot 6 entamé, correctifs transverses

- **Lot 5 Fiscal MA terminé** (3 agents en parallèle, vérifiés par rejeu des tests) :
  - `addons/declaration_tva` (SIMPL-TVA, ZIP XML, 7 tests), `addons/ras_configuration_fiches` + `ras_payment` + `ras_declaration`
    (retenues à la source au paiement + fichier de déclaration, 22 tests), `addons/balance_doosys` + `balance_doosys_demo` (Bilan
    actif/passif, CPC, ESG, T04 CGNC sur **mis_builder**, 206 KPI générés depuis `cgnc_rubriques.py`, PDF/XLSX, 13 tests) et
    `addons/declaration_is` (liasse SIMPL-IS lue dans mis_builder, 6 tests). Comptes rendus : `docs/portage/2026-12-13-lot5-*.md`.
  - **Pont `doosys_cabinet_fiscal_ma`** (auto-install) : les types d'obligation TVA_M / TVA_T / RAS_M / IS_LIASSE portent l'action de leur
    assistant ; « Préparer la déclaration » sur une obligation ouvre l'assistant **pré-rempli** (société, période, régime du dossier,
    factures de la période) ; le fichier généré (ZIP) est attaché à l'obligation, qui passe « En cours », avec boutons d'accès aux
    déclarations. 5 tests ; **vérifié dans le navigateur sur `cab_demo`** (Playwright) : TVA novembre 2026 d'Atlas Négoce générée et
    confirmée, obligation en cours avec PJ ; assistant liasse IS pré-rempli sur l'exercice 2026.
  - Non porté : `custom_company_ma` (l'IF vient de `res.partner.ma_if`). `doosys_fiscal_ma_etats` prévu au § 9 n'a plus d'objet :
    les états sont ceux de `balance_doosys`.
- **Lot 6 (partie gestion)** : `doosys_cabinet_gestion` testé (3 tests) et installé sur `cab_demo`. Reste le connecteur
  `doosys_cabinet_connector` + `extension.yml`.
- **Correctifs transverses** :
  - Sécurité : les lignes `ir.access` « base.group_user + domaine société » ouvraient cabinet.dossier / obligation / pièce / revue à tous
    les internes (les droits sont l'union des lignes). Supprimées, domaine reporté sur les lignes des groupes du cabinet (de18716).
  - MCP (`doo6/ai`) : avec plusieurs bases, `/jsonrpc` renvoie 404 sans en-tête `X-Odoo-Database` → ajouté dans `odoo_rpc.py` ;
    `/health` OK (liste des bases hors `nextcloud`).
  - **Dépôt** : `.gitignore` ignorait tous les dossiers `data/` et `static/src/` des modules (0 fichier de données versionné jusqu'à
    e0fb696). Règles limitées à la racine, 216 fichiers ajoutés. Un clone antérieur ne pouvait pas installer les modules.
  - `ras_payment` : taxes RAS créées par fonction pour chaque société à plan comptable (le XML sur `base.main_company` échouait sur
    base vierge : `country_id` obligatoire). Installation complète vérifiée sur base vierge (`-i l10n_ma,doosys_cabinet_fiscal_ma`).
  - Portail : zone de dépôt portée de `publicWidget` (disparu en 20) vers `@web/public/interaction`.
- **Autre session Claude en parallèle** (« Tâches en cours ») : ses agents extraient les identifiants marocains dans un module socle
  `doosys_ma_identifiers` (dont dépendront `declaration_tva`, `declaration_is`, `ras_configuration_fiches`, `doosys_cabinet`) et
  portent la paie OCA (`oca/payroll*`, lot 8). Non committé à l'heure de cette note ; `test_04` de declaration_tva doit recevoir le
  groupe `group_cabinet_chef` (message envoyé).
- Bases : `demo`, `cab_demo` (admin / admin ; modules cabinet + gestion + fiscal installés), `cab_test` ; bases `port_*` supprimées.

### Reprise (ordre)
1. Lot 6 : `doosys_cabinet_connector` + `extension.yml` (synchro 2 bases, 20 factures importées depuis l'Odoo `demo` d'odoodoosys).
2. Lot 7 Plateforme IA (service `mcp` réparé ; outils cabinet à écrire), lot 8 Tower (+ paie en cours côté autre session).

## 2026-12-13 soir — lot 8 (partie paie) : modules portés et testés

- **OCA/payroll 20.0 et OCA/l10n-morocco 20.0 sont vides** → `oca/payroll` + `oca/payroll_account` portés depuis la 19.0 (déjà sur
  `hr.version`). Le `payroll` Doosys 18 est un instantané OCA 18.0.1.4.0 **sans modification** : pas de module `payroll_doosys`.
- Portés dans `addons/` : `infos_employe` 20.0.1.0.0 (CIN / IF / CNSS employé), `hr_parametrage` 20.0.1.0.0 (barèmes IR LF 2025,
  charges de famille, frais pro, ancienneté, CNSS/AMO ; **structure salariale `PAIE_MA` ajoutée** — l'originale n'existait que dans la
  base de test Doosys), `rapport_9421` 20.0.2.0.0 (état 9421 en `ir.actions.report` A4 paysage, IF via `partner.ma_if` sans dépendance
  dure sur le module d'identifiants).
- **54 tests au vert** sur `port_paie` (27 payroll, 16 payroll_account, 4 hr_parametrage, 1 infos_employe, 3 rapport_9421), PDF
  bulletin / détail / registre / 9421 rendus et relus. Base `port_paie` supprimée.
- Pièges Odoo 20 ajoutés (congés : `hr.leave.type` → `hr.work.entry.type`, `list_leaves` disparu, `Intervals & ` garde la charge utile
  de gauche, `calendar.tz`/`attendance.name` supprimés, `get_param` → `get_bool`, `res.bank` supprimé, sémantique `ir.access` sans groupe
  = restriction). Détails : `docs/portage/2026-12-13-lot8-paie.md`.
- **Reste (paie)** : règles MA à valider par le cabinet (IR, frais pro, CNSS/AMO, ancienneté ; part patronale, heures sup, absences non
  couvertes), structure `PAIE_MA` par société (aujourd'hui `base.main_company`), comptes comptables des règles, déclarations CNSS /
  SIMPL-IR, vérification à l'écran. Partie « maître Tower » du lot 8 non commencée.

## 2026-12-13 ~15:45 UTC — PAUSE demandée par l'utilisateur (lot 6 connecteur en cours)

- `addons/doosys_cabinet_connector` **écrit mais non terminé, installé nulle part** (ni cab_demo ni cab_test) : modèles
  `cabinet.sync.endpoint` / `.job` / `.map`, client JSON-RPC (`X-Odoo-Database`, Odoo 16 → 20), 12 flux (6 montants, 6 descendants),
  queue_job (canal `root.cabinet_sync`, fonction `run_direction`), cron 30 min, vues, menu, bouton sur le dossier, alerte dashboard,
  tests avec un client « distant » local (`tests/common.py`, seconde société = Odoo du client).
- **Tests : 1 OK / 3 KO sur 4** (`-i l10n_ma,doosys_cabinet_connector --test-tags /doosys_cabinet_connector`, base `port_j` supprimée) :
  1. `up_attachments` : `Invalid field 'datas' on 'ir.attachment'` → en Odoo 20 lire le contenu autrement (`raw` n'est pas lisible
     en RPC ; vérifier `fields_get` de ir.attachment, sinon `/web/content/<id>` avec session).
  2. `down_partners` : le tiers validé n'est pas créé chez le client → lire le `log` de l'exécution `down_partners` (erreur par
     enregistrement consignée, le test a été durci pour l'afficher).
  3. `test_04` : 6 écritures lues au lieu de 4 → l'exclusion `payment_id` / `statement_line_id` du flux `up_moves` ne s'applique pas
     (vérifier `client.fields('account.move')` du client local) ; attendu : 3 créées + 1 erreur.
- Après les tests : installer sur `cab_demo`, relier un vrai Odoo (`demo` d'odoodoosys, admin/admin, conteneur `odoo20` sur le réseau
  `doosys-net` : `docker network connect doosys-net doo6-demo-odoo` le temps du test), importer les 20 factures (critère § 9), puis
  `extension.yml` (RAM VPS limite : ~2,2 Go disponibles ; une 2e base dans la même pile reproduit la mécanique).
- Autre session Claude : lot 5 identifiants (350d74d) et **lot 8 paie** (1f6cebd, 1703f03) poussés ; `doosys_cabinet` mis à jour sur
  cab_demo et cab_test (doosys_ma_identifiers installé). Reste pour le lot 8 : Tower (maître).

## 2026-12-18 — pile demo déplacée de 141.95 vers doo6 (158.69.27.163)

- Code, `.env`, images `doo6/*:dev`, bases (`demo`, `cab_demo`, `cab_test`, `nextcloud`) et volumes (`odoo-data`, `nc-data`) copiés ;
  contrôles : mêmes nombres de modules, connexion admin cab_demo/cab_test, pièce jointe téléchargée, Nextcloud `files:scan` sans erreur,
  services IA `/health` ok. Pile supprimée du 141 (accès Tailscale 10169 retiré).
- Accès : https://demo.doo6.ma (sélecteur de base ; `web.base.url` = cette URL, gelée) et https://nc.demo.doo6.ma. Détails, sauvegarde
  et Tower : `deploy/README.md` § Production.
- Pièges de restauration : créer `unaccent` et `pg_trgm` puis `ALTER FUNCTION public.unaccent(text) IMMUTABLE` AVANT `pg_restore`
  (sinon les index de recherche échouent) ; ne pas utiliser `--no-owner` pour `nextcloud` (tables au rôle `oc_admin`).
- Constat (déjà vrai sur le 141) : aucun `fs.storage` dans les 3 bases et l'utilisateur Nextcloud `odoo` (`NEXTCLOUD_ODOO_USER`)
  n'existe pas → l'archivage des pièces dans Nextcloud n'est pas en service sur cette pile.
