{
    'name': "Cabinet : connecteur de synchronisation",
    'summary': "Synchronise la base d'un client (pile cabinet, pile d'extension ou Odoo externe) avec la base du cabinet",
    'version': '20.0.1.0.0',
    'category': 'Accounting',
    'author': "Doosys",
    'website': "https://doo6.ma",
    'license': 'LGPL-3',
    'depends': ['doosys_cabinet_pieces', 'queue_job'],
    'data': [
        'security/ir.access.csv',
        'data/queue_job_data.xml',
        'data/ir_cron_data.xml',
        'views/cabinet_sync_views.xml',
        'views/cabinet_dossier_views.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'doosys_cabinet_connector/static/src/dashboard_sync.xml',
        ],
    },
    'installable': True,
    'application': False,
    'description': """
Connecteur cabinet ↔ client (conception § 3.3, lot 6)
=======================================================
* Un **point de synchronisation** (`cabinet.sync.endpoint`) par base cliente : URL, base, utilisateur technique, clé API
  lue dans une variable d'environnement (ou saisie), sens (montant, descendant, les deux), fréquence.
* **Flux montant** (client → cabinet) : tiers, produits, factures et écritures validées, paiements, lignes de relevés,
  pièces jointes des factures (→ `cabinet.piece`, source « Connecteur client »).
* **Flux descendant** (cabinet → client) : plan comptable, taxes, journaux, tiers validés, dates de verrouillage,
  écritures d'OD du comptable.
* Mécanique : JSON-RPC standard (Odoo 16 → 20 côté client, en-tête `X-Odoo-Database`), horodatage `write_date`,
  table de correspondance (`cabinet.sync.map`) avec empreinte pour ne rejouer que ce qui a changé, lots `queue_job`
  rejouables, journal par exécution (`cabinet.sync.job`) avec erreurs par enregistrement, alerte dans le tableau de bord.
""",
}
