{
    'name': 'Doosys Cabinet — fiscal Maroc',
    'version': '20.0.1.0.0',
    'category': 'Accounting/Cabinet',
    'summary': "Relie l'échéancier du cabinet aux assistants de déclaration marocains (SIMPL-TVA, RAS, liasse IS) "
               "et archive les fichiers produits sur l'obligation (visibles au portail client).",
    'description': """
Doosys Cabinet — fiscal Maroc
=============================
* Depuis une obligation TVA (mensuelle ou trimestrielle), « Préparer la déclaration » ouvre l'assistant SIMPL-TVA
  pré-rempli (société du dossier, année, période, factures fournisseurs de la période non encore déclarées).
* Le ZIP SIMPL-TVA généré est attaché à l'obligation, qui passe « En cours » ; le dépôt (référence SIMPL) la clôture.
* Même pont pour les retenues à la source (RAS mensuelle) et la liasse IS (exercice du dossier) ; le Bilan / CPC CGNC
  (balance_doosys sur mis_builder) alimente la liasse.
""",
    'author': 'Doosys',
    'website': 'https://doo6.ma',
    'license': 'AGPL-3',
    'depends': ['doosys_cabinet', 'declaration_tva', 'ras_declaration', 'declaration_is'],
    'data': [
        'data/cabinet_obligation_type_data.xml',
        'views/cabinet_obligation_views.xml',
        'views/declaration_tva_views.xml',
        'views/ras_declaration_views.xml',
    ],
    'installable': True,
    'auto_install': True,
}
