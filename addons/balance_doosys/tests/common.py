# -*- coding: utf-8 -*-
from datetime import date

from odoo.tests import TransactionCase

from .. import cgnc_demo

# Exercices isolés de toute autre écriture.
YEAR_N1 = 2090
YEAR_N = 2091


class CgncCase(TransactionCase):
    """Société marocaine (plan l10n_ma) avec les écritures de démonstration sur N-1 et N."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env["res.company"].create({
            "name": "Société Test CGNC",
            "country_id": cls.env.ref("base.ma").id,
        })
        cls.env.user.write({"company_ids": [(4, cls.company.id)]})
        cls.env["account.chart.template"].try_loading("ma", company=cls.company, install_demo=False)
        cls.env = cls.env(context=dict(cls.env.context, allowed_company_ids=[cls.company.id]))
        cls.company = cls.company.with_env(cls.env)
        cls.moves = cgnc_demo.create_demo_moves(cls.env, cls.company, (YEAR_N1, YEAR_N))
        cls.date_from = date(YEAR_N, 1, 1)
        cls.date_to = date(YEAR_N, 12, 31)
        cls.cgnc = cls.env["balance.doosys.cgnc"]

    @staticmethod
    def bal(prefix, year_index=1):
        """Solde attendu (débit − crédit) du préfixe : 1 = N, 0 = N-1."""
        return cgnc_demo.expected_balance(prefix, year_index)
