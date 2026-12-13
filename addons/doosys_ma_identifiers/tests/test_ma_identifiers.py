from odoo.tests import tagged
from odoo.tests.common import TransactionCase

ICE_VALIDE = '001561191000066'  # clé mod 97 valide (stdnum.ma.ice)


@tagged('post_install', '-at_install')
class TestMaIdentifiers(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({
            'name': "Client Test SARL", 'is_company': True,
            'ma_if': '12345678', 'ma_rc': '456789', 'ma_rc_city': 'Casablanca', 'ma_cnss': '1234567', 'ma_tp': '33445566',
        })

    def test_ice_identifier_roundtrip(self):
        self.partner.ma_ice = ICE_VALIDE
        self.assertEqual(self.partner._get_additional_identifier('MA_ICE'), ICE_VALIDE)
        self.partner.invalidate_recordset(['ma_ice'])
        self.assertEqual(self.partner.ma_ice, ICE_VALIDE)
        found = self.env['res.partner'].search([('ma_ice', 'ilike', ICE_VALIDE)])
        self.assertIn(self.partner, found)
        self.assertIn(self.partner, self.env['res.partner'].search([('ma_ice', '=', ICE_VALIDE)]))
        self.assertNotIn(self.partner, self.env['res.partner'].search([('ma_ice', '!=', ICE_VALIDE)]))
        self.assertIn(self.partner, self.env['res.partner'].search([('ma_ice', '!=', False)]))
        self.assertNotIn(self.partner, self.env['res.partner'].search([('ma_ice', '=', False)]))
        self.partner.ma_ice = False
        self.assertFalse(self.partner._get_additional_identifier('MA_ICE'))
        self.assertIn(self.partner, self.env['res.partner'].search([('ma_ice', '=', False)]))

    def test_ice_on_create(self):
        partner = self.env['res.partner'].create({'name': "Nouveau", 'is_company': True, 'ma_ice': ICE_VALIDE})
        self.assertEqual(partner._get_additional_identifier('MA_ICE'), ICE_VALIDE)

    def test_plain_fields(self):
        self.assertEqual((self.partner.ma_if, self.partner.ma_rc, self.partner.ma_rc_city, self.partner.ma_cnss, self.partner.ma_tp),
                         ('12345678', '456789', 'Casablanca', '1234567', '33445566'))
