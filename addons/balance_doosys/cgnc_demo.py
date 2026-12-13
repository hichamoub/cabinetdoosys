# -*- coding: utf-8 -*-
"""Jeu d'écritures d'une PME marocaine sur deux exercices, partagé par le module
``balance_doosys_demo`` (données de démonstration) et les tests.

Les comptes du plan marocain (l10n_ma) sont propres à chaque société : ils sont
retrouvés par préfixe PCM, ceux-là mêmes que lisent les gabarits CGNC.
"""
import logging
from datetime import date

_logger = logging.getLogger(__name__)

DEMO_REF = "DEMO BALANCE DOOSYS"

# (libellé, mois-jour, compte débité, compte crédité, montant N-1, montant N)
# Montant 0 : l'écriture n'est pas passée sur l'exercice.
ENTRIES = [
    ("Apport en capital", "01-02", "5141", "1111", 500000, 0),
    ("Emprunt bancaire", "01-15", "5141", "1481", 200000, 0),
    ("Acquisition de matériel", "02-10", "2332", "5141", 150000, 40000),
    ("Achats de marchandises", "03-31", "6111", "4411", 300000, 345000),
    ("Ventes de marchandises", "06-30", "3421", "7111", 520000, 610000),
    ("Encaissements clients", "09-30", "5141", "3421", 450000, 560000),
    ("Règlements fournisseurs", "10-31", "4411", "5141", 260000, 330000),
    ("Salaires du personnel", "11-30", "6171", "5141", 90000, 98000),
    ("Charges sociales", "11-30", "6174", "4441", 18000, 19600),
    ("Loyers des locaux", "12-15", "6131", "5141", 36000, 36000),
    ("Intérêts de l'emprunt", "12-31", "6311", "5141", 12000, 10000),
    ("Dotations aux amortissements", "12-31", "6193", "2833", 15000, 19000),
]


def find_account(env, company, prefix):
    return env["account.account"].with_company(company).search([
        ("company_ids", "in", company.id),
        ("code", "=like", prefix + "%"),
    ], order="code", limit=1)


def demo_moves(env, company=None):
    domain = [("ref", "=like", DEMO_REF + "%")]
    if company:
        domain.append(("company_id", "=", company.id))
    return env["account.move"].search(domain)


def create_demo_moves(env, company, years, journal=None):
    """Passe et comptabilise les écritures de ``ENTRIES`` sur ``years`` = (N-1, N)."""
    journal = journal or env["account.journal"].search([
        ("company_id", "=", company.id), ("type", "=", "general"),
    ], limit=1)
    if not journal or not find_account(env, company, "5141"):
        _logger.warning(
            "Balance Doosys démo : plan comptable marocain ou journal des opérations diverses "
            "absent pour %s, aucune écriture créée", company.name)
        return env["account.move"]
    vals_list = []
    for label, month_day, debit_prefix, credit_prefix, *amounts in ENTRIES:
        debit = find_account(env, company, debit_prefix)
        credit = find_account(env, company, credit_prefix)
        if not debit or not credit:
            _logger.warning("Balance Doosys démo : compte %s ou %s introuvable, écriture « %s » ignorée",
                            debit_prefix, credit_prefix, label)
            continue
        for year, amount in zip(years, amounts):
            if not amount:
                continue
            vals_list.append({
                "move_type": "entry",
                "journal_id": journal.id,
                "company_id": company.id,
                "date": date.fromisoformat("%d-%s" % (year, month_day)),
                "ref": "%s %d - %s" % (DEMO_REF, year, label),
                "line_ids": [
                    (0, 0, {"account_id": debit.id, "name": label, "debit": amount, "credit": 0.0}),
                    (0, 0, {"account_id": credit.id, "name": label, "debit": 0.0, "credit": amount}),
                ],
            })
    moves = env["account.move"].with_company(company).create(vals_list)
    moves.action_post()
    _logger.info("Balance Doosys démo : %d écritures passées pour %s", len(moves), company.name)
    return moves


def expected_balance(prefix, year_index):
    """Solde (débit − crédit) attendu du préfixe sur l'exercice ``year_index``
    (0 = N-1, 1 = N) d'après ``ENTRIES`` — pour les tests."""
    total = 0.0
    for _label, _md, debit_prefix, credit_prefix, *amounts in ENTRIES:
        amount = amounts[year_index]
        if debit_prefix.startswith(prefix):
            total += amount
        if credit_prefix.startswith(prefix):
            total -= amount
    return total
