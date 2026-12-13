# -*- coding: utf-8 -*-
{
    "name": "Balance Doosys — Démonstration",
    "version": "20.0.3.1.0",
    "category": "Accounting/Localizations",
    "summary": "Écritures de démonstration d'une PME marocaine et états CGNC (Bilan, CPC, ESG) prêts à consulter",
    "description": """
Jeu de démonstration du module Balance Doosys.

À l'installation, le module passe sur l'exercice précédent et l'exercice en cours des
écritures cohérentes d'une PME marocaine (capital, emprunt, immobilisations, achats,
ventes, encaissements, salaires, loyer, intérêts, amortissements) sur une société au
plan comptable marocain et sans écritures comptabilisées (la société courante si elle convient,
sinon la première qui convient, sinon une société « Démo CGNC (Maroc) » créée pour l'occasion :
une société qui tient déjà une vraie comptabilité n'est jamais touchée), puis crée les
rapports MIS Builder Bilan actif, Bilan passif, CPC, ESG et tableau des immobilisations
des deux exercices.

La désinstallation supprime ces écritures ; les rapports restent dans MIS Builder.
    """,
    "author": "Doosys",
    "website": "https://doo6.ma",
    "license": "LGPL-3",
    "depends": ["balance_doosys", "l10n_ma"],
    "data": [],
    "post_init_hook": "post_init_hook",
    "uninstall_hook": "uninstall_hook",
    "installable": True,
    "application": False,
}
