# -*- coding: utf-8 -*-
{
    "name": "Balance Doosys — Bilan / CPC / ESG (CGNC) sur MIS Builder",
    "version": "20.0.3.0.0",
    "category": "Accounting/Localizations",
    "summary": "États de synthèse marocains (Bilan actif, Bilan passif, CPC, ESG, tableau des immobilisations) "
               "en rapports MIS Builder, exercice N et N-1, PDF et XLSX",
    "description": """
Balance Doosys
==============
États de synthèse du plan comptable marocain (CGNC) calculés par OCA mis_builder :

* gabarits ``mis.report`` Bilan actif (brut / amortissements / net), Bilan passif, CPC
  (opérations propres / exercices précédents / totaux), ESG et tableau des immobilisations,
  générés depuis la table unique ``cgnc_rubriques.py`` (préfixes de comptes = formules
  ``BALANCE_DOOSYS`` du classeur Bilan/CPC 18.0) ;
* assistant « Bilan / CPC / ESG » : pour une société et un exercice, crée (ou réutilise)
  les rapports avec les colonnes N et N-1, les ouvre, les imprime en PDF ou les exporte en XLSX ;
* service ``balance.doosys.cgnc`` relisant les valeurs cellule par cellule pour la liasse
  SIMPL-IS (module ``declaration_is``).

Portage Odoo 18 Enterprise (documents_spreadsheet / spreadsheet_account) → Odoo 20 communautaire
(plateforme doo6) : plus aucune dépendance au tableur.
    """,
    "author": "Doosys",
    "website": "https://doo6.ma",
    "license": "LGPL-3",
    "depends": ["account", "l10n_ma", "mis_builder"],
    "data": [
        "security/ir.access.csv",
        "data/mis_report_style.xml",
        "data/mis_report_cgnc.xml",
        "wizard/bilan_cpc_views.xml",
    ],
    "installable": True,
    "application": False,
}
