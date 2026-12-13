from odoo.tests import tagged

from .common import PaieMaCommon


@tagged("post_install", "-at_install")
class TestPaieMa(PaieMaCommon):
    def test_01_baremes(self):
        Ir = self.env["hr.ir"]
        self.assertEqual(Ir.get_ir(3000), 0.0)
        self.assertAlmostEqual(Ir.get_ir(5000), 166.67, 2)  # 10 % - 333,33
        self.assertAlmostEqual(Ir.get_ir(7732.60), 819.78, 2)  # 30 % - 1 500
        self.assertAlmostEqual(Ir.get_ir(20000), 5116.67, 2)  # 37 % - 2 283,33
        Cot = self.env["hr.cotisation"]
        self.assertAlmostEqual(Cot.get_cotisation("CNSS", 4000), 179.20, 2)
        self.assertAlmostEqual(Cot.get_cotisation("CNSS", 11000), 268.80, 2)  # base plafonnée 6 000
        self.assertAlmostEqual(Cot.get_cotisation("AMO", 11000), 248.60, 2)
        self.assertEqual(Cot.get_cotisation("CIMR", 11000), 0.0)
        self.assertFalse(Cot.has_cotisation("CIMR", self.company))
        Anc = self.env["hr.anciennete"]
        self.assertEqual(Anc.get_taux_for_anciennete(1), 0.0)
        self.assertEqual(Anc.get_taux_for_anciennete(3), 0.05)
        self.assertEqual(Anc.get_taux_for_anciennete(6.2), 0.10)
        self.assertEqual(Anc.get_taux_for_anciennete(40), 0.25)
        Ded = self.env["hr.ir.deduction"]
        self.assertAlmostEqual(Ded.get_frais_pro(6000), 2100.0, 2)  # 35 %
        self.assertAlmostEqual(Ded.get_frais_pro(11000), 2750.0, 2)  # 25 %
        self.assertAlmostEqual(Ded.get_frais_pro(30000), 2916.67, 2)  # plafond
        self.assertAlmostEqual(Ded.get_deduction_charges(self.employee), 125.01, 2)

    def test_02_bulletin_standard(self):
        payslip = self._payslip()
        self.assertEqual(payslip.state, "verify")
        lines = self.lines(payslip)
        self.assertAlmostEqual(lines["SBASE"], 10000.0, 2)
        self.assertAlmostEqual(lines["ANCIEN"], 1000.0, 2)  # 6 ans → 10 %
        self.assertAlmostEqual(lines["SBrut"], 11000.0, 2)
        self.assertAlmostEqual(lines["SBI"], 11000.0, 2)
        self.assertAlmostEqual(lines["CNSS"], -268.80, 2)
        self.assertAlmostEqual(lines["AMO"], -248.60, 2)
        self.assertNotIn("CIMR", lines)
        self.assertAlmostEqual(lines["FRAIS_PROF"], -2750.0, 2)
        self.assertAlmostEqual(lines["SNI"], 7732.60, 2)
        self.assertAlmostEqual(lines["IRS_NET"], -694.77, 2)  # 819,78 - 125,01
        self.assertAlmostEqual(lines["SN"], 9787.83, 2)
        payslip.action_payslip_done()
        self.assertEqual(payslip.state, "done")

    def test_03_bulletin_transport_et_cimr(self):
        self.env["hr.cotisation"].create(
            {"code": "CIMR", "designation": "CIMR 3 %", "taux_salarial": 3.0, "company_id": self.company.id}
        )
        payslip = self._payslip(inputs={"TRANSPORT": 500.0, "PRIME": 1000.0})
        lines = self.lines(payslip)
        self.assertAlmostEqual(lines["TRANSPORT"], 500.0, 2)
        self.assertAlmostEqual(lines["PRIME"], 1000.0, 2)
        self.assertAlmostEqual(lines["SBrut"], 12500.0, 2)
        self.assertAlmostEqual(lines["SBI"], 12000.0, 2)  # transport exonéré
        self.assertAlmostEqual(lines["CIMR"], -360.0, 2)
        self.assertAlmostEqual(lines["FRAIS_PROF"], -2916.67, 2)  # plafond
        sni = 12000 - 268.80 - 271.20 - 360.0 - 2916.67
        self.assertAlmostEqual(lines["SNI"], round(sni, 2), 2)
        self.assertAlmostEqual(lines["SN"], round(12500 - 268.80 - 271.20 - 360.0 + lines["IRS_NET"], 2), 2)

    def test_04_bas_salaire_sans_ir(self):
        self.contract.wage = 3500.0
        payslip = self._payslip()
        lines = self.lines(payslip)
        self.assertAlmostEqual(lines["IRS_NET"], 0.0, 2)
        self.assertAlmostEqual(lines["SN"], round(3850 - 3850 * 0.0448 - 3850 * 0.0226, 2), 2)
