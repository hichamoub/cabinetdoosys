from datetime import date

from odoo.tests import TransactionCase


class PaieMaCommon(TransactionCase):
    """Salarié marié, 2 enfants, 10 000 MAD, embauché le 01/01/2020, structure PAIE_MA."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env.ref("base.main_company")
        cls.env.user.company_ids |= cls.company
        cls.structure = cls.env.ref("hr_parametrage.structure_paie_ma")
        cls.structure.company_id = cls.company
        cls.employee = cls.env["hr.employee"].create(
            {
                "name": "Karim Alaoui",
                "company_id": cls.company.id,
                "marital": "married",
                "children": 2,
                "private_street": "12 rue des Orangers",
                "private_city": "Casablanca",
            }
        )
        cls.contract = cls.employee.version_id
        cls.contract.write(
            {
                "name": "CDI Karim",
                "date_version": date(2020, 1, 1),
                "contract_date_start": date(2020, 1, 1),
                "wage": 10000.0,
                "struct_id": cls.structure.id,
            }
        )

    def _payslip(self, date_from=date(2026, 3, 1), date_to=date(2026, 3, 31), inputs=None):
        payslip = self.env["hr.payslip"].create(
            {
                "employee_id": self.employee.id,
                "contract_id": self.contract.id,
                "struct_id": self.structure.id,
                "date_from": date_from,
                "date_to": date_to,
                "company_id": self.company.id,
            }
        )
        payslip.onchange_employee()
        for code, amount in (inputs or {}).items():
            line = payslip.input_line_ids.filtered(lambda l: l.code == code)
            self.assertTrue(line, "entrée %s absente" % code)
            line.amount = amount
        payslip.compute_sheet()
        return payslip

    @staticmethod
    def lines(payslip):
        return {line.code: round(line.total, 2) for line in payslip.line_ids}
