from odoo import fields, models

ENGINES = [('tesseract', "Tesseract (sans LLM)"), ('llm', "LLM"), ('tesseract+llm', "Tesseract puis LLM"), ('none', "Aucune extraction")]


class CabinetPieceType(models.Model):
    _name = 'cabinet.piece.type'
    _description = "Type de pièce comptable"
    _order = 'sequence, name'

    name = fields.Char(required=True, translate=True)
    code = fields.Char(required=True)
    sequence = fields.Integer(default=10)
    active = fields.Boolean(default=True)
    kind = fields.Selection([('achat', "Facture d'achat"), ('vente', "Facture de vente"), ('banque', "Relevé bancaire"),
                             ('caisse', "Caisse"), ('frais', "Note de frais"), ('social', "Social / paie"),
                             ('fiscal', "Fiscal"), ('juridique', "Juridique"), ('autre', "Autre")], required=True, default='achat')
    engine = fields.Selection(ENGINES, string="Moteur d'extraction", default='tesseract', required=True,
                              help="Moteur par défaut pour ce type ; le cabinet peut le changer dans la configuration.")
    auto_propose = fields.Boolean("Proposer automatiquement l'écriture", default=True,
                                  help="Après extraction, crée la proposition (facture brouillon) sans attendre.")
    expected_monthly = fields.Boolean("Attendue chaque mois", help="Relevé bancaire, caisse… : signalée manquante si absente sur un mois.")
    move_type = fields.Selection([('in_invoice', "Facture fournisseur"), ('out_invoice', "Facture client"),
                                  ('in_refund', "Avoir fournisseur"), ('out_refund', "Avoir client"), ('entry', "Écriture")],
                                 string="Type d'écriture proposée")
    description = fields.Text(translate=True)
    nextcloud_subfolder = fields.Char("Sous-dossier Nextcloud", help="Par défaut le code du type.")

    _code_uniq = models.Constraint('UNIQUE(code)', "Le code du type de pièce doit être unique.")
