# Balance Doosys — Bilan / CPC / ESG (CGNC) sur MIS Builder

Module Odoo 20 **communautaire** qui produit les états de synthèse du plan comptable
marocain (CGNC) — **Bilan actif**, **Bilan passif**, **CPC**, **ESG** (soldes
intermédiaires de gestion) et **tableau des immobilisations** (T04) — sous forme de
rapports [OCA mis_builder](https://github.com/OCA/mis-builder), pour un exercice N et son
exercice N-1, avec export PDF et XLSX.

- **Version** : 20.0.3.0.0 (la 18.0.2.1.0 reposait sur le tableur Enterprise `documents_spreadsheet`)
- **Licence** : LGPL-3
- **Auteur** : Doosys
- **Dépendances** : `account`, `l10n_ma`, `mis_builder` (avec `date_range`, `report_xlsx`)

## Fonctionnement

| Élément | Rôle |
|---|---|
| `cgnc_rubriques.py` | **Table unique** des rubriques : pour chaque état, les lignes (code KPI, libellé, style) et leurs expressions mis_builder (`balp[211%]` = variation débit − crédit des comptes 211* sur l'exercice, écritures comptabilisées). Reprend exactement les préfixes des formules `BALANCE_DOOSYS` du classeur 18.0, cellule par cellule (`row` = ligne, `columns` = colonnes du tableur). |
| `tools/gen_mis_report_xml.py` | Génère `data/mis_report_cgnc.xml` (gabarits `mis.report`, sous-KPI, KPI, expressions) depuis la table. **À relancer après toute modification de la table** ; un test échoue sinon. |
| `tools/extract_template.py` | Extrait feuille → cellule → formule du JSON 18.0 (sert à comparer la table à la source). |
| `balance.doosys.cgnc` (modèle abstrait) | Crée ou réutilise, pour (état, société, exercice), un `mis.report.instance` à deux colonnes (N, N-1) ; relit les valeurs par cellule du tableur d'origine (`get_statement_values`) pour la liasse IS. |
| Assistant **Comptabilité → Rapports → États CGNC → Bilan / CPC / ESG** | Société, exercice (défaut : dernier exercice clos), états à produire ; boutons Ouvrir, PDF, XLSX. |
| `mis.report.instance.cgnc_key` | Clé `état:société:début:fin` qui évite les doublons ; menu « États générés ». |

Colonnes : le Bilan actif a trois sous-KPI (Brut, Amortissements et provisions, Net) ; la
colonne N-1 ne montre que le Net. Le CPC a trois sous-KPI (Propres à l'exercice, Exercices
précédents = comptes …8, Totaux) ; la colonne N-1 ne montre que les Totaux. Le T04 a une
colonne « début » (N-1), une colonne « fin » (N) et une colonne de comparaison « Acquisitions ».

## Limites (héritées de la version 18.0)

- **Variation de l'exercice** : `balp` additionne les mouvements de la période, comme
  `BALANCE_DOOSYS`. Les soldes du Bilan supposent les à-nouveaux comptabilisés au premier
  jour de l'exercice.
- Les formules d'origine jugées douteuses sont reproduites telles quelles et listées dans
  `cgnc_rubriques.DOUTES` (dont le signe des amortissements au Bilan actif, drapeau
  `NET_EQUALS_BRUT_MINUS_AMORT`) ; les cellules N-1 dont la formule différait de la
  formule N sont dans `DIVERGENCES`.
- Les gabarits sont rechargés à chaque mise à jour du module (pas de `noupdate`) : une
  retouche manuelle d'un KPI dans la base est écrasée par `-u balance_doosys`.
