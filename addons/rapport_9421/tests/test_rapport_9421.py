from datetime import date

from odoo.exceptions import UserError
from odoo.tests import tagged

from odoo.addons.hr_parametrage.tests.common import PaieMaCommon


@tagged("post_install", "-at_install")
class TestRapport9421(PaieMaCommon):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.employee.write({"x_num_cin": "BE123456", "x_num_fiscal": "12345678", "x_num_cnss": "123456789", "barcode": "001"})

    def _bulletins_2025(self):
        slips = self.env["hr.payslip"]
        for mois in (1, 2):
            fin = date(2025, mois, 28)
            slips |= self._payslip(date(2025, mois, 1), fin, inputs={"TRANSPORT": 400.0})
        for slip in slips:  # action_payslip_done est mono-enregistrement dans OCA payroll
            slip.action_payslip_done()
        return slips

    def test_01_sans_bulletin(self):
        with self.assertRaises(UserError):
            self.env["rapport.9421.service"].calculer_donnees_rapport(2019, self.company.id)

    def test_02_donnees(self):
        self._bulletins_2025()
        # un bulletin brouillon de la même année ne compte pas
        self._payslip(date(2025, 3, 1), date(2025, 3, 31))
        data = self.env["rapport.9421.service"].calculer_donnees_rapport(2025, self.company.id)
        self.assertEqual(len(data["employees"]), 1)
        emp = data["employees"][0]
        self.assertEqual(emp["emp_cin"], "BE123456")
        self.assertEqual(emp["emp_cnss"], "123456789")
        self.assertEqual(emp["emp_marital"], "married")
        self.assertEqual(emp["emp_children"], 2)
        self.assertAlmostEqual(emp["sbrut"], 2 * 11400.0, 2)  # 10 000 + 1 000 ancienneté + 400 transport
        self.assertAlmostEqual(emp["transport"], 800.0, 2)
        self.assertAlmostEqual(emp["sbi"], 22000.0, 2)
        self.assertAlmostEqual(emp["cnss"], 2 * 268.80, 2)
        self.assertAlmostEqual(emp["amo"], 2 * 248.60, 2)
        self.assertAlmostEqual(emp["frais_pro"], 2 * 2750.0, 2)
        self.assertAlmostEqual(emp["irs_net"], 2 * 694.77, 2)
        self.assertEqual(emp["taux_fp"], 25)
        self.assertTrue(emp["jours"] > 0)

    def test_03_generation(self):
        self._bulletins_2025()
        wizard = self.env["wizard.rapport.9421"].create({"annee": 2025, "company_id": self.company.id})
        action = wizard.action_generer_rapport()
        self.assertEqual(action["type"], "ir.actions.act_url")
        hist = self.env["rapport.9421.historique"].search([("annee", "=", 2025), ("company_id", "=", self.company.id)])
        self.assertEqual(len(hist), 1)
        self.assertEqual(hist.nb_employes, 1)
        self.assertEqual(hist.state, "ok")
        self.assertTrue(hist.attachment_id)
        self.assertIn("etat_9421_2025", hist.attachment_id.name)
        contenu = bytes(hist.attachment_id.raw)
        self.assertTrue(contenu.startswith(b"%PDF") or b"Karim Alaoui" in contenu)
        # Rendu HTML : employé et totaux présents
        html = self.env["ir.actions.report"]._render_qweb_html("rapport_9421.action_report_9421", hist.ids)[0]
        html = html.decode() if isinstance(html, bytes) else html
        self.assertIn("Karim Alaoui", html)
        self.assertIn("BE123456", html)
        self.assertIn("22000.00", html)
        self.assertIn("TOTAL G", html)
        # PDF réel via wkhtmltopdf
        pdf, fmt = self.env["ir.actions.report"].with_context(force_report_rendering=True)._render_qweb_pdf(
            "rapport_9421.action_report_9421", hist.ids
        )
        self.assertEqual(fmt, "pdf")
        self.assertTrue(pdf.startswith(b"%PDF"))
        self.assertTrue(hist.action_telecharger()["url"].startswith("/web/content/"))
