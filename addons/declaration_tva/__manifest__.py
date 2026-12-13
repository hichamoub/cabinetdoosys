{
    'name': 'Déclaration TVA (relevé de déduction SIMPL-TVA)',
    'version': '20.0.1.0.0',
    'category': 'Accounting/Localizations',
    'summary': 'Génération du relevé de déduction TVA (XML SIMPL-TVA)',
    'description': """
        Génération de la déclaration TVA EDI conforme au cahier des charges SIMPL-TVA v2.0.
        - Sélection des factures fournisseurs à déclarer
        - Assistant de configuration (année, périodicité, période, prorata, régime encaissement/débit)
        - Tableau de synthèse modifiable avant confirmation
        - Génération du fichier XML compressé en ZIP
        - Marquage automatique des factures déclarées

        Portage Odoo 18 → Odoo 20 (plateforme doo6) : les identifiants marocains (IF, ICE) viennent du module
        socle doosys_ma_identifiers (res.partner.ma_if / ma_ice) ; si doosys_cabinet est installé, le dossier
        cabinet de la société fournit la périodicité et le régime TVA par défaut de l'assistant.
    """,
    'author': 'Custom nikouri, Doosys',
    'website': 'https://doo6.ma',
    'depends': ['account', 'doosys_ma_identifiers'],
    'data': [
        'security/ir.access.csv',
        'views/account_move_views.xml',
        'views/declaration_tva_views.xml',
        'wizard/wizard_declaration_tva_views.xml',
    ],
    'installable': True,
    'application': False,
    'license': 'LGPL-3',
}
