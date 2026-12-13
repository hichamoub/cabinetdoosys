{
    'name': 'Doosys Cabinet — portail client',
    'version': '20.0.1.0.0',
    'category': 'Accounting/Cabinet',
    'summary': 'Espace client du cabinet : situation, dépôt de pièces (glisser-déposer, photo mobile), saisie simple '
               'vente / achat / frais, échéances, documents produits, demandes.',
    'description': """
Doosys Cabinet — portail client
===============================
``/my/cabinet`` : pour chaque dossier du client connecté

* **Situation** : chiffre d'affaires, achats, résultat provisoire, TVA estimée de la période, factures en retard,
  honoraires du cabinet, pièces en attente et manquantes.
* **Pièces** : dépôt de fichiers (PDF, images, photo depuis le mobile), suivi reçue → extraite → comptabilisée.
* **Saisie simple** : vente, achat ou frais sans notion comptable (tiers, date, montant TTC, taux) → pièce « extraite » proposée au cabinet.
* **Échéances** : obligations fiscales et sociales du dossier et leur statut.
* **Documents** : déclarations, accusés et quittances déposés par le cabinet sur les obligations.
* **Demandes** : tickets vers le cabinet (``helpdesk_mgmt``).
""",
    'author': 'Doosys',
    'website': 'https://doo6.ma',
    'license': 'AGPL-3',
    'depends': ['doosys_cabinet_pieces', 'portal', 'helpdesk_mgmt'],
    'data': [
        'security/ir.access.csv',
        'data/portal_entry_data.xml',
        'views/portal_templates.xml',
        'views/cabinet_dossier_views.xml',
    ],
    'assets': {
        'web.assets_frontend': [
            'doosys_cabinet_portal/static/src/portal.js',
            'doosys_cabinet_portal/static/src/portal.scss',
        ],
    },
    'installable': True,
}
