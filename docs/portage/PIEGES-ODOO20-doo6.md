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
