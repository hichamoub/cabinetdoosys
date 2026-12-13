# Copyright 2025 Dixmit
# License AGPL-3.0 or later (https://www.gnu.org/licenses/agpl).
import odoo
from odoo.tools import mute_logger

from odoo.addons.web.tests.test_js import WebSuite


@odoo.tests.tagged("post_install", "-at_install")
class TestAccountReconcileOCAJS(WebSuite):
    """Test Account Reconcile OCA JS code"""

    def _get_hoot_filters(self, addons_from_asset_bundle, modules):
        # Odoo 20: get_hoot_filters() became
        # _get_hoot_filters(addons_from_asset_bundle, modules)
        self._test_params = [("+", "@account_reconcile_oca")]
        return super()._get_hoot_filters(addons_from_asset_bundle, modules)

    @mute_logger(
        "odoo.addons.account_reconcile_oca.tests.test_js.TestAccountReconcileOCAJS.test_automation_oca"
    )
    def test_automation_oca(self, modules=None):
        # Odoo 20: test_unit_desktop() takes the list of modules to test
        self.test_unit_desktop(modules or ["account_reconcile_oca"])
