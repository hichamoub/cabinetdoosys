{
    'name': 'Doosys Cabinet — gestion de cabinet comptable',
    'version': '20.0.1.0.0',
    'category': 'Accounting/Cabinet',
    'summary': 'Dossiers clients, échéancier fiscal et social marocain, missions, honoraires et tableau de bord '
               'pour cabinets d\'expertise comptable (plateforme doo6).',
    'description': """
Doosys Cabinet
==============
Cœur de la plateforme doo6 pour cabinets d'expertise comptable au Maroc :

* Dossiers clients : société cliente (multi-société), régime IS/IR, TVA mensuelle/trimestrielle, encaissement/débit,
  exercice, responsable et chef de mission, mode d'implantation (dépôt, gestion, base dédiée, pile d'extension, externe),
  lettre de mission (contrat récurrent), état de santé.
* Types d'obligations et échéancier généré par dossier (TVA, acomptes et liasse IS, IR, CNSS/AMO, état 9421,
  rémunérations versées à des tiers, retenues à la source, taxe professionnelle, tenue mensuelle, AGO…).
* Missions : projet par dossier, tâches créées automatiquement depuis les obligations, feuilles de temps.
* Identifiants marocains sur les partenaires (ICE natif Odoo, IF, RC, CNSS, TP) : module socle doosys_ma_identifiers.
* Groupes : Collaborateur, Chef de mission, Associé.
""",
    'author': 'Doosys',
    'website': 'https://doo6.ma',
    'license': 'AGPL-3',
    'depends': ['account', 'l10n_ma', 'project', 'hr_timesheet', 'contract', 'mail', 'doosys_ma_identifiers'],
    'data': [
        'security/cabinet_security.xml',
        'security/ir.access.csv',
        'data/ir_sequence_data.xml',
        'data/cabinet_obligation_type_data.xml',
        'data/ir_cron_data.xml',
        'views/cabinet_obligation_type_views.xml',
        'views/cabinet_obligation_views.xml',
        'views/cabinet_dossier_views.xml',
        'views/res_partner_views.xml',
        'views/project_views.xml',
        'views/cabinet_menus.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'doosys_cabinet/static/src/dashboard/dashboard.js',
            'doosys_cabinet/static/src/dashboard/dashboard.xml',
            'doosys_cabinet/static/src/dashboard/dashboard.scss',
        ],
    },
    'demo': ['demo/cabinet_demo.xml'],
    'installable': True,
    'application': True,
}
