# -*- coding: utf-8 -*-
"""Jeu de démonstration Balance Doosys (écritures dans cgnc_demo du module cœur)."""
import logging
from datetime import date

from odoo import fields

from odoo.addons.balance_doosys import cgnc_demo

_logger = logging.getLogger(__name__)

DEMO_COMPANY_NAME = "Démo CGNC (Maroc)"


def _demo_company(env):
    company = env.company
    if company.chart_template == "ma":
        return company
    company = env["res.company"].search([("chart_template", "=", "ma")], limit=1)
    if company:
        return company
    company = env["res.company"].create({
        "name": DEMO_COMPANY_NAME,
        "country_id": env.ref("base.ma").id,
    })
    env["account.chart.template"].try_loading("ma", company=company, install_demo=False)
    _logger.info("Balance Doosys démo : société « %s » créée avec le plan comptable marocain", company.name)
    return company


def post_init_hook(env):
    company = _demo_company(env)
    env = env(context=dict(env.context, allowed_company_ids=[company.id]))
    if cgnc_demo.demo_moves(env, company):
        _logger.info("Balance Doosys démo : écritures déjà présentes, rien à faire")
        return
    current = fields.Date.context_today(env["res.users"]).year
    years = (current - 1, current)
    moves = cgnc_demo.create_demo_moves(env, company, years)
    if not moves:
        return
    cgnc = env["balance.doosys.cgnc"]
    for year in years:
        instances = cgnc.get_or_create_instances(company, date(year, 1, 1), date(year, 12, 31))
        _logger.info("Balance Doosys démo : %d états CGNC %d créés pour %s", len(instances), year, company.name)


def uninstall_hook(env):
    moves = cgnc_demo.demo_moves(env)
    if moves:
        moves.filtered(lambda m: m.state == "posted").button_draft()
        moves.unlink()
        _logger.info("Balance Doosys démo : écritures de démonstration supprimées")
