"""Jeu de données commun aux tests RAS : société au plan comptable marocain
(l10n_ma), fournisseur soumis à la retenue, article soumis, facture
fournisseur et paiement avec retenue via l'assistant « Payer »."""
from datetime import date

from odoo import Command, fields
from odoo.addons.account.tests.common import AccountTestInvoicingCommon


class RasCommon(AccountTestInvoicingCommon):

    @classmethod
    @AccountTestInvoicingCommon.setup_country('ma')
    @AccountTestInvoicingCommon.setup_chart_template('ma')
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.company
        # IF / ICE de la société : champs doosys_ma_identifiers de son partenaire
        cls.company.partner_id.write({
            'ma_if': '40123456',
            'ma_ice': '001234567000062',
        })
        cls.company.write({
            'ras_seuil_tva': 5000.0,
            'ras_oblige_retenue_is': True,
            'ras_oblige_retenue_ir': True,
        })

        Tax = cls.env['account.tax']
        cls.tva20 = Tax.search([
            ('company_id', '=', cls.company.id),
            ('type_tax_use', '=', 'purchase'),
            ('amount_type', '=', 'percent'),
            ('amount', '=', 20),
            ('ras_is_retenue_source', '=', False),
        ], order='id', limit=1)
        assert cls.tva20, "Pas de TVA achat 20 % dans le plan l10n_ma"

        def ras_tax(ras_type, taux, tva=None):
            domain = [
                ('company_id', '=', cls.company.id),
                ('ras_is_retenue_source', '=', True),
                ('ras_type', '=', ras_type),
                ('ras_taux_legal', '=', taux),
            ]
            if tva is not None:
                domain.append(('ras_taxe_tva_reference_id.amount', '=', tva))
            return Tax.search(domain, limit=1)

        # Taxes RAS créées au chargement du plan comptable (_post_load_data)
        cls.ras_tva_75_20 = ras_tax('tva', 75.0, 20.0)
        cls.ras_tva_100_20 = ras_tax('tva', 100.0, 20.0)
        cls.ras_is_5 = ras_tax('is', 5.0)
        cls.ras_ir_10 = ras_tax('ir', 10.0)
        cls.ras_export_10 = ras_tax('export', 10.0)

        cls.maroc = cls.env.ref('base.ma')
        cls.categorie_conseil = cls.env.ref(
            'ras_configuration_fiches.categ_remun_conseil_formation'
        )

        # Fournisseur personne morale, ARF valide (délivrée aujourd'hui)
        cls.fournisseur = cls.env['res.partner'].create({
            'name': "Atlas Conseil SARL",
            'is_company': True,
            'country_id': cls.maroc.id,
            'ma_if': '12345678',
            'ma_ice': '001561191000066',
            'ras_type_fournisseur': 'societe',
            'ras_soumis_is': True,
            'ras_date_delivrance_attestation': fields.Date.today(),
        })
        # Fournisseur personne physique au RNR (RAS IR 10 %), sans ARF
        cls.fournisseur_pp = cls.env['res.partner'].create({
            'name': "Karim Bennani",
            'is_company': False,
            'country_id': cls.maroc.id,
            'ma_if': '87654321',
            'ras_type_fournisseur': 'personne_physique',
            'ras_regime_fiscal': 'rnr',
        })

        cls.produit = cls.env['product.product'].create({
            'name': "Prestation de conseil",
            'type': 'service',
            'list_price': 10000.0,
            'standard_price': 10000.0,
            'property_account_expense_id': cls.company_data['default_account_expense'].id,
            'supplier_taxes_id': [Command.set(cls.tva20.ids)],
            'ras_categorie': 'soumis',
            'ras_categorie_remuneration_id': cls.categorie_conseil.id,
            'ras_soumis_tva': True,
            'ras_soumis_is': True,
        })

    # ------------------------------------------------------------------
    # Aides
    # ------------------------------------------------------------------
    @classmethod
    def _creer_facture(cls, partner=None, montant_ht=10000.0, invoice_date=date(2026, 3, 10), ref="F-2026-001"):
        facture = cls.env['account.move'].create({
            'move_type': 'in_invoice',
            'partner_id': (partner or cls.fournisseur).id,
            'invoice_date': invoice_date,
            'date': invoice_date,
            'ref': ref,
            'invoice_line_ids': [Command.create({
                'product_id': cls.produit.id,
                'quantity': 1,
                'price_unit': montant_ht,
                'tax_ids': [Command.set(cls.tva20.ids)],
            })],
        })
        facture.action_post()
        return facture

    @classmethod
    def _ouvrir_paiement(cls, facture, payment_date=date(2026, 3, 20)):
        return cls.env['account.payment.register'].with_context(
            active_model='account.move', active_ids=facture.ids,
        ).create({'payment_date': payment_date})

    @classmethod
    def _assistant_ras(cls, register):
        action = register.action_calculer_ras()
        return cls.env[action['res_model']].with_context(action['context']).create({})

    @classmethod
    def _payer_avec_ras(cls, facture, payment_date=date(2026, 3, 20)):
        """Flux complet : « Payer » → « Calculer la RAS » → « Appliquer au
        paiement » → « Créer le paiement ». Retourne (paiement, assistant RAS)."""
        register = cls._ouvrir_paiement(facture, payment_date)
        wizard = cls._assistant_ras(register)
        wizard.action_enregistrer()
        payments = register._create_payments()
        return payments, wizard

    def _lignes_compte(self, move, code):
        return move.line_ids.filtered(
            lambda l: l.account_id.with_company(move.company_id).code == code
        )
