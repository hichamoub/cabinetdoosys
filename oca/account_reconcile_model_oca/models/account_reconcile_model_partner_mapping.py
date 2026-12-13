# Copyright 2024 Dixmit
# Copyright Odoo S.A. (model moved from Odoo 17 Community)
# Licence LGPL-3.0 or later (https://www.gnu.org/licenses/lgpl-3.0).
import re

from odoo import api, fields, models
from odoo.exceptions import ValidationError


class AccountReconcileModelPartnerMapping(models.Model):
    """Partner mapping of the reconciliation models (removed from Odoo core)."""

    _name = "account.reconcile.model.partner.mapping"
    _description = "Partner mapping for reconciliation models"
    _check_company_auto = True

    model_id = fields.Many2one(
        comodel_name="account.reconcile.model",
        readonly=True,
        required=True,
        ondelete="cascade",
    )
    company_id = fields.Many2one(related="model_id.company_id")
    partner_id = fields.Many2one(
        comodel_name="res.partner",
        string="Partner",
        required=True,
        ondelete="cascade",
        check_company=True,
    )
    payment_ref_regex = fields.Char(string="Find Text in Label")
    narration_regex = fields.Char(string="Find Text in Notes")

    @api.constrains("narration_regex", "payment_ref_regex")
    def validate_regex(self):
        for record in self:
            if not (record.narration_regex or record.payment_ref_regex):
                raise ValidationError(
                    self.env._(
                        "Please set at least one of the match texts to create a "
                        "partner mapping."
                    )
                )
            current_regex = None
            try:
                if record.payment_ref_regex:
                    current_regex = record.payment_ref_regex
                    re.compile(record.payment_ref_regex)
                if record.narration_regex:
                    current_regex = record.narration_regex
                    re.compile(record.narration_regex)
            except re.error as exc:
                raise ValidationError(
                    self.env._(
                        "The following regular expression is invalid to create a "
                        "partner mapping: %s",
                        current_regex,
                    )
                ) from exc
