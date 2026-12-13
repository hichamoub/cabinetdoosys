{
    "name": "État 9421 Maroc (traitements et salaires)",
    "version": "20.0.2.0.0",
    "author": "Doosys, nikouri",
    "category": "Payroll",
    "summary": "Génération de l'état annuel 9421 des traitements et salaires pour la DGI (Maroc)",
    "license": "LGPL-3",
    "depends": ["payroll", "infos_employe", "hr_parametrage"],
    "data": [
        "security/ir.access.csv",
        "data/rapport_9421_config.xml",
        "report/report_9421_template.xml",
        "views/wizard_9421_views.xml",
        "views/historique_9421_views.xml",
        "views/config_9421_views.xml",
    ],
    "installable": True,
    "auto_install": False,
}
