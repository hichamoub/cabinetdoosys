# Lot 5 — portage `declaration_tva` (Odoo 18 → Odoo 20), 2026-12-13

Source : `src/doosys-balance_doosys/declaration_tva` (18.0.1.0.0, « Custom nikouri », livré avec `custom_company_ma`).
Cible : `addons/declaration_tva` **20.0.1.0.0**, dépend de `account` + `doosys_cabinet` (qui apporte `l10n_ma`).
Base de travail : `port_e` (créée `-i l10n_ma,declaration_tva --with-demo`), installation et `-u` **sans aucun
ERROR/WARNING** sur le module. Rien committé (le propriétaire committe).

## Ce que fait le module (inchangé)

Un seul flux : depuis la liste des factures fournisseurs (action contextuelle « Déclarer TVA EDI », menu
Facturation › Fournisseurs › Déclarations TVA EDI), un assistant en deux étapes (paramètres → synthèse modifiable)
construit le **relevé de déduction** SIMPL-TVA : une ligne `rd` par facture fournisseur validée (ord, num, des, mht,
tva, ttc, refF{if, nom, ice}, tx, prorata, mp/id, dpai, dfac) sous `<DeclarationReleveDeduction>` avec
`identifiantFiscal`, `annee`, `periode`, `regime` (1 mensuel / 2 trimestriel). Le XML est zippé dans
`declaration.tva.edi.xml_file`, les factures sont marquées (`tva_declared`, période, date, déclaration).
Le module n'a **pas de rapport PDF**, ne calcule **pas la TVA collectée** et ne produit pas la déclaration de TVA
elle-même (uniquement le relevé de déduction, annexe de la déclaration).

## Changements par rapport à la source 18.0

| Fichier | Changement |
|---|---|
| `__manifest__.py` | version `20.0.1.0.0`, `depends = ['account', 'doosys_cabinet']` (plus de `custom_company_ma`), `security/ir.access.csv` à la place de `ir.model.access.csv`, `license` LGPL-3 conservée, `website`, description complétée. |
| `security/ir.access.csv` | format Odoo 20 (`id,name,model_id,group_id/id,operation,domain`) : user `cru` / manager `crud` sur `declaration.tva.edi`, `crud` user sur les deux modèles transitoires. |
| `wizard/wizard_declaration_tva.py` | `company.identifiant_fiscal` → `company.partner_id.ma_if` (aide `_get_company_if()`), `partner.if_code` → `partner.ma_if`, `partner.ice` → `partner.ma_ice` ; `from odoo import _` → `from odoo.tools.translate import _` et `_("…%s", arg)` ; écriture du ZIP en **chaîne base64** (`b64encode(...).decode()`, Odoo 20 refuse les `bytes`) ; nouveau champ `tva_regime` (encaissement/débit) ; `default_get` + `_onchange_company_id` : si la société a un dossier cabinet (`res.company.cabinet_dossier_id`), `regime` ← `tva_periodicity` (monthly→1, quarterly→2, none→inchangé) et `tva_regime` ← `tva_regime` du dossier ; un `default_<champ>` du contexte garde la priorité ; sans dossier rien ne change (défauts 1 / encaissement). |
| `models/declaration_tva.py` | champ `tva_regime` (information, repris de l'assistant) ; libellé de `regime` renommé « Périodicité » pour lever l'ambiguïté avec le régime d'exigibilité. |
| `constants.py` | `TVA_REGIME_SELECTION`, `PERIODICITY_TO_REGIME`. |
| `payment_utils.py` | inchangé fonctionnellement (`_get_reconciled_payments()` et `matched_payment_ids` existent toujours en 20) ; commentaire mis à jour. |
| `views/account_move_views.xml` | le champ `checked` n'existe plus dans `view_move_form` : les champs TVA vont dans un groupe « Déclaration TVA » ajouté à `//group[@id='other_tab_group']` (onglet Autres informations), visible sur les factures fournisseurs ; la colonne de liste s'ancre toujours après `status_in_payment`. |
| `views/declaration_tva_views.xml` | icône du bouton statistique `fa-file-text-o` → `receipt_long` (Material) ; `<i class="fa fa-check-circle"/>` retiré ; colonne/champ `tva_regime`. |
| `wizard/wizard_declaration_tva_views.xml` | champ `tva_regime` (radio) ; `<i class="fa fa-exclamation-triangle"/>` retiré. |
| `tests/` | nouveau (voir plus bas). |
| `scripts/declaration_tva_shell_exemple.py` | script `odoo shell` de rendu réel (société l10n_ma, 3 factures, paiement, assistant, XML écrit dans `/tmp` du conteneur, rollback). |

Décisions : `custom_company_ma` non porté (identifiants dans `doosys_cabinet`) ; la logique métier (format XML, règles
de déduction, codes mode de paiement) est reprise telle quelle ; le régime encaissement/débit du dossier n'est
**qu'informatif** (stocké sur la déclaration, absent du XML : le cahier SIMPL-TVA n'a pas de balise pour cela).

## Pièges Odoo 20 nouveaux (à recopier dans PIEGES-ODOO20-doo6.md)

- **Champ `Binary` : écrire des `bytes` lève `TypeError: … use BinaryValue instead of bytes`** (seul le champ `raw`
  accepte des octets). Écrire une chaîne base64 (`b64encode(x).decode()`), ou un dict `{'filename', 'content'}` ;
  lire `record.champ.content` (octets bruts, déjà décodés).
- **ICE validé par `stdnum.ma.ice`** (clé mod 97) dès l'écriture de `ma_ice` / `additional_identifiers['MA_ICE']` :
  une valeur inventée lève `ValidationError: Invalid identifier … (ICE)`. Valeurs valides pour les tests :
  `001561191000066`, `001234567000062`, `002345678000031` (générer avec `stdnum.ma.ice.is_valid`).
- `view_move_form` : plus de `field[@name='checked']` dans l'onglet Other Info → ancrer sur
  `//group[@id='other_tab_group']` (unique) ; `status_in_payment` reste dans `view_invoice_tree`.
- Plus aucun `fa-*` dans les vues `account` : icône de `<button class="oe_stat_button">` = nom Material
  (`receipt_long`, `attach_money`…) ; les `<i class="fa fa-…"/>` décoratifs sont à retirer.
- `from odoo import _` échoue en import isolé (`python3 -c`) ; forme sûre : `from odoo.tools.translate import _`,
  avec `_("… %s", arg)` (plus de `%` après l'appel).
- Tests de localisation : `@classmethod` + `@AccountTestInvoicingCommon.setup_country('ma')` +
  `@AccountTestInvoicingCommon.setup_chart_template('ma')` sur `setUpClass` ; `_test_user_groups = None` ;
  taxes du plan par `env['account.chart.template'].with_company(c).ref('vat_in_20_146')`. Les taxes d'achat
  `l10n_ma` sont toutes `tax_exigibility='on_payment'` (TVA sur encaissement) ; aucune taxe d'achat à 0 % dans le
  plan (à créer si besoin). `company_data['default_journal_cash']` existe (journal créé par le common).
- Paiement en test : `env['account.payment.register'].with_context(active_model='account.move', active_ids=…)
  .create({...})._create_payments()` → paiement lettré, retrouvé par `move._get_reconciled_payments()`.
- Le conteneur ne peut pas écrire dans `/mnt/addons` (bind mount du propriétaire hôte) : un script `odoo shell` écrit
  dans `/tmp` du conteneur puis `docker cp doo6-demo-odoo:/tmp/x .`. Un `odoo shell` lisant un script sur stdin
  s'exécute puis sort ; `env.cr.rollback()` en fin pour ne rien laisser (les séquences `ir.sequence`, elles,
  sont consommées).

## Tests (`addons/declaration_tva/tests/test_declaration_tva.py`, `--test-tags /declaration_tva`)

**5 tests, 0 échec, 0 erreur** (≈ 7 s hors chargement), société au plan `ma`, IF société `12345678`, deux
fournisseurs avec ICE/IF, un client :

1. `test_01_releve_deduction_encaissement` : 3 factures fournisseurs (1 000 HT à 20 %, 500 HT à 10 %, 300 HT
   exonéré) + 2 factures clients (TVA collectée 400 + 100 = 500, vérifiée hors relevé), paiement banque (→ mp 4
   virement, dpai = date du paiement) et espèces (→ mp 1) ; assistant : 3 lignes (clients exclus), montants
   HT/TVA/TTC/taux, IF/ICE/nom, mp et dpai, **TVA déductible 250**, HT 1 800 ; confirmation : déclaration `done`,
   nom de fichier, ZIP → XML parsé lxml : racine, IF société, annee/periode/regime, 3 `rd`, ICE et IF des
   fournisseurs, formats `1000.00`/`20.00`/`100`/`mp/id`/dates ; marquage des factures ; champs
   `payment_mode_display`/`payment_date_display`.
2. `test_02_redeclaration_garde_fou` : refus (`UserError`) d'une facture déjà déclarée, passage avec « Forcer la
   re-déclaration », `has_already_declared`, retour aux paramètres.
3. `test_03_validations` : période absente, que des factures clients, IF société manquant → `UserError`.
4. `test_04_dossier_cabinet_defaults_regime_debit_trimestriel` : dossier cabinet (trimestriel, débit) rattaché à
   la société → `default_get` donne regime 2 / debit, `default_regime` du contexte prioritaire, onchange société ;
   relevé T1 : XML `regime=2`, `periode=1`, déclaration `tva_regime='debit'`, période marquée
   « 2026-T1 (Janvier - Mars) ».
5. `test_05_prorata` : prorata 70 → lignes, déclaration et balise `<prorata>70</prorata>`.

Rendu réel : `scripts/declaration_tva_shell_exemple.py` via `odoo shell` sur `port_e` → XML sauvegardé dans
`/tmp/claude-1000/s/712275468869/scratchpad/declaration_tva_exemple.xml` (bien formé, 3 `rd`), base inchangée.
Pas de rapport PDF dans le module : rien à rendre en QWeb.

## Règles métier à vérifier par l'expert-comptable (non modifiées : portage, pas réécriture)

- **Une facture = une ligne `rd` au taux de la première taxe de la première ligne** (`_get_dominant_tax_rate`) : une
  facture multi-taux sort avec un seul `tx` et les totaux de la facture ; le cahier SIMPL-TVA attend une ligne par taux.
- **Facture non payée : `dpai` = date de facture et `mp/id` = 7**. En régime encaissement, une facture non payée
  n'ouvre pas droit à déduction ; le module ne filtre pas et ne tient pas compte du `tva_regime`. Seul le premier
  paiement est pris (paiements partiels ignorés).
- Codes mode de paiement : banque + méthode `manual` ⇒ 4 (virement) ; chèque uniquement via `check_printing`
  (module `account_check_printing`) ; codes 5 (effet) et 6 (compensation) jamais produits.
- Aucun filtre sur la période : l'assistant prend toutes les factures sélectionnées, quel que soit leur mois.
- Seules les `in_invoice` sont retenues : les avoirs fournisseurs (`in_refund`) sont ignorés.
- `des` = libellé de la première ligne uniquement ; `prorata` écrit sans décimale.
- Le bouton statistique « Factures » de la déclaration ouvre **toutes** les factures fournisseurs (action standard),
  pas celles de la déclaration (comportement d'origine).

## Reste à faire / douteux

- Décider si le régime d'exigibilité (encaissement/débit) doit **piloter** le relevé (exclure les factures non payées
  en encaissement, une ligne par taux) : ce serait une évolution métier, hors portage.
- Le `_get_periode_label` trimestriel donne des noms de fichier/périodes longs (`T1_Janvier_-_Mars`) : garder ou
  raccourcir (`T1`) selon ce que le portail SIMPL accepte pour le nom du ZIP (le contenu XML n'est pas concerné).
- Installer sur `demo` / `cab_demo` quand le propriétaire le décide ; `port_e` peut être supprimée.
