# Lot 5 — Socle `doosys_ma_identifiers` et réutilisation des modules fiscaux hors plateforme cabinet (13/12/2026)

## Pourquoi

Les modules fiscaux marocains portés en Odoo 20 (`declaration_tva`, `declaration_is`, `ras_configuration_fiches`
→ `ras_payment`, `ras_declaration`) dépendaient de `doosys_cabinet` (cœur de la plateforme doo6 : dossiers,
obligations, projet, feuilles de temps, contrats) **uniquement** pour :

- les identifiants marocains du partenaire : `res.partner.ma_if`, `ma_ice` (ICE natif via
  `additional_identifiers['MA_ICE']`), `ma_rc`, `ma_rc_city`, `ma_cnss`, `ma_tp` et la page « Identifiants Maroc »
  de la fiche partenaire ;
- pour `declaration_tva` seulement : les défauts régime / périodicité TVA lus sur `res.company.cabinet_dossier_id`.

Les installer sur l'Odoo 20 de Doosys (dépôt `odoodoosys`, base `demo`) aurait imposé tout le cœur cabinet.

## Ce qui a été fait

- Nouveau module **`addons/doosys_ma_identifiers`** (20.0.1.0.0, LGPL-3, dépend de `base` seulement) : les six
  champs ci‑dessus (code repris à l'identique de `doosys_cabinet/models/res_partner.py`), la vue
  `view_partner_form_ma_identifiers` (page `cabinet_ma_ids`, même nom technique qu'avant pour ne casser aucun
  xpath), 3 tests (aller‑retour ICE natif / recherche `=`, `!=`, `ilike` / champs simples).
- **`doosys_cabinet`** dépend désormais de `doosys_ma_identifiers` ; il ne garde sur `res.partner` que
  `cabinet_dossier_ids` / `cabinet_dossier_count` et le bouton « Dossiers » ; `test_ice_identifier` conservé
  (il passe par le socle).
- **`declaration_tva`, `declaration_is`, `ras_configuration_fiches`** : `doosys_cabinet` → `doosys_ma_identifiers`
  dans `depends`. Dans `declaration_tva`, `_dossier_defaults` ne lit le dossier que si `'cabinet.dossier' in
  self.env` (et si `res.company` porte `cabinet_dossier_id`) ; `test_04_dossier_cabinet_defaults_…` est sauté
  (`skipTest`) quand `doosys_cabinet` n'est pas installé.
- **`balance_doosys_demo`** (20.0.3.1.0) : le hook ne pose plus jamais les écritures de démonstration sur une
  société qui a déjà des écritures comptabilisées (il prend la première société au plan MA sans écritures, sinon
  crée « Démo CGNC (Maroc) »). Nécessaire pour `odoodoosys/demo`, dont la seule société au plan marocain
  (MA Company) porte la reprise comptable 2026.
- Les modules sont **copiés** (pas liés) dans `~/odoodoosys/addons` ; provenance : `odoodoosys/addons/ORIGINES-CABINET.md`.

## Vérifications

- Pile cabinet, base jetable `port_fisc` (supprimée ensuite), ports 8571/8574 : `-i l10n_ma,doosys_ma_identifiers,
  doosys_cabinet,doosys_cabinet_fiscal_ma,balance_doosys_demo,ras_declaration` puis `-u` ciblés avec `--test-tags`
  sur les 10 modules (+ mis_builder) : **tous verts** (58 + 43 + 130 + 21 tests sur les passes successives,
  dernière passe 0 échec). Corrections de tests faites au passage : `test_04` TVA crée le dossier en `sudo()`
  (droits cabinet durcis en de18716), montants formatés dans la langue de l'utilisateur (`res.lang._lang_get(...).format`)
  dans `balance_doosys` et `ras_declaration` (base `demo` d'odoodoosys en fr_FR : « 610 000,00 »), `mis_builder`
  `test_render` active `en_US` (désactivé sur une base française).
- Odoo 20 Doosys (`odoodoosys`), base jetable `demo_fiscal_test` = copie de `demo` : installation des 15 modules puis
  tests `--test-tags` sur tous : **224 tests, tous verts** après les corrections ci‑dessus (test_04 TVA sauté, cabinet absent).
  Installation réelle sur `demo` ensuite ; vérifications `odoo shell` : Paramètres (`default_get` 196 valeurs), 29 menus
  Facturation → Analyse résolus (vues chargées), 5 états CGNC 2026 de MA Company créés par l'assistant (0 `#ERR`,
  HTML 345 Ko, XLSX), grand livre / balance / balance âgée OCA rendus en HTML, PDF et XLSX.
- Correctif de fond `doosys_ma_identifiers._search_ma_ice` : Odoo 20 réécrit `!=` en `not in` (et `=` en `in`) ; l'ancien
  code (hérité de `doosys_cabinet`) ne gérait pas les opérateurs négatifs et renvoyait tous les partenaires ; gère aussi
  `('ma_ice', '=', False)` / `('ma_ice', '!=', False)`.
- Mise à jour d'une base existante (`-u doosys_cabinet`) : le module socle s'installe comme nouvelle dépendance ;
  les champs `ma_*` changent de module propriétaire sans perte de données (colonnes inchangées). À faire sur
  `cab_demo` / `demo` de la pile cabinet par le propriétaire (bases en cours d'utilisation par une autre session).

## Pièges

- Un xmlid de champ (`field_res_partner__ma_if`) change de module quand le champ migre : Odoo le gère à `-u`
  (le champ n'est pas supprimé tant qu'un module le définit) ; en revanche **ne pas** lancer `-u doosys_cabinet`
  sans que `doosys_ma_identifiers` soit dans l'`addons_path`.
- Un module de démonstration qui cherche « la société au plan MA » doit exclure celles qui ont de vraies écritures.
