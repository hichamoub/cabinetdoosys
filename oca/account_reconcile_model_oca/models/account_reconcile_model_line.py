# Copyright 2025 Victor M.M. Torres, Tecnativa SL
# Licence LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
from odoo import api, fields, models


class AccountReconcileModelLine(models.Model):
    _inherit = "account.reconcile.model.line"

    # Odoo 20 removed these fields from the core model: they are restored
    # here because the write-off / tax logic of this module relies on them.
    journal_id = fields.Many2one(
        comodel_name="account.journal",
        string="Journal",
        ondelete="cascade",
        check_company=True,
        help="This field is ignored in a bank statement reconciliation.",
    )
    show_force_tax_included = fields.Boolean(
        compute="_compute_show_force_tax_included"
    )
    force_tax_included = fields.Boolean(
        string="Tax Included in Price",
        help="Force the tax to be managed as a price included tax.",
    )

    @api.onchange("tax_ids")
    def _onchange_tax_ids(self):
        # Multiple taxes with force_tax_included results in wrong computation, so we
        # only allow to set the force_tax_included field if we have one tax selected
        if len(self.tax_ids) != 1:
            self.force_tax_included = False

    @api.depends("tax_ids")
    def _compute_show_force_tax_included(self):
        for record in self:
            record.show_force_tax_included = len(record.tax_ids) == 1

    def _get_write_off_move_line_dict(self, balance, currency):
        self.ensure_one()
        return {
            "name": self.label,
            "balance": balance,
            "debit": balance > 0 and balance or 0,
            "credit": balance < 0 and -balance or 0,
            "account_id": self.account_id.id,
            "currency_id": currency.id,
            "analytic_distribution": self.analytic_distribution,
            "reconcile_model_id": self.model_id.id,
            "journal_id": self.journal_id.id,
            "tax_ids": [],
        }
