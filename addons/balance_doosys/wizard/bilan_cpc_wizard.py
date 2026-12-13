# -*- coding: utf-8 -*-
from dateutil.relativedelta import relativedelta

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class BilanCPCWizard(models.TransientModel):
    _name = "bilan.cpc.wizard"
    _description = "États de synthèse CGNC (Bilan / CPC / ESG)"

    company_id = fields.Many2one(
        "res.company", string="Société", required=True, default=lambda self: self.env.company)
    date_from = fields.Date(string="Début de l'exercice", required=True)
    date_to = fields.Date(string="Fin de l'exercice", required=True)
    date_from_n1 = fields.Date(string="Début N-1", compute="_compute_n1")
    date_to_n1 = fields.Date(string="Fin N-1", compute="_compute_n1")
    include_ba = fields.Boolean(string="Bilan actif", default=True)
    include_bp = fields.Boolean(string="Bilan passif", default=True)
    include_cpc = fields.Boolean(string="CPC", default=True)
    include_esg = fields.Boolean(string="ESG (soldes intermédiaires de gestion)", default=True)
    include_t04 = fields.Boolean(string="Tableau des immobilisations", default=False)

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        company = self.env["res.company"].browse(res.get("company_id")) or self.env.company
        date_from, date_to = self.env["balance.doosys.cgnc"].last_closed_fiscal_year(company)
        res.setdefault("date_from", date_from)
        res.setdefault("date_to", date_to)
        return res

    @api.depends("date_from", "date_to")
    def _compute_n1(self):
        for wiz in self:
            wiz.date_from_n1 = wiz.date_from and wiz.date_from - relativedelta(years=1)
            wiz.date_to_n1 = wiz.date_to and wiz.date_to - relativedelta(years=1)

    @api.onchange("company_id")
    def _onchange_company_id(self):
        if self.company_id:
            self.date_from, self.date_to = self.env["balance.doosys.cgnc"].last_closed_fiscal_year(
                self.company_id)

    @api.constrains("date_from", "date_to")
    def _check_dates(self):
        for wiz in self:
            if wiz.date_to < wiz.date_from:
                raise ValidationError("La fin de l'exercice doit suivre son début.")

    def _statement_codes(self):
        self.ensure_one()
        codes = [code for code, flag in (
            ("ba", self.include_ba), ("bp", self.include_bp), ("cpc", self.include_cpc),
            ("esg", self.include_esg), ("t04", self.include_t04)) if flag]
        if not codes:
            raise ValidationError("Choisir au moins un état.")
        return codes

    def _instances(self):
        self.ensure_one()
        return self.env["balance.doosys.cgnc"].get_or_create_instances(
            self.company_id, self.date_from, self.date_to, self._statement_codes())

    def action_generate_report(self):
        """Crée (ou réutilise) les rapports mis_builder et les ouvre."""
        instances = self._instances()
        if len(instances) == 1:
            return instances.preview()
        action = self.env["ir.actions.act_window"]._for_xml_id("mis_builder.mis_report_instance_view_action")
        action.update({
            "domain": [("id", "in", instances.ids)],
            "name": "États CGNC — %s — exercice %s" % (
                self.company_id.name,
                self.env["balance.doosys.cgnc"]._fiscal_year_label(self.date_from, self.date_to)),
            "context": {},
        })
        return action

    def action_print_pdf(self):
        instances = self._instances()
        return self.env.ref("mis_builder.qweb_pdf_export").with_context(landscape=True).report_action(
            instances, data=dict(dummy=True))

    def action_export_xlsx(self):
        instances = self._instances()
        return self.env.ref("mis_builder.xls_export").report_action(instances, data=dict(dummy=True))
