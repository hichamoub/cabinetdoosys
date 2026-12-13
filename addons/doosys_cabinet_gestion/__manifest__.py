{
    'name': 'Doosys Cabinet — base de gestion client',
    'version': '20.0.1.0.0',
    'category': 'Accounting/Cabinet',
    'summary': 'Mode « gestion » d\'un dossier : le client saisit ventes, achats, stock et facturation dans sa société ; '
               'le cabinet revoit, marque et verrouille les périodes.',
    'description': """
Doosys Cabinet — gestion
========================
* Groupe « Client — gestion » : utilisateur interne limité à sa société (ventes, achats, stock, facturation), sans accès au cabinet.
* Activation par dossier : création des utilisateurs client, paramétrage automatique (journaux, séquences, taxes l10n_ma déjà chargées).
* Revue par période (``cabinet.period.review``) : mois ouvert → revu → verrouillé ; le verrouillage pose les dates de blocage
  (ventes, achats, TVA, exercice) sur la société du client ; les écritures sont marquées « revues ».
""",
    'author': 'Doosys',
    'website': 'https://doo6.ma',
    'license': 'AGPL-3',
    'depends': ['doosys_cabinet', 'sale_management', 'purchase', 'stock', 'account', 'account_lock_date_update'],
    'data': [
        'security/gestion_security.xml',
        'security/ir.access.csv',
        'data/ir_cron_data.xml',
        'views/cabinet_period_review_views.xml',
        'views/cabinet_dossier_views.xml',
        'views/account_move_views.xml',
        'views/gestion_menus.xml',
    ],
    'installable': True,
}
