{
    'name': 'Doosys Cabinet — pièces et extraction (OCR / LLM)',
    'version': '20.0.1.0.0',
    'category': 'Accounting/Cabinet',
    'summary': 'Réception des pièces comptables (portail, mail, Telegram, scan, API), extraction Tesseract et/ou LLM, '
               'propositions d\'écritures à valider, mémoire fournisseur, pièces manquantes, archivage Nextcloud.',
    'description': """
Doosys Cabinet — pièces
=======================
* ``cabinet.piece`` : fichier (PDF, image), dossier, société, type, source, statut
  reçue → extraite → à valider → comptabilisée / rejetée, champs extraits + JSON brut + confiance, lien écriture.
* Moteur d'extraction par cabinet et par type : ``tesseract`` (sans LLM), ``llm``, ``tesseract+llm`` via le service
  ``cabinet-ocr`` de la pile ; exécution asynchrone avec ``queue_job``.
* Proposition : facture fournisseur / client brouillon avec tiers reconnu (ICE, IF, nom), compte et taxe
  mémorisés par tiers (``cabinet.piece.memory``) ; validation en un clic ; dédoublonnage par empreinte.
* Alias mail par dossier (une pièce par pièce jointe), pièces attendues par période et manquantes.
* Archivage dans le dossier Nextcloud du client (``fs.storage`` WebDAV) : ``<dossier>/<année>/<mois>/<type>/``.
""",
    'author': 'Doosys',
    'website': 'https://doo6.ma',
    'license': 'AGPL-3',
    'depends': ['doosys_cabinet', 'queue_job', 'fs_storage', 'fs_attachment'],
    'external_dependencies': {'python': ['requests']},
    'data': [
        'security/pieces_security.xml',
        'security/ir.access.csv',
        'data/ir_sequence_data.xml',
        'data/cabinet_piece_type_data.xml',
        'data/queue_job_data.xml',
        'data/ir_cron_data.xml',
        'data/mail_data.xml',
        'wizard/cabinet_piece_upload_views.xml',
        'views/cabinet_piece_type_views.xml',
        'views/cabinet_piece_views.xml',
        'views/cabinet_piece_memory_views.xml',
        'views/cabinet_dossier_views.xml',
        'views/account_move_views.xml',
        'views/res_config_settings_views.xml',
        'views/pieces_menus.xml',
    ],
    'demo': ['demo/pieces_demo.xml'],
    'post_init_hook': 'post_init_hook',
    'installable': True,
    'application': False,
}
