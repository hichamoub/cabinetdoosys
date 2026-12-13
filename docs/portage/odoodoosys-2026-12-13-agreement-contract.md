# Portage OCA 19.0 → Odoo 20 : agreement + contract (2026-12-13)

Demande : lier chaque bon de commande client à un contrat (statut, dates, pièces) et gérer la maintenance par
contrats récurrents, sans licence payante. Les branches 20.0 d'OCA/agreement et OCA/contract étaient vides.

## Modules portés (addons/)

| Module | Version | Rôle |
|---|---|---|
| agreement | 20.0.2.2.2 | objet contrat / accord (type, étape, parties, dates, pièces) |
| agreement_sale | 20.0.1.1.1 | contrat sur les devis / commandes |
| agreement_project | 20.0.1.1.1 | contrat sur les projets et tâches |
| contract | 20.0.1.7.2 | contrats récurrents, facturation automatique (cron), portail |
| contract_line_successor | 20.0.1.0.2 | renouvellement / succession de lignes (dépendance) |
| contract_termination | 20.0.1.0.2 | résiliation (dépendance) |
| contract_sale | 20.0.1.0.0 | droits vendeurs, contrats depuis les ventes |
| product_contract | 20.0.2.0.1 | produit « contrat » sur devis → création du contrat à la confirmation |

Tests OCA : 174 tests, 0 échec, 0 erreur (base `porttest`, supprimée ensuite). Installés sur **demo** le 13/12.
**DOOSYS : non installé** (attend VALID FIN).

## Conversion mécanique (`scripts/oca_19_to_20_convert.py addons <modules…>`)

- `security/ir.model.access.csv` + enregistrements `ir.rule` / `ir.model.access` XML → un seul `security/ir.access.csv`
  (`id,name,model_id,group_id/id,operation,domain`) : ligne sans groupe = restriction globale (règles multi-sociétés),
  ligne avec groupe = permission ; une règle de groupe fusionne son domaine dans la ligne d'accès du même (modèle, groupe).
- manifest : version 20.0.x, fichiers de sécurité vides retirés, `web.assets_tests` (tour portail) supprimé.
- `t-esc` → `t-out`, `report_file` retiré des `ir.actions.report`, faute `insivible` corrigée.

## Changements d'Odoo 20 rencontrés (à retenir pour les prochains portages)

- `formatted_read_group` n'existe plus → `_read_group` (tuples).
- Accueil portail : plus d'héritage de `portal.portal_my_home` ; cartes = enregistrements `portal.entry`
  (`data/portal_entry_data.xml`, catégories `client_category` / `vendor_category`, `placeholder_count`).
  Compteurs : `_prepare_portal_counter_values(counter)` → (modèle, domaine, accès) ; `_prepare_home_portal_values` n'est plus appelé.
- `odoo.http.root` disparu → `from odoo.http.session import session_store ; session_store().save(session)`.
- Un champ `fields.Binary` ne peut plus porter un domaine (BinaryValue) → `fields.Json` ; une liste vide relit `False`,
  d'où un domaine « tout » explicite `[(1, '=', 1)]`.
- Champ produit des lignes de vente : `@sale/js/sale_product_field/sale_product_field`, le bouton de configuration est
  piloté par `hasConfigurationButton` / `configurationButtonHelp` / `onEditConfiguration` (plus d'extension de gabarit,
  plus de `extraLines`). Patch Owl 3 dans `product_contract/static/src/js/sale_product_field.esm.js`.
- Création : les valeurs par défaut sont posées sur **tous** les champs absents, y compris les champs calculés
  modifiables (`_add_missing_default_values`), et le calcul n'est alors pas déclenché → `create()` de
  `contract.template.line` recopie explicitement la récurrence du contrat quand `line_recurrence` est désactivé.
- Onchange initial (`field_names=[]`) : les champs du spec absents des valeurs sont mis à `False` et comptés comme
  modifiés → leurs `@api.onchange` se déclenchent (ex. `product_id`) ; `product_contract` ne remet plus la date de début
  au jour sans produit choisi.
- Tests : `BaseCommon` rejoue chaque test sous un « Test User » limité à `base.group_user` → `_test_user_groups = ()`
  et `cls.env = cls.env(user=base.user_admin)` dans les classes de base ; `product.pricelist.item.compute_price`
  n'a plus `formula` (→ `discount` + `price_discount: 0`) ; `/my/counters` attend un dict `{compteur: catégorie}`.
- Le test `test_recurrency_propagation` de `contract` ignore `date_start` si `product_contract` est installé
  (ce module remet la date au jour quand un produit est choisi ; OCA ne teste jamais les deux ensemble).

## Suite prévue

Module pont `doosys_contrat` : contrat (agreement) sur `mp.tender` et sur le devis, contrat récurrent sur la fiche,
contrat sur `doosys.intervention` (visites consommées / restantes, échéance, alerte de renouvellement).
