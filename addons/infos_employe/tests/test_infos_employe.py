from odoo.tests import TransactionCase, tagged


@tagged("post_install", "-at_install")
class TestInfosEmploye(TransactionCase):
    def test_champs(self):
        emp = self.env["hr.employee"].create(
            {"name": "Test", "x_num_cin": "AB123456", "x_num_fiscal": "1234567", "x_num_cnss": "987654321"}
        )
        self.assertEqual(emp.x_num_cin, "AB123456")
        self.assertEqual(emp.x_num_cnss, "987654321")
        view = self.env["hr.employee"].get_view(self.env.ref("hr.view_employee_form").id, "form")
        self.assertIn("x_num_cin", view["arch"])
