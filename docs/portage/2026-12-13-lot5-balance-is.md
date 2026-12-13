# Lot 5 — Portage Odoo 18 → Odoo 20 : `balance_doosys` (Bilan / CPC) et `declaration_is` (liasse SIMPL-IS) (2026-12-13)

Demande : bascule communautaire des modules Doosys Bilan / CPC marocain (CGNC) et liasse IS, en
remplaçant le tableur Enterprise (`documents_spreadsheet`, `spreadsheet_account`) par OCA
`mis_builder` (déjà porté dans `oca/`). Base de test `port_g` (conteneur `doo6-demo-odoo`).

**La bascule `documents_spreadsheet` → `mis_builder` reste à confirmer par l'auteur d'origine**
(la formule de tableur `BALANCE_DOOSYS` et le classeur modifiable dans Documents disparaissent au
profit de gabarits mis_builder paramétrables dans Comptabilité → Configuration → MIS Builder).

## Modules livrés (`addons/`)

| Module | Version | Dépendances | Rôle |
|---|---|---|---|
| `balance_doosys` | 20.0.3.0.0 | `account`, `l10n_ma`, `mis_builder` | gabarits `mis.report` CGNC (Bilan actif, Bilan passif, CPC, ESG, T04), assistant Bilan / CPC / ESG, service `balance.doosys.cgnc` |
| `balance_doosys_demo` | 20.0.3.0.0 | `balance_doosys`, `l10n_ma` | écritures d'une PME marocaine sur N-1 et N + états CGNC des deux exercices |
| `declaration_is` | 20.0.3.0.0 | `account`, `balance_doosys`, `doosys_cabinet` | liasse SIMPL-IS (XML + ZIP), historique |

Plus aucune référence à `spreadsheet*`, `documents*` ni `custom_company_ma`. L'identifiant fiscal
vient de `company.partner_id.ma_if` (`doosys_cabinet`).

## Architecture retenue

### Une table, deux consommateurs : `balance_doosys/cgnc_rubriques.py`

Les préfixes de comptes des états CGNC vivent dans **une seule table Python** (`STATEMENTS`),
construite cellule par cellule depuis le gabarit de tableur 18.0 (`rapports_bilan_cpc.json`,
extrait par `tools/extract_template.py`) :

- un **état** = feuille du tableur (`ba` Bilan Actif, `bp` Bilan Passif, `cpc`, `esg` = T05,
  `t04`), avec son identifiant de tableau DGI (2, 1, 6, 32, 11), ses sous-KPI, la
  correspondance **colonne du tableur → (période N / N-1, sous-KPI)** et ses lignes ;
- une **ligne** = KPI mis_builder dont le code reprend le numéro de ligne du tableur (`ba8`,
  `bp18`, `cpc10`, `esg30`, `t04_20`) ; l'expression est en syntaxe mis_builder :
  `balp[211%]` = variation débit − crédit des comptes 211* sur la période de la colonne,
  écritures comptabilisées = exactement `BALANCE_DOOSYS("211", année)`. Les références entre
  lignes se font par code (`ba8 + ba9 + ba10`, `cpc18.total - cpc27.total`).

Consommateurs :

1. `tools/gen_mis_report_xml.py` **génère** `data/mis_report_cgnc.xml` (5 `mis.report`,
   6 sous-KPI, 206 KPI, expressions). Le test `test_xml_a_jour` échoue si le XML n'est pas
   régénéré après modification de la table ; `test_gabarits_installes` compare les
   enregistrements installés à la table.
2. `balance.doosys.cgnc` (modèle abstrait) : `get_or_create_instance(code, société, du, au)`
   crée ou réutilise un `mis.report.instance` (clé `cgnc_key` = `état:société:début:fin`,
   champ ajouté sur `mis.report.instance`) avec les colonnes N et N-1 en dates fixes ;
   `compute_kpi_values` lit la `KpiMatrix` (`_compute_matrix()`) ; `get_statement_values`
   traduit les **cellules du tableur d'origine** (`C8`, `F55`…, clés de `mapping_dgi.py`) en
   (KPI, période, sous-KPI). `declaration_is` ne connaît donc ni les préfixes ni mis_builder.

### Colonnes mis_builder par état

| État | Sous-KPI | Colonne N | Colonne N-1 |
|---|---|---|---|
| Bilan actif | brut, amort, net | les trois | filtre `net` (`period.subkpi_ids`) |
| Bilan passif | — | valeur | valeur |
| CPC | propres, precedents (comptes …8), total | les trois | filtre `total` |
| ESG (T05) | — | valeur | valeur |
| T04 | — | « fin d'exercice » (N) | « début d'exercice » (N-1) + colonne de comparaison `cmpcol` « Acquisitions (fin − début) », `compare_method = diff` |

Les lignes de résultat du CPC (III, VI, VII…) n'ont qu'un total : KPI `multi` avec
`AccountingNone` dans les sous-KPI propres / précédents. Les en-têtes de section sont des KPI
`AccountingNone` (rendu vide) stylés.

### Assistant et liasse

- `bilan.cpc.wizard` : société, exercice (défaut : dernier exercice clos d'après
  `res.company.compute_fiscalyear_dates`), cases par état ; **Ouvrir** (liste des instances
  ou aperçu direct si un seul état), **PDF** (`mis_builder.qweb_pdf_export`, toutes les
  instances dans un PDF, paysage), **XLSX** (`mis_builder.xls_export`, une feuille par état).
  Menu Comptabilité → Rapports → États CGNC (+ « États générés »).
- `declaration_is` : `XmlGenerator` inchangé dans sa structure (tableaux 2, 1, 6, 11, 32 dans
  cet ordre, `ValeursTableau` / `ValeurCellule` / `codeEdi` / `valeur` à deux décimales, ZIP) ;
  `_fill_tableau` appelle `balance.doosys.cgnc.get_statement_values`. L'exercice est transmis
  en dates (plus en année civile) ; N-1 = dates − 1 an. `spreadsheet_reader.py` supprimé.
  `doosys_fetch_debit_credit` est conservé (filtre société, ORM) pour les contrôles croisés.

## Ce qui change par rapport aux sources 18.0

- Plus de tableur : plus de formule `BALANCE_DOOSYS`, plus de plugin JS, plus de modèle
  `spreadsheet.template` ni de migration `18.0.2.1.0` ; les feuilles T04 / T05 deviennent les
  états `t04` / `esg`.
- Multi-société : les états et la liasse sont calculés **par société** (mis_builder filtre les
  comptes par `company_ids` et les écritures par société). La version 18.0 comparait le code du
  compte de la société 1 (`code_store->>'1'`) sans filtrer les écritures (limite notée dans son
  README).
- Exercice : dates de début / fin (exercice décalé possible) au lieu de l'année civile.
- Cellules **N-1 dont la formule différait de la formule N** dans le tableur 18.0
  (`cgnc_rubriques.DIVERGENCES`) : mis_builder évalue la même expression dans chaque colonne,
  la formule N l'emporte — Bilan passif D22 (131 → 135) et D25 (141 → 148), CPC G37 (631 → 633),
  G39 (639 sur N → 6398 sur N-1), E58 (7588 lu sur N-1 → sur N), Bilan actif D10/E10 (signe de
  l'amortissement des primes de remboursement harmonisé sur les autres lignes).
- `declaration.is.history` : `name_get` → `_compute_display_name`, dates de l'exercice
  ajoutées ; la pièce jointe ZIP est rattachée à l'historique (et non à l'assistant transitoire).
- Droits : `security/ir.access.csv` (format Odoo 20), assistant ouvert au groupe
  `account.group_account_user` ; les instances mis_builder sont créées en `sudo` (le groupe
  comptable n'a que la lecture sur `mis.report.instance` dans mis_builder).

## Formules d'origine douteuses — signalées, **non modifiées** (`cgnc_rubriques.DOUTES`)

1. **Bilan actif, Net = Brut + |amortissements|** (E8..E56, F8..F56) : `D = -solde(28xx/29xx/39xx)`
   est positif quand ces comptes sont créditeurs, et `E = C + D`, `F = brut - solde` ; le CGNC
   attend Net = Brut − amortissements. Conséquence : total actif = total passif + 2 × amortissements
   dès qu'un compte 28/29/39 est mouvementé (vérifié par `test_bilan_passif`). Correction prête :
   drapeau `NET_EQUALS_BRUT_MINUS_AMORT = True` puis régénérer le XML — à décider par l'auteur.
2. **CPC F42 / G42 (VII Résultat courant) = III + V** (résultat d'exploitation + charges financières)
   au lieu de III + VI ; se propage à XI, XIII et aux codes DGI 11336–11339, 11411–11424. La ligne
   XVI (total produits − total charges) reste juste.
3. CPC E36 : « exercices précédents » des charges d'intérêts lit 6338 (au lieu de 6318) ; F39 lit
   6398 au lieu de 639 ; F65 lit 6598 au lieu de 659 (colonne « propres » à 0 sur ces lignes).
4. Bilan passif : 111 inclut 1119, compté une seconde fois à la ligne 9 ; trésorerie passif
   (552/553/554) lue sans inversion de signe.
5. T05 E41 : reprises non courantes lisent 757 / 75963 / 7597 ; E38 : 659 − 65963.
6. Rappel 18.0 : les colonnes lisent la **variation** de l'exercice (pas le solde cumulé) ; le
   Bilan et le T04 supposent les à-nouveaux passés au premier jour de l'exercice ; les
   « acquisitions » T04 = variation N − variation N-1 n'ont de sens qu'à cette condition.

## Tests

Commande : `odoo -d port_g -u balance_doosys,declaration_is --test-enable --test-tags /balance_doosys,/declaration_is --stop-after-init --http-port=8571 --gevent-port=8574 --log-level=info`

**19 tests, 0 échec, 0 erreur** (`0 failed, 0 error(s) of 19 tests`), base `port_g` créée par
`-i l10n_ma,balance_doosys,declaration_is --with-demo` sans avertissement des modules portés.

| Fichier | Tests | Contenu |
|---|---|---|
| `balance_doosys/tests/test_cgnc_reports.py` — `TestCgncTemplates` | 3 | XML généré à jour, gabarits installés = table, cohérence de la table |
| … `TestCgncValues` | 7 | valeurs Bilan actif / passif / CPC / ESG / T04 sur une société l10n_ma avec les 22 écritures de démo (exercices 2090-2091), lecture par cellule, contrôle croisé mis_builder = `doosys_fetch_debit_credit`, isolement par société |
| … `TestBilanCpcWizard` | 3 | défauts (dernier exercice clos), création puis réutilisation des 5 instances (périodes, filtres de sous-KPI, colonne de comparaison), rendu HTML (`_render_qweb_pdf` en mode test) et XLSX (openpyxl, 4 feuilles) |
| `declaration_is/tests/test_tableaux_t04_t05.py` | 3 | port du test 18.0 : 144 / 78 codes DGI, chaque cellule déclarée a un KPI (sauf vides connues), liasse d'un exercice en perte (1308 = 1000, 1321 = 3000, 1332 = -2000, 1373 = 0, 1374 = 2000) |
| `declaration_is/tests/test_liasse_ma.py` | 3 | liasse complète d'une société MA : ZIP, lxml bien formé, IF, ordre des tableaux, ~25 montants connus sur les 5 tableaux ; assistant + historique ; IF obligatoire |

Le socle commun (`balance_doosys/tests/common.py`) crée une société MA (`try_loading("ma")`) et passe
les écritures de `cgnc_demo.ENTRIES`, partagées avec `balance_doosys_demo` ; `expected_balance()`
calcule les soldes attendus depuis la même liste.

## Rendu réel (base `port_g`, société de démonstration MA)

`balance_doosys_demo` installé sur `port_g` : 22 écritures 2025 / 2026 sur « Atlas Négoce SARL »
(société MA des données de démo de `doosys_cabinet`), 10 états créés. Rendus via `odoo shell`
(`/tmp/claude-1000/s/712275468869/scratchpad/render.py`) :

- `/tmp/claude-1000/s/712275468869/scratchpad/bilan_cpc.pdf` — Bilan actif, Bilan passif, CPC 2026 / 2025
  en un PDF (11 pages, `mis_builder.qweb_pdf_export`, paysage) ;
- `/tmp/claude-1000/s/712275468869/scratchpad/bilan_cpc.xlsx` — les trois états, une feuille chacun
  (`mis_builder.xls_export`) ;
- `/tmp/claude-1000/s/712275468869/scratchpad/declaration_is_exemple.xml` — liasse 2026, IF 12345678,
  tableaux 2 / 1 / 6 / 11 / 32 (196 / 84 / 192 / 144 / 78 cellules).

Valeurs de contrôle 2026 : ventes 610 000 (N-1 520 000), résultat net XVI 82 400, total passif 117 000,
total actif net 155 000 — l'écart de 38 000 = 2 × 19 000 d'amortissements illustre le point 1 des
formules douteuses. Hors processus web, wkhtmltopdf signale `ContentNotFoundError` sur les feuilles
de style (PDF sans CSS, contenu complet) ; depuis l'interface, le PDF est stylé normalement.

## Pièges Odoo 20 / mis_builder (à recopier dans PIEGES-ODOO20-doo6.md)

- **mis_builder, KPI multi + filtre de sous-KPI par colonne** : dans une colonne filtrée (ex. N-1 →
  `net` seul), `locals_dict[kpi]` est un `SimpleArray` nommé des seuls sous-KPI de la colonne :
  `ba8.brut` lève `#ERR` ; chaque expression de sous-KPI doit être autonome (`balp[211%] - balp[2811%]`,
  pas `ba8.brut + ba8.amort`). Un KPI non multi dans un rapport à sous-KPI doit renvoyer un tuple de la
  longueur de la colonne (`ba8 + ba9` passe, `AccountingNone` seul lève `SubKPIUnknownTypeError`) :
  les lignes d'en-tête / de résultat sont des KPI `multi` avec `AccountingNone` par sous-KPI.
- **mis_builder, colonne de comparaison** : `source = cmpcol` exige `mode = none` et les deux périodes
  déjà créées (second `write` après le `create`) ; `compare_method = diff` sur les KPI sinon pourcentage.
- **mis_builder, données XML** : KPI simple → `<field name="expression">` (l'inverse crée
  `mis.report.kpi.expression`) ; KPI multi → `multi = True` sans `expression`, puis un enregistrement
  `mis.report.kpi.expression` par sous-KPI (`kpi_id`, `subkpi_id`, `name`).
- **mis_builder, droits** : `mis.report.instance` n'est créable que par `account.group_account_manager`
  → création en `sudo` depuis l'assistant, lecture / aperçu possibles pour `group_account_user`.
- `account.account.code` est calculé et dépendant de la société (`code_store` jsonb) : plus de SQL sur
  `code_store->>'1'` ; `search([("code", "=like", …), ("company_ids", "in", company.id)])` avec
  `with_company(company)`. `_read_group(domain, [], ["debit:sum", "credit:sum"])` renvoie `[(debit, credit)]`.
- `ir.attachment.create` refuse `datas` (`AssertionError: _check_contents should handle that`) : passer
  `raw` (bytes) ; la relecture d'un `Binary` donne un `BinaryValue` → `bytes(att.raw)`.
- `ir.actions.report.report_action()` appelé en admin sans `external_report_layout_id` renvoie l'assistant
  de mise en page (`web.action_base_document_layout_configurator`), pas `ir.actions.report` : contexte
  `discard_logo_check=True` (ou `config=False`) dans les tests. `report_name` de l'action = nom du gabarit
  QWeb (`mis_builder.report_mis_report_instance`), pas l'xmlid du rapport.
- En mode test, `_render_qweb_pdf` renvoie du HTML (sauf `force_report_rendering`) ; les apostrophes
  y sont `&#39;` → `html.unescape` avant de chercher un libellé.
- `ir.config_parameter.set_param` / `get_param` ont disparu → `set_str` / `get_str` (`set_int`, `set_bool`…).
- `name_get` n'existe plus → `_compute_display_name`.
- Test sur une société créée : `try_loading("ma", company=…)` puis ajouter la société à
  `env.user.company_ids` et poser `allowed_company_ids` dans le contexte, sinon les comptes du plan
  (propres à la société) sont invisibles.
- `--with-demo` + `doosys_cabinet` : les données de démo créent déjà des sociétés au plan marocain
  (avertissement amont « try_loading without a fully loaded registry », sans effet).
- `odoo shell` hors processus web : wkhtmltopdf ne trouve pas les bundles CSS (`ContentNotFoundError` /
  `ConnectionRefusedError` selon `web.base.url`) ; le PDF est produit sans style.

## Reste à faire / douteux

- Décision de l'auteur d'origine sur la bascule tableur → mis_builder et sur les six points de
  la section « douteuses » (surtout le signe des amortissements et le résultat courant).
- `balance_doosys_demo` crée une société « Démo CGNC (Maroc) » si aucune société n'a le plan
  marocain : à n'installer que sur une base de démonstration.
- Les gabarits sont rechargés à chaque `-u balance_doosys` (pas de `noupdate`) : un KPI retouché
  en base est écrasé ; retoucher la table et régénérer le XML.
- Pas de rapport agrégé « Bilan + CPC » en un seul `mis.report` (structures de colonnes
  différentes) : le PDF multi-états enchaîne les instances.
- Les accès `ma_if` : l'assistant IS exige l'IF sur la fiche contact de la société (`doosys_cabinet`).
