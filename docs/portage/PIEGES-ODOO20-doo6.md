# Pièges Odoo 20 relevés pendant les portages doo6 (13/12/2026)

## Cœur / ORM
- `read_group` est devenu l'API nouveau style (`read_group(domain, groupby, aggregates)`, tuples) : tout appel ancien style `read_group(domain, fields, groupby)` est silencieusement faux → `_read_group(domain, [], ["__count", "f:sum"])`. `formatted_read_group` vit dans `web/models/models.py`.
- Un `Char name` sans `copy=` explicite est copié avec le suffixe « (copy) », y compris dans les one2many copiés → `copy=True` sur tout `name` technique.
- `Domain` refuse `<>` → `!=`.
- `odoo.tools.safe_eval` est un paquet : `from odoo.tools.safe_eval.evaluation import compile_codeobj`.
- `odoo.tools.test_reports` → `odoo.tests.reports`.
- `ir.rule` n'existe plus : `ir.access` porte le domaine. **Les droits sont l'union des lignes applicables** (groupe de l'utilisateur, ou ligne sans groupe = tout le monde) : une ligne `base.group_user` + domaine société n'est pas une restriction, c'est une **ouverture à tous les internes** (défaut corrigé le 13/12 dans doosys_cabinet, pieces, gestion). Restreindre par société = mettre le domaine sur la ligne de **chaque** groupe autorisé.
- `env.clear()` déprécié → `env.invalidate_all()`.
- `res.groups.users` → `user_ids` ; `category_id` → `privilege_id`.
- Un `fields.Selection` de mois est une chaîne : `int()` avant arithmétique.
- Champs calculés stockés et non stockés : méthodes compute distinctes.
- Image Docker sans `tzdata-legacy` : pas d'alias `US/Pacific` → noms canoniques.

## Vues
- `<group string=…>` interdit dans une vue `search` (RNG) → `<group>` nu.
- Kanban : `<t t-name="card">`, pas de `kanban-box`.

## Owl 3 (complément au script `odoo20_owl3_port.py`)
- Hooks non liés au composant : `onWillStart(() => this.willStart())`, jamais la méthode nue.
- `useSubEnv` via `@web/owl2/utils`.
- `t-model` exige un signal (`signal(...)`, lecture `x()`).
- Globales JS (`JSON`…) non résolues dans les gabarits → membre `this.JSON`.
- `useProps()` sans schéma = aucune prop lue → `useProps({...standardFieldProps})` pour un widget de champ ; `props.value` n'existe plus → `props.record.data[props.name]`.
- `SearchModel` exige les services `orm, view, dialog, field, name, tree_processor`.

## Exploitation
- Second processus `odoo` dans le conteneur : `--no-http` (le port 8069 est pris ; le bruit `Address already in use` reste sans effet).
- `drop database … with (force)` : le serveur web garde des sessions sur une base visitée.
- `--with-demo` obligatoire pour charger les données de démo (défaut = sans démo depuis Odoo 19).

## Complément (portage account_financial_report)
- **`account.group` supprimé** : hiérarchie = `account.account.parent_id`, `parent_path`, `parent_ids` (inclut le compte), `code_path`/`name_path`. Tout code OCA sur `account.group`, `code_prefix_start/end`, `compute_account_ids` est à réécrire.
- **QWeb `t-call`** : un `<t t-set>` dans le corps n'atteint plus le gabarit appelé (rendu paresseux) → variables en attributs `<t t-call="x" var="expr"/>`. Les tests OCA n'attrapent pas ce cas : **toujours rendre PDF/HTML** lors d'un portage.
- Gabarits QWeb en base : une modification XML exige `-u module`.
- `_sql_constraints` (liste) ignoré silencieusement → `models.Constraint(...)`.
- `formatted_read_group` existe encore (hérité via `web/models/models.py`) ; `_read_group` reste préférable.
- Processus odoo secondaire : `--no-http` ne suffit pas toujours → `--http-port=8569 --gevent-port=8572` ; le résumé des tests est en INFO (`--log-level=info` pour le voir).
- `ir.attachment.raw` d'un bundle = `LocalBinaryFile` → `bytes(raw)`.
- `pg_terminate_backend` avant `drop database` (connexions poolées du serveur principal).

## Complément (portage clôture / immobilisations / fs_folder)
- `account.account.deprecated` → `active` ; `_get_chart_template_mapping()` sans clé `installed` → croiser avec `ir.module.module.state`.
- `Registry.clear_cache()` → `env.transaction.invalidate_ormcache()` ; `tools.ormcache` → `api.ormcache`.
- `ir.access` : retirer un droit standard = `<record id="module.xmlid" model="ir.access"><field name="active" eval="False"/>`.
- `res.users.groups_id` → `group_ids` ; `DummyRLock` dans `odoo.tests.common` ; `_onchange_journal_id` lit `document_sequence_editable`.
- `odoo.http` est un paquet : `Stream`, `STATIC_CACHE_LONG`, `content_disposition` dans `odoo.http.stream` ; `Stream.type` ∈ data|path|url.
- `from odoo import registry` → `odoo.modules.registry.Registry(dbname)` ; `pg_varchar`, `Field.traverse_related` disparus.
- Champ personnalisé (`fields.Field` sous-classé) : importer son module dans `__init__`, sinon les champs manuels de ce type sont ignorés.
- `--test-enable` force le serveur HTTP : `--http-port=<libre> --gevent-port=<libre>` ; relancer avec `-u` pour rejouer les tests d'un module déjà installé.
- `odoo-test-helper` : aucune version ne supporte Odoo 19/20 → chargeur local `oca/fs_folder/tests/fake_model_loader.py`.

## Complément (portage banque / lettrage : account_reconcile_oca, account_reconcile_model_oca, account_mass_reconcile, account_statement_import_*)
- `BadgeSelectionField` (badge_selection) → `BadgesSelectionField` (`@web/views/fields/badges_selection/badges_selection_field`), **sélection seulement** : le many2one se réimplémente (options via `web_search_read` + `useSpecialData`, `record.update({champ: {id, display_name}})`). Avec `useProps`, redéclarer tout le schéma du parent sinon les props héritées sont ignorées.
- `parseDate(valeur, options)` : plus que deux arguments (`isUTC` disparu).
- `account.move.checked` → `review_state` (`todo` / `anomaly` / `reviewed`) ; garder un champ `checked` calculé/inverse pour l'API du widget.
- Modèles SQL : `_table_query` est une propriété ; `Query(self)` sans `env, table` ; `pg_varchar` supprimé (`_column_type = ("varchar", "varchar")`).
- `from odoo import registry` → `odoo.orm.registry.Registry` ; `_where_calc(domain).where_clause` → `_search(domain).where_clause` puis `cr.mogrify(sql)` ; `from odoo import _` → `odoo.tools.translate._` ; `res.partner.bank.acc_number` → `account_number` (`sanitized_account_number`), `sanitize_account_number` dans `res_partner_bank` ; `bank_id` de démo → `bank_name`.
- Champ `Binary` : la valeur lue est un `BinaryValue` (`.content`), l'écriture d'une pièce jointe passe par `raw` ; un test écrit `b64encode(...).decode()`.
- Icônes `fa-*` dans `<button icon>` → noms Material (`east`, `autorenew`).
- Les actions de lettrage (`action_bank_statement_line_reconcile*`) exigent `active_id` = journal : les ouvrir depuis le tableau de bord Facturation ou `/odoo/action-<xmlid>?active_id=<journal>` ; sans cela « Name 'active_id' is not defined » (comportement amont, pas un bug de portage).
- `--test-enable` sans `--test-tags /module,…` rejoue les tests de **toutes** les dépendances (account, mail… > 1 h) ; toujours restreindre.
- Les tests JS OCA (`test_js.py`, hoot) sont silencieusement ignorés dans l'image (`websocket-client` absent, pas de Chrome) : le portage Owl 3 se vérifie avec `scripts/ui_check_reconcile.py` (Playwright sur l'hôte, base avec démo `--with-demo` + `l10n_generic_coa`).

## Complément (services IA / RPC)
- Odoo 20 : XML-RPC et JSON-RPC vivent dans le module `rpc` (auto-installé) ; dès qu'un serveur sert **plusieurs bases**, `/jsonrpc` et `/xmlrpc/2/…` répondent **404** tant que la base n'est pas désignée par l'en-tête **`X-Odoo-Database`** (`?db=` ne suffit pas). `ai/common/odoo_rpc.py` l'envoie systématiquement.
- `/web/database/list` renvoie toutes les bases du serveur PostgreSQL, y compris celle de Nextcloud : exclue dans `odoo_guard.list_databases` (`NEXTCLOUD_DB`, `ODOO_DATABASES_EXCLUDE`).

## Complément (portage declaration_tva, lot 5)
- Champ `Binary` : écrire des `bytes` lève `TypeError … use BinaryValue instead of bytes` → écrire la chaîne base64 (`b64encode(x).decode()`) ; lire `rec.champ.content`.
- `ma_ice` est validé par `stdnum.ma.ice` (clé mod 97) : valeurs de test valides `001561191000066`, `001234567000062`, `002345678000031`.
- `view_move_form` : plus de `field[@name='checked']` → ancrer sur `//group[@id='other_tab_group']` ; plus aucun `fa-*` dans les vues account (icônes Material dans `oe_stat_button`).
- Tests de localisation : `@AccountTestInvoicingCommon.setup_country('ma')` + `setup_chart_template('ma')` sur `setUpClass` ; taxes par `env['account.chart.template'].with_company(c).ref('vat_in_20_146')` ; les taxes d'achat `l10n_ma` sont toutes `on_payment`, aucune à 0 %.
- Paiement en test : `account.payment.register` avec `active_model/active_ids` puis `_create_payments()` ; retrouvé par `move._get_reconciled_payments()`.
- Le conteneur ne peut pas écrire dans `/mnt/addons` (bind mount) : un script `odoo shell` écrit dans `/tmp` puis `docker cp`. Détails : `docs/portage/2026-12-13-lot5-declaration_tva.md`.
- `ir.attachment.create({'datas': b64})` échoue (`AssertionError: _check_contents should handle that`) → passer `raw` (octets) ; une valeur `Binary` lue est un `BinaryValue` : `rec.champ.content` donne les octets.

## Complément (portage RAS, lot 5 ; détails : docs/portage/2026-12-13-lot5-ras.md)

- `company_registry` n'est plus dans `base.view_partner_form` ni `base.view_company_form` : tout xpath dessus casse. Les identifiants (ICE…) vivent dans `res.partner.additional_identifiers` ; l'ICE est **validé** (stdnum `ma.ice`, clé mod 97) → dans les tests utiliser un ICE valide (`001561191000066`, `001234567000062`, `009876543000016`).
- `res.partner.title` a disparu : un `t-field="partner.title.name"` fait planter le rapport (`'res.partner' object has no attribute 'title'`).
- Champ `Binary` : écrire des `bytes` base64 lève `TypeError: use BinaryValue instead of bytes` → `b64encode(...).decode()` (chaîne) ou `BinaryValue` ; lecture : `.content` (octets bruts).
- Vue `search` : `<group expand="0" string="…">` refusé par le RNG (`expand` **et** `string`) → `<group>` nu.
- Deux champs d'un même modèle avec le même libellé = WARNING à l'installation (« Two fields … have the same label ») → libellés distincts (`string=`).
- `web.basic_layout` appelle lui‑même `web.html_container` : à l'intérieur d'un `html_container`, il produit un second `<!DOCTYPE html>` imbriqué → poser directement `<div class="article" t-att-data-oe-model t-att-data-oe-id>` (attributs nécessaires au découpage PDF par enregistrement).
- `--test-tags /module` ne joue que les tests des modules **installés ou mis à jour dans la commande** : `-u <module racine>` (ex. `ras_configuration_fiches`) met à jour la chaîne descendante et fait tourner les tests des trois modules.
- Tests avec plan comptable localisé : `AccountTestInvoicingCommon` + décorateurs `@AccountTestInvoicingCommon.setup_country('ma')` et `@…setup_chart_template('ma')` sur `setUpClass` → société MA avec `l10n_ma` chargé par `try_loading`, donc les hooks `_post_load_data` des modules s'exécutent (bon banc d'essai pour les données créées au chargement du plan).
- `_render_qweb_pdf` en mode test renvoie le HTML (`('…', 'html')`) ; `with_context(force_report_rendering=True)` force wkhtmltopdf (les 404 d'assets `/web/assets/...` sur le port de test sont sans effet, le PDF sort).
- `account.payment.state` vaut `reconciled` après rapprochement (plus `paid`).
- `account.payment.register.payment_difference_handling` ne dépend que de `early_payment_discount_mode` : une valeur écrite par code (`'reconcile'`) n'est pas écrasée au recalcul de `amount`.


## Complément (portage balance_doosys → mis_builder + declaration_is, lot 5 ; détails : docs/portage/2026-12-13-lot5-balance-is.md)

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



## Complément (socle doosys_ma_identifiers, installation sur l'Odoo 20 Doosys ; détails : docs/portage/2026-12-13-lot5-ma-identifiers.md)

- Méthode `search=` d'un champ calculé : Odoo 20 réécrit `=` en `in` **et `!=` en `not in`** avant l'appel ; une méthode
  qui ne traite que `=`/`!=`/`ilike` renvoie `[]` (aucune restriction) pour `not in` → tester les opérateurs négatifs.
- Tests qui cherchent un montant formaté (« 610,000.00 ») : dépendent de la langue de l'utilisateur de test (fr_FR →
  « 610 000,00 » avec espace insécable) → `env["res.lang"]._lang_get(env.user.lang).format("%.2f", v, grouping=True)` et
  normaliser `\xa0`/`\u202f`. `res.lang._get_data()` renvoie un `LangData` sans `format`.
- Tests OCA qui prennent `en_US` comme langue de référence (`mis_builder/tests/test_render.py`) : `res.lang.format` lève
  « langue non installée » si `en_US` est désactivé → `_activate_lang("en_US")` dans `setUp`.
- Installation sur une base servie par un serveur à workers : `ALTER TABLE` bloqué par les connexions poolées
  (« canceling statement due to lock timeout ») → `pg_terminate_backend` sur la base juste avant `-i`.
- `odoo shell` : les `data` d'un `report_action` gardent des `date` Python ; les rapports OCA attendent les chaînes du
  client web (`strptime`) → `json.loads(json.dumps(data, default=str))` avant `_render_qweb_*`.
- Un module de démonstration qui choisit « la société au plan MA » doit exclure celles qui ont de vraies écritures
  comptabilisées (balance_doosys_demo 20.0.3.1.0), sinon il pollue une comptabilité réelle.

## Complément (portage paie OCA payroll 19.0 → 20 + hr_parametrage / rapport_9421, lot 8 ; détails : docs/portage/2026-12-13-lot8-paie.md)

- **OCA/payroll et OCA/l10n-morocco n'ont rien en 20.0** (branches vides au 13/12) : partir de la 19.0, qui gère déjà `hr.version` (fusion de `hr_contract` dans `hr` depuis Odoo 19 : `contract_id` = `hr.version`, `employee.version_id.write({'contract_date_start', 'wage', 'struct_id'})`).
- `ir.config_parameter.get_param` n'existe plus : un paramètre booléen posé par `res.config.settings` (`config_parameter=`) se lit par `get_bool`, s'écrit par `set_bool` (idem `get_int/str`).
- `odoo.tools.test_reports` → `odoo.tests.reports` (`try_report_action` inchangé).
- **Congés** : `hr.leave.type` a disparu (fusionné dans `hr.work.entry.type` : `code` obligatoire, `count_as='absence'`, `requires_allocation`, `leave_validation_type`) ; `hr.leave.holiday_status_id` → `work_entry_type_id`, création par `request_date_from/to` ; `resource.mixin.list_leaves` supprimé → `calendar._leave_intervals_batch(start, end, resource._get_resources_per_tz())` ∩ `_attendance_intervals_batch` ; **`Intervals.__and__` garde la charge utile de l'opérande de gauche** (mettre les congés à gauche pour retrouver `resource.calendar.leaves.holiday_id`).
- `resource.calendar.tz` supprimé (fuseau sur `resource.resource.tz` / l'employé) ; `resource.calendar.attendance.name` supprimé ; un calendrier créé sans `attendance_ids` reçoit des présences **par durée** (5 × 8 h) qu'on ne peut pas mélanger avec des présences horaires le même jour → `attendance_ids: [(5, 0, 0)] + [(0, 0, {...})]` dans le `create`.
- `res.bank` n'existe plus (`res.partner.bank.account_number`, `bank_name`).
- `ir.access` : une ligne **sans groupe** est une *restriction* (`kind = restriction`, intersection, comme les anciennes `ir.rule` globales) ; une ligne **avec groupe** est une *permission* (union). Le cœur (`hr`) écrit ses règles multi-société en lignes sans groupe : le script `oca_19_to_20_convert.py` fait pareil, c'est correct.
- Règles salariales : `env` n'est pas dans le contexte d'évaluation, utiliser `payslip.env[...]` ; `result_rules.CODE.total` pour relire une ligne déjà calculée.
- `hr.payslip.action_payslip_done()` d'OCA est mono-enregistrement (lit `self.prevent_compute_on_confirm`) : boucler.
- Rapport `ir.actions.report` maison : `_render_qweb_pdf(report_ref, res_ids)` suffit (plus de `_run_wkhtmltopdf([html])`) ; format paysage par `report.paperformat` (`orientation = Landscape`, `dpi` requis). Le PDF sort malgré `wkhtmltopdf: … ConnectionRefusedError` (bundles CSS introuvables hors serveur web).
