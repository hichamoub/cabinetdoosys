from datetime import date

from odoo.exceptions import AccessError, UserError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestGestion(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({'name': "Client Gestion SARL", 'is_company': True, 'email': 'gestion@example.com'})
        cls.dossier = cls.env['cabinet.dossier'].create({'name': "Gestion", 'partner_id': cls.partner.id, 'mode': 'gestion', 'date_start': date(2026, 1, 1)})
        cls.dossier.with_context(cabinet_skip_chart=True).action_enable_gestion()
        cls.company = cls.dossier.company_id
        cls.env['account.chart.template'].try_loading('ma', cls.company, install_demo=False)
        cls.user = cls.dossier.action_create_gestion_user()

    def _invoice(self, day, post=True):
        move = self.env['account.move'].with_company(self.company).create({
            'move_type': 'out_invoice', 'partner_id': self.partner.id, 'invoice_date': day, 'date': day,
            'invoice_line_ids': [(0, 0, {'name': "Vente", 'quantity': 1, 'price_unit': 500.0})]})
        if post:
            move.action_post()
        return move

    def test_enable_and_user(self):
        self.assertTrue(self.dossier.gestion_enabled)
        self.assertEqual(self.dossier.mode, 'gestion')
        self.assertEqual(self.user.company_ids, self.company)
        self.assertIn(self.env.ref('doosys_cabinet_gestion.group_cabinet_client_gestion'), self.user.group_ids)
        self.assertTrue(self.user.has_group('sales_team.group_sale_salesman'))
        self.assertFalse(self.user.has_group('doosys_cabinet.group_cabinet_collaborateur'))
        # le client ne voit pas les dossiers du cabinet
        with self.assertRaises(AccessError):
            self.env['cabinet.dossier'].with_user(self.user).search([])
        self.assertTrue(self.dossier.review_ids)

    def test_review_and_lock(self):
        inv = self._invoice(date(2026, 3, 10))
        draft = self._invoice(date(2026, 3, 12), post=False)
        review = self.env['cabinet.period.review'].create({'dossier_id': self.dossier.id, 'period_start': date(2026, 3, 1)})
        self.assertEqual((review.period_end, review.move_count, review.draft_move_count), (date(2026, 3, 31), 2, 1))
        review.action_mark_reviewed()
        self.assertTrue(inv.cabinet_reviewed)
        self.assertEqual(review.state, 'reviewed')
        with self.assertRaises(UserError):
            review.action_lock()
        draft.unlink()
        review.action_lock()
        self.assertEqual(review.state, 'locked')
        self.assertEqual(self.company.sale_lock_date, date(2026, 3, 31))
        self.assertEqual(self.company.tax_lock_date, date(2026, 3, 31))
        # Odoo 20 : une facture datée dans la période verrouillée n'est pas refusée, sa date comptable est décalée
        # après la date de blocage (la période reste intacte).
        late = self.env['account.move'].with_user(self.user).with_company(self.company).create({
            'move_type': 'out_invoice', 'partner_id': self.partner.id, 'invoice_date': date(2026, 3, 20),
            'invoice_line_ids': [(0, 0, {'name': "Tard", 'quantity': 1, 'price_unit': 10.0})]})
        late.action_post()
        self.assertEqual(late.invoice_date, date(2026, 3, 20))
        self.assertGreater(late.date, date(2026, 3, 31))
        self.assertNotIn(late, review._moves())
        review.action_reopen()
        self.assertEqual(review.state, 'open')
        self.assertEqual(self.company.sale_lock_date, date(2026, 2, 28))

    def test_reset_to_draft_clears_review(self):
        inv = self._invoice(date(2026, 4, 2))
        inv.action_cabinet_mark_reviewed()
        self.assertTrue(inv.cabinet_reviewed)
        inv.button_draft()
        self.assertFalse(inv.cabinet_reviewed)
