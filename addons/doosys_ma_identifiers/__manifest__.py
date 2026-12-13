{
    'name': 'Identifiants marocains des partenaires (ICE, IF, RC, CNSS, TP)',
    'version': '20.0.1.0.0',
    'category': 'Accounting/Localizations',
    'summary': "ICE (identifiant natif Odoo), IF, RC, tribunal du RC, CNSS et taxe professionnelle sur les partenaires ; "
               "page « Identifiants Maroc » de la fiche partenaire.",
    'description': """
Identifiants marocains des partenaires
======================================
Socle commun des modules fiscaux marocains (déclaration TVA, liasse IS, retenue à la source)
et du cœur de la plateforme doo6 (doosys_cabinet) :

* ``res.partner.ma_ice`` : ICE, stocké dans l'identifiant additionnel natif d'Odoo 20 (``MA_ICE``,
  validé par ``stdnum``), exposé comme champ (calcul, écriture, recherche) ;
* ``ma_if`` (identifiant fiscal DGI), ``ma_rc`` / ``ma_rc_city`` (registre du commerce et tribunal),
  ``ma_cnss`` (affiliation CNSS), ``ma_tp`` (taxe professionnelle) ;
* page « Identifiants Maroc » sur la fiche des partenaires de type société.

Aucune dépendance au cabinet : installable sur un Odoo 20 d'entreprise seul.
""",
    'author': 'Doosys',
    'website': 'https://doo6.ma',
    'license': 'LGPL-3',
    'depends': ['base'],
    'data': [
        'views/res_partner_views.xml',
    ],
    'installable': True,
    'application': False,
}
