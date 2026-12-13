# -*- coding: utf-8 -*-
{
    'name': 'Déclaration IS (liasse fiscale SIMPL-IS)',
    'version': '20.0.3.0.0',
    'category': 'Accounting/Localizations',
    'summary': 'Génération de la liasse fiscale IS - fichier XML SIMPL-IS (tableaux 1, 2, 6, 11, 32)',
    'description': """
        Module de déclaration de l'Impôt sur les Sociétés (IS).
        Génère le fichier XML de la liasse IS (Bilan actif, Bilan passif, CPC, tableau des
        immobilisations, ESG) à partir des états CGNC de Balance Doosys (MIS Builder), puis
        l'archive en ZIP dans l'historique des déclarations.

        Portage Odoo 18 → Odoo 20 (plateforme doo6) : les valeurs ne sont plus lues dans le
        gabarit de tableur Enterprise mais dans les rapports mis_builder (service
        balance.doosys.cgnc) ; l'identifiant fiscal vient du module socle doosys_ma_identifiers
        (res.partner.ma_if de la société).
    """,
    'author': 'Khadija, Doosys',
    'website': 'https://doo6.ma',
    'depends': ['account', 'balance_doosys', 'doosys_ma_identifiers'],
    'data': [
        'security/ir.access.csv',
        'wizard/declaration_is_wizard_views.xml',
        'views/declaration_is_history_views.xml',
        'views/declaration_is_menu.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
