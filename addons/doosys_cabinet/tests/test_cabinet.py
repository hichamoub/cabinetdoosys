from datetime import date

from odoo.tests import tagged
from odoo.tests.common import TransactionCase


@tagged('post_install', '-at_install')
class TestCabinet(TransactionCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.partner = cls.env['res.partner'].create({'name': "Client Test SARL", 'is_company': True})
        cls.dossier = cls.env['cabinet.dossier'].create({
            'name': "Client Test", 'partner_id': cls.partner.id, 'regime': 'is', 'tva_periodicity': 'monthly',
            'has_employees': True, 'date_start': date(2026, 1, 1), 'fy_last_month': '12', 'fy_last_day': 31,
        })

    def test_sequence_and_company_link(self):
        self.assertTrue(self.dossier.code.startswith('D'))
        self.assertNotEqual(self.dossier.code, "Nouveau")

    def test_ice_identifier(self):
        self.partner.ma_ice = '001561191000066'
        self.assertEqual(self.partner._get_additional_identifier('MA_ICE'), '001561191000066')
        found = self.env['res.partner'].search([('ma_ice', 'ilike', '001561191000066')])
        self.assertIn(self.partner, found)

    def test_generate_obligations(self):
        today = date.today()
        created = self.dossier.action_generate_obligations(horizon_months=3)
        self.assertTrue(created)
        codes = set(created.mapped('type_id.code'))
        # mensuelles IS + salariés : TVA mensuelle, IR salaires, CNSS, tenue
        self.assertTrue({'TVA_M', 'IR_SAL', 'CNSS', 'TENUE_M'} <= codes, codes)
        self.assertNotIn('TVA_T', codes)
        self.assertNotIn('IR_PRO', codes)
        # échéance TVA de janvier 2026 = 28/02/2026
        tva_jan = created.filtered(lambda o: o.type_id.code == 'TVA_M' and o.period_start == date(2026, 1, 1))
        self.assertEqual(tva_jan.date_deadline, date(2026, 2, 28))
        # CNSS janvier = 10/02/2026
        cnss_jan = created.filtered(lambda o: o.type_id.code == 'CNSS' and o.period_start == date(2026, 1, 1))
        self.assertEqual(cnss_jan.date_deadline, date(2026, 2, 10))
        # idempotent
        again = self.dossier.action_generate_obligations(horizon_months=3)
        self.assertFalse(again)
        # tâches créées dans le projet du dossier
        self.assertTrue(self.dossier.project_id)
        tasks = created.filtered(lambda o: o.type_id.create_task).mapped('task_id')
        self.assertTrue(tasks)
        self.assertEqual(set(tasks.mapped('project_id').ids), {self.dossier.project_id.id})
        # retard et santé
        self.assertTrue(self.dossier.obligation_overdue_count > 0 if today > date(2026, 3, 1) else True)

    def test_quarterly_and_annual(self):
        dossier = self.env['cabinet.dossier'].create({
            'name': "Trimestriel", 'partner_id': self.partner.id, 'regime': 'is', 'tva_periodicity': 'quarterly',
            'date_start': date(2026, 1, 1), 'fy_last_month': '12', 'fy_last_day': 31,
        })
        created = dossier.action_generate_obligations(horizon_months=18)
        codes = set(created.mapped('type_id.code'))
        self.assertIn('TVA_T', codes)
        self.assertNotIn('TVA_M', codes)
        self.assertNotIn('CNSS', codes)
        t1 = created.filtered(lambda o: o.type_id.code == 'TVA_T' and o.period_start == date(2026, 1, 1))
        self.assertEqual((t1.period_end, t1.date_deadline), (date(2026, 3, 31), date(2026, 4, 30)))
        liasse = created.filtered(lambda o: o.type_id.code == 'IS_LIASSE')
        self.assertTrue(liasse)
        l2026 = liasse.filtered(lambda o: o.period_end == date(2026, 12, 31))
        self.assertEqual(l2026.date_deadline, date(2027, 3, 31))
        acomptes = created.filtered(lambda o: o.type_id.code == 'IS_ACOMPTE' and o.period_end.year == 2026)
        self.assertEqual(sorted(acomptes.mapped('date_deadline')),
                         [date(2026, 3, 31), date(2026, 6, 30), date(2026, 9, 30), date(2026, 12, 31)])

    def test_mark_done_closes_task(self):
        created = self.dossier.action_generate_obligations(horizon_months=1)
        obl = created.filtered('task_id')[:1]
        obl.action_mark_done()
        self.assertEqual(obl.state, 'done')
        self.assertEqual(obl.done_by_id, self.env.user)
        self.assertEqual(obl.task_id.state, '1_done')

    def test_create_company(self):
        self.dossier.with_context(cabinet_skip_chart=True).action_create_company()
        self.assertTrue(self.dossier.company_id)
        self.assertEqual(self.dossier.company_id.cabinet_dossier_id, self.dossier)
        self.assertEqual(self.dossier.company_id.country_id.code, 'MA')
        self.assertIn(self.dossier.company_id, self.env.user.company_ids)
