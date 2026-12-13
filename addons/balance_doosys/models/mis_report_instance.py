# -*- coding: utf-8 -*-
from odoo import fields, models


class MisReportInstance(models.Model):
    _inherit = "mis.report.instance"

    cgnc_key = fields.Char(
        string="Clé CGNC",
        index=True,
        copy=False,
        readonly=True,
        help="état:société:début:fin — identifie l'état CGNC d'un exercice créé par Balance Doosys, "
             "pour le réutiliser plutôt que d'en créer un nouveau.",
    )
    cgnc_statement_code = fields.Char(string="État CGNC", readonly=True, copy=False)
