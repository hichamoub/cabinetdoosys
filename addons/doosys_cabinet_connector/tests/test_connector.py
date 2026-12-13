import base64
from datetime import date
from unittest.mock import patch

from odoo import Command
from odoo.tests import tagged
from odoo.addons.account.tests.common import AccountTestInvoicingCommon
from odoo.addons.queue_job.tests.common import trap_jobs

from .common import LocalClient


@tagged('post_install', '-at_install')
class TestConnector(AccountTestInvoicingCommon):
    """La société « client » (company_data_2) joue l'Odoo du client ; la société company_data est la société du dossier
    dans la base cabinet. Le client RPC est remplacé par un client local qui lit et écrit sur la société « client »."""

    @classmethod
    @AccountTestInvoicingCommon.setup_country('ma')
    def setUpClass(cls):
        super().setUpClass()
        cls.env.user.sudo().write({'group_ids': [Command.link(cls.env.ref('doosys_cabinet.group_cabinet_chef').id)]})
        cls.cabinet_company = cls.company_data['company']
        cls.company_data_2 = cls.setup_other_company(name='Odoo du client')
        cls.remote_company = cls.company_data_2['company']
        cls.env.user.sudo().write({'company_ids': [Command.link(cls.remote_company.id)]})
        cls.partner_client = cls.env['res.partner'].create({'name': "Atlas Sync SARL", 'is_company': True})
        cls.dossier = cls.env['cabinet.dossier'].create({
            'name': "Atlas Sync", 'partner_id': cls.partner_client.id, 'mode': 'externe', 'company_id': cls.cabinet_company.id,
            'date_start': date(2026, 1, 1), 'regime': 'is', 'tva_periodicity': 'monthly',
        })
        cls.endpoint = cls.env['cabinet.sync.endpoint'].create({
            'name': "Atlas — Odoo client", 'dossier_id': cls.dossier.id, 'url': 'http://client.test:8069', 'db': 'client',
            'login': 'cab-sync', 'api_key': 'secret', 'remote_company_id': cls.remote_company.id,
        })
        cls.client = LocalClient(cls.env, cls.remote_company)
        cls._patch = patch.object(type(cls.endpoint), '_client', lambda self: cls.client)
        cls._patch.start()
        cls.addClassCleanup(cls._patch.stop)
        # données « chez le client »
        Remote = cls.env['res.partner'].sudo().with_company(cls.remote_company)
        cls.r_customer = Remote.create({'name': "Client Distant SA", 'is_company': True, 'vat': 'MA001234567',
                                        'email': 'compta@distant.example', 'company_id': cls.remote_company.id})
        cls.r_supplier = Remote.create({'name': "Fournisseur Distant", 'is_company': True, 'company_id': cls.remote_company.id})
        cls.r_product = cls.env['product.product'].sudo().with_company(cls.remote_company).create({
            'name': "Prestation conseil", 'default_code': 'CONS', 'type': 'service', 'list_price': 1000.0,
            'company_id': cls.remote_company.id})
        Tax = cls.env['account.tax'].with_company(cls.remote_company)
        rtax = Tax.search([('company_id', '=', cls.remote_company.id), ('type_tax_use', '=', 'sale'), ('amount', '=', 20)], limit=1)
        rtax_in = Tax.search([('company_id', '=', cls.remote_company.id), ('type_tax_use', '=', 'purchase'), ('amount', '=', 20)], limit=1)
        assert rtax and rtax_in, "taxes à 20 % attendues dans le plan de la société distante"
        Move = cls.env['account.move'].sudo().with_company(cls.remote_company)
        cls.r_invoices = Move
        for i in range(3):
            inv = Move.create({
                'move_type': 'out_invoice', 'partner_id': cls.r_customer.id, 'invoice_date': date(2026, 3, 10 + i),
                'company_id': cls.remote_company.id,
                'invoice_line_ids': [Command.create({'product_id': cls.r_product.id, 'quantity': 1 + i, 'price_unit': 1000.0,
                                                     'tax_ids': [Command.set(rtax.ids)]})],
            })
            inv.action_post()
            cls.r_invoices |= inv
        cls.r_bill = Move.create({
            'move_type': 'in_invoice', 'partner_id': cls.r_supplier.id, 'invoice_date': date(2026, 3, 20),
            'company_id': cls.remote_company.id,
            'invoice_line_ids': [Command.create({'name': "Loyer mars", 'quantity': 1, 'price_unit': 5000.0,
                                                 'tax_ids': [Command.set(rtax_in.ids)]})],
        })
        cls.r_bill.action_post()
        cls.env['ir.attachment'].sudo().create({'name': 'loyer_mars.pdf', 'raw': b'%PDF-1.4 test', 'mimetype': 'application/pdf',
                                                'res_model': 'account.move', 'res_id': cls.r_bill.id})
        bank = cls.company_data_2['default_journal_bank']
        cls.r_payment = cls.env['account.payment'].sudo().with_company(cls.remote_company).create({
            'payment_type': 'inbound', 'partner_type': 'customer', 'partner_id': cls.r_customer.id, 'amount': 1200.0,
            'date': date(2026, 3, 25), 'journal_id': bank.id, 'memo': "Virement client", 'company_id': cls.remote_company.id})
        cls.r_payment.action_post()
        cls.env['account.bank.statement.line'].sudo().with_company(cls.remote_company).create({
            'journal_id': bank.id, 'date': date(2026, 3, 26), 'payment_ref': "VIR CLIENT DISTANT", 'amount': 1200.0,
            'partner_id': cls.r_customer.id, 'company_id': cls.remote_company.id})

    def _run(self, direction):
        with trap_jobs() as trap:
            self.endpoint.action_sync_now()
            trap.assert_jobs_count(1)
            trap.assert_enqueued_job(self.endpoint.run_direction, args=(direction,),
                                     properties={'identity_key': "cabinet_sync_%s_%s" % (self.endpoint.id, direction)})
            trap.perform_enqueued_jobs()
        return self.env['cabinet.sync.job'].search([('endpoint_id', '=', self.endpoint.id), ('direction', '=', direction)])

    def _local_moves(self):
        return self.env['account.move'].search([('cabinet_sync_endpoint_id', '=', self.endpoint.id)])

    def test_01_connection_and_remote_company(self):
        self.endpoint.remote_company_id = 0
        self.endpoint.action_test_connection()
        self.assertEqual(self.endpoint.state, 'ok')
        self.assertEqual(self.endpoint.remote_version, '20.0')
        # plusieurs sociétés distantes : résolution par le nom de la société du dossier
        self.assertEqual(self.endpoint.remote_company_id, self.remote_company.id if
                         self.remote_company.name.lower() == self.cabinet_company.name.lower() else self.endpoint.remote_company_id)

    def test_02_up_flows(self):
        self.endpoint.direction = 'up'
        jobs = self._run('up')
        self.assertEqual(set(jobs.mapped('flow')), {'up_partners', 'up_products', 'up_moves', 'up_payments', 'up_statements',
                                                    'up_attachments'})
        bad = jobs.filtered(lambda j: j.state != 'done')
        self.assertFalse(bad, "\n".join("%s: %s %s" % (j.flow, j.error, j.log) for j in bad))
        # tiers : créés dans la société du dossier, mappés
        customer = self.endpoint._local('res.partner', self.r_customer.id)
        self.assertEqual((customer.name, customer.vat, customer.company_id), ("Client Distant SA", 'MA001234567', self.cabinet_company))
        # factures : 3 ventes + 1 achat, validées, montants identiques
        moves = self._local_moves().filtered(lambda m: m.move_type in ('out_invoice', 'in_invoice'))
        self.assertEqual(len(moves), 4)
        self.assertTrue(all(m.state == 'posted' for m in moves))
        for rinv in self.r_invoices | self.r_bill:
            local = self.endpoint._local('account.move', rinv.id)
            self.assertEqual(local.company_id, self.cabinet_company)
            self.assertAlmostEqual(local.amount_total, rinv.amount_total, places=2)
            self.assertAlmostEqual(local.amount_tax, rinv.amount_tax, places=2)
            self.assertEqual(local.cabinet_sync_remote_name, rinv.name)
            self.assertEqual(local.invoice_date, rinv.invoice_date)
        local_bill = self.endpoint._local('account.move', self.r_bill.id)
        self.assertEqual(local_bill.invoice_line_ids.account_id.code, self.r_bill.invoice_line_ids.account_id.code)
        # produit
        product = self.endpoint._local('product.product', self.r_product.id)
        self.assertEqual((product.default_code, product.type, product.company_id), ('CONS', 'service', self.cabinet_company))
        # paiement et relevé
        payment = self.endpoint._local('account.payment', self.r_payment.id)
        self.assertEqual((payment.amount, payment.state in ('in_process', 'paid', 'posted')), (1200.0, True))
        lines = self.env['account.bank.statement.line'].search([('company_id', '=', self.cabinet_company.id),
                                                                ('payment_ref', '=', "VIR CLIENT DISTANT")])
        self.assertEqual(len(lines), 1)
        # pièce jointe → pièce cabinet rattachée à la facture locale
        piece = self.env['cabinet.piece'].search([('dossier_id', '=', self.dossier.id), ('source', '=', 'connector')])
        self.assertEqual(len(piece), 1)
        self.assertEqual((piece.move_id, piece.state, piece.file_name), (local_bill, 'posted', 'loyer_mars.pdf'))
        self.assertEqual(base64.b64decode(piece.file), b'%PDF-1.4 test')
        # seconde passe : rien de nouveau (horodatage + empreintes)
        jobs2 = self._run('up') - jobs
        self.assertEqual(sum(jobs2.mapped('count_created')), 0)
        self.assertEqual(len(self._local_moves().filtered(lambda m: m.move_type != 'entry')), 4)
        self.assertEqual(self.endpoint.state, 'ok')
        self.assertEqual(self.dossier.sync_state, 'ok')

    def test_03_down_flows(self):
        self.endpoint.direction = 'down'
        # côté cabinet : un compte nouveau, un tiers validé, une date de verrouillage, une OD
        Account = self.env['account.account'].with_company(self.cabinet_company)
        new_account = Account.create({'code': '617600', 'name': "Honoraires cabinet", 'account_type': 'expense',
                                      'company_ids': [Command.set([self.cabinet_company.id])]})
        validated = self.env['res.partner'].create({'name': "Tiers Validé Cabinet", 'vat': 'MA009876543',
                                                    'company_id': self.cabinet_company.id})
        self.cabinet_company.sudo().write({'fiscalyear_lock_date': date(2025, 12, 31), 'tax_lock_date': date(2026, 2, 28)})
        od = self.env['account.move'].with_company(self.cabinet_company).create({
            'move_type': 'entry', 'journal_id': self.company_data['default_journal_misc'].id, 'date': date(2026, 3, 31),
            'line_ids': [Command.create({'account_id': new_account.id, 'name': "Honoraires mars", 'debit': 800.0, 'credit': 0.0}),
                         Command.create({'account_id': self.company_data['default_account_payable'].id, 'partner_id': validated.id,
                                         'name': "Honoraires mars", 'debit': 0.0, 'credit': 800.0})]})
        od.action_post()
        jobs = self._run('down')
        bad = jobs.filtered(lambda j: j.state != 'done')
        self.assertFalse(bad, "\n".join("%s: %s %s" % (j.flow, j.error, j.log) for j in bad))
        self.assertEqual(set(jobs.mapped('flow')), {'down_coa', 'down_taxes', 'down_journals', 'down_partners', 'down_lock_dates', 'down_od'})
        RAccount = self.env['account.account'].with_company(self.remote_company)
        self.assertTrue(RAccount.search([*RAccount._check_company_domain(self.remote_company), ('code', '=', '617600')]))
        rpartner = self.env['res.partner'].search([('vat', '=', 'MA009876543'), ('company_id', '=', self.remote_company.id)])
        self.assertEqual(len(rpartner), 1)
        self.assertEqual(self.endpoint._remote_id('res.partner', validated.id), rpartner.id)
        self.assertEqual((self.remote_company.fiscalyear_lock_date, self.remote_company.tax_lock_date),
                         (date(2025, 12, 31), date(2026, 2, 28)))
        rod = self.env['account.move'].search([('company_id', '=', self.remote_company.id), ('ref', '=', "%s (cabinet)" % od.name)])
        self.assertEqual((len(rod), rod.state, rod.amount_total), (1, 'posted', 800.0))
        self.assertEqual(rod.line_ids.filtered('credit').partner_id, rpartner)
        od_job = jobs.filtered(lambda j: j.flow == 'down_od')
        self.assertEqual((od_job.count_created, od_job.count_error), (1, 0))
        # seconde passe : OD non repoussée, dates inchangées
        jobs2 = self._run('down') - jobs
        self.assertEqual(sum(jobs2.mapped('count_created')), 0)
        self.assertEqual(jobs2.filtered(lambda j: j.flow == 'down_od').count_skipped, 1)

    def test_04_record_error_does_not_stop_batch(self):
        """Une facture distante dont le journal est introuvable et non créable n'empêche pas les autres."""
        self.endpoint.direction = 'up'
        self.endpoint.write({'sync_products': False, 'sync_payments': False, 'sync_statements': False, 'sync_attachments': False})
        original = type(self.endpoint)._import_move

        def failing(ep, client, rmove, rlines, job, caches):
            if rmove['id'] == self.r_bill.id:
                raise ValueError("boum")
            return original(ep, client, rmove, rlines, job, caches)

        with patch.object(type(self.endpoint), '_import_move', failing):
            jobs = self._run('up')
        move_job = jobs.filtered(lambda j: j.flow == 'up_moves')
        self.assertEqual((move_job.state, move_job.count_created, move_job.count_error), ('warning', 3, 1))
        self.assertIn("boum", move_job.log)
        self.assertEqual(self.endpoint.error_count, 1)
        self.assertTrue(self.env['cabinet.dossier'].get_dashboard_data()['sync']['endpoints'] >= 1)
