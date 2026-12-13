# Pièges Odoo 20 relevés pendant les portages doo6 (13/12/2026)

## Cœur / ORM
- `read_group` est devenu l'API nouveau style (`read_group(domain, groupby, aggregates)`, tuples) : tout appel ancien style `read_group(domain, fields, groupby)` est silencieusement faux → `_read_group(domain, [], ["__count", "f:sum"])`. `formatted_read_group` vit dans `web/models/models.py`.
- Un `Char name` sans `copy=` explicite est copié avec le suffixe « (copy) », y compris dans les one2many copiés → `copy=True` sur tout `name` technique.
- `Domain` refuse `<>` → `!=`.
- `odoo.tools.safe_eval` est un paquet : `from odoo.tools.safe_eval.evaluation import compile_codeobj`.
- `odoo.tools.test_reports` → `odoo.tests.reports`.
- `ir.rule` n'existe plus : une règle = ligne de `ir.access.csv` sans groupe (opération `crud` + domaine).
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
