# État d'avancement — plateforme experts-comptables doo6.ma

Dernière mise à jour : 2026-12-13 nuit (session Claude Code), lot 0 terminé. Lire d'abord `docs/CONCEPTION.md`, puis ce fichier.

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
- Lot 1 — Communautaire : rien de commencé (copie OCA 20.0, portages 19→20, `oca/SOURCES.md`).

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
- Confirmer avec l'auteur de `balance_doosys` la bascule `documents_spreadsheet` → `mis_builder`.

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
