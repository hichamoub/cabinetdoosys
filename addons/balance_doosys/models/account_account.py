# -*- coding: utf-8 -*-
from odoo import api, models


class AccountAccount(models.Model):
    _inherit = "account.account"

    @api.model
    def doosys_fetch_debit_credit(self, params):
        """Somme débit / crédit des écritures comptabilisées par préfixe de compte.

        ``params`` : liste de dict ``{"account_prefix": "514", "year": 2025}`` ;
        ``date_from`` / ``date_to`` remplacent ``year`` pour un exercice décalé,
        ``company_id`` restreint à une société (défaut : société courante).

        Conservée pour les contrôles croisés (tests) et les intégrations qui
        l'appelaient en 18.0 ; les états CGNC eux-mêmes sont calculés par
        mis_builder (``balp[préfixe%]``), voir ``balance.doosys.cgnc``.

        Changements 20.0 : filtre par société (le code du compte est propre à
        chaque société depuis Odoo 18, ``code_store``) et recherche par l'ORM
        au lieu d'un SQL sur ``code_store->>'1'``.
        """
        results = []
        Line = self.env["account.move.line"]
        for param in params:
            prefix = str(param["account_prefix"])
            company = self.env["res.company"].browse(param.get("company_id")) if param.get("company_id") \
                else self.env.company
            if param.get("date_from") and param.get("date_to"):
                date_from, date_to = param["date_from"], param["date_to"]
            else:
                year = int(param["year"])
                date_from, date_to = "%d-01-01" % year, "%d-12-31" % year
            accounts = self.with_company(company).search([
                ("code", "=like", prefix + "%"),
                ("company_ids", "in", company.id),
            ])
            debit = credit = 0.0
            if accounts:
                data = Line._read_group([
                    ("account_id", "in", accounts.ids),
                    ("company_id", "=", company.id),
                    ("date", ">=", date_from),
                    ("date", "<=", date_to),
                    ("parent_state", "=", "posted"),
                ], [], ["debit:sum", "credit:sum"])
                debit, credit = (data[0][0] or 0.0), (data[0][1] or 0.0)
            results.append({"debit": float(debit), "credit": float(credit)})
        return results
