# © 2011 Guewen Baconnier (Camptocamp)
# License AGPL-3.0 or later (http://www.gnu.org/licenses/agpl.html).-
from odoo import api, fields, models


class AccountAccount(models.Model):
    _inherit = "account.account"

    centralized = fields.Boolean(
        help="If flagged, no details will be displayed in "
        "the General Ledger report (the webkit one only), "
        "only centralized amounts per period.",
    )
    # Odoo 20 removed ``account.group``: the chart of accounts hierarchy is now
    # carried by ``account.account.parent_id`` (parent_path / code_path).
    # These helpers keep the vocabulary used by the trial balance hierarchy.
    child_account_ids = fields.One2many(
        comodel_name="account.account",
        inverse_name="parent_id",
        string="Child Accounts",
        context={"active_test": False},
    )
    level = fields.Integer(compute="_compute_level", recursive=True)
    complete_code = fields.Char(
        "Full Code",
        compute="_compute_complete_code",
        recursive=True,
        depends_context=("company",),
    )
    complete_name = fields.Char(
        "Full Name", compute="_compute_complete_name", recursive=True
    )

    @api.depends("parent_id", "parent_id.level")
    def _compute_level(self):
        for account in self:
            account.level = account.parent_id.level + 1 if account.parent_id else 0

    @api.depends("code", "parent_id.complete_code")
    def _compute_complete_code(self):
        for account in self:
            if account.parent_id.complete_code:
                account.complete_code = (
                    f"{account.parent_id.complete_code} / {account.code or ''}"
                )
            else:
                account.complete_code = account.code or ""

    @api.depends("name", "parent_id.complete_name")
    def _compute_complete_name(self):
        for account in self:
            if account.parent_id.complete_name:
                account.complete_name = (
                    f"{account.parent_id.complete_name} / {account.name}"
                )
            else:
                account.complete_name = account.name
