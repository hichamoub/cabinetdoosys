from datetime import date

from odoo.exceptions import AccessError
from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestCabinetPortal(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.env['ir.config_parameter'].sudo().set_str('doo6.pieces.extract_on_receive', 'False')
        cls.client_a = cls.env['res.partner'].create({'name': "Client A SARL", 'is_company': True})
        cls.client_b = cls.env['res.partner'].create({'name': "Client B SARL", 'is_company': True})
        cls.dossier_a = cls.env['cabinet.dossier'].create({'name': "A", 'partner_id': cls.client_a.id, 'date_start': date(2026, 1, 1)})
        cls.dossier_b = cls.env['cabinet.dossier'].create({'name': "B", 'partner_id': cls.client_b.id, 'date_start': date(2026, 1, 1)})
        (cls.dossier_a | cls.dossier_b).action_generate_obligations(horizon_months=2)
        contact = cls.env['res.partner'].create({'name': "Contact A", 'parent_id': cls.client_a.id, 'email': 'a@example.com'})
        cls.portal_user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': "Portail A", 'login': 'portal_a@example.com', 'partner_id': contact.id,
            'group_ids': [(6, 0, [cls.env.ref('base.group_portal').id])]})

    def test_portal_sees_only_own_dossier(self):
        Dossier = self.env['cabinet.dossier'].with_user(self.portal_user)
        self.assertEqual(Dossier.search([]), self.dossier_a)
        Obl = self.env['cabinet.obligation'].with_user(self.portal_user)
        self.assertTrue(Obl.search([]))
        self.assertFalse(Obl.search([('dossier_id', '=', self.dossier_b.id)]))
        with self.assertRaises(AccessError):
            Dossier.browse(self.dossier_b.id).check_access('read')
        with self.assertRaises(AccessError):
            Dossier.browse(self.dossier_a.id).write({'name': "X"})

    def test_situation_without_company(self):
        sit = self.dossier_a._portal_situation()
        self.assertFalse(sit['has_company'])
        self.assertEqual(sit['fy_end'].month, 12)

    def test_situation_with_company(self):
        self.dossier_a.with_context(cabinet_skip_chart=True).action_create_company()
        self.env['account.chart.template'].try_loading('ma', self.dossier_a.company_id, install_demo=False)
        company = self.dossier_a.company_id
        tax = self.env['account.tax'].with_company(company).search([('company_id', '=', company.id), ('type_tax_use', '=', 'sale'), ('amount', '=', 20)], limit=1)
        move = self.env['account.move'].with_company(company).create({
            'move_type': 'out_invoice', 'partner_id': self.client_b.id, 'invoice_date': date.today(),
            'invoice_line_ids': [(0, 0, {'name': "Prestation", 'quantity': 1, 'price_unit': 1000.0, 'tax_ids': [(6, 0, tax.ids)]})]})
        move.action_post()
        sit = self.dossier_a._portal_situation()
        self.assertTrue(sit['has_company'])
        self.assertEqual(sit['sales'], 1000.0)
        self.assertGreaterEqual(sit['result'], 1000.0 - 1)
        self.assertAlmostEqual(sit['vat_collected'], 200.0, places=2)
        self.assertEqual(sit['overdue_customer'], 0)
