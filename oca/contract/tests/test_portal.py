# Copyright 2020 Tecnativa - Víctor Martínez
# License LGPL-3.0 or later (http://www.gnu.org/licenses/lgpl)

import json

from odoo.http.session import session_store
from odoo.tests import HttpCase, tagged
from odoo.tools import mute_logger
from odoo.tools.safe_eval import safe_eval, time

from odoo.addons.base.tests.common import BaseCommon


@tagged("post_install", "-at_install")
class TestContractPortal(HttpCase, BaseCommon):
    # Odoo 20 : sans cette liste vide, BaseCommon rejoue chaque test avec un utilisateur
    # « Test User » limité à base.group_user (AccessError sur contrats, journaux, contacts).
    _test_user_groups = ()

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        # Odoo 20 : BaseCommon exécute les tests avec un utilisateur restreint ;
        # ces tests créent des contacts et des contrats, on repasse en administrateur.
        cls.env = cls.env(user=cls.env.ref("base.user_admin"))

    def test_portal_contract_type_split(self):
        partner = self.env["res.partner"].create({"name": "partner both sides"})
        customer, supplier = self.env["contract.contract"].create(
            [
                {
                    "name": "Customer Contract",
                    "partner_id": partner.id,
                    "contract_type": "sale",
                },
                {
                    "name": "Supplier Contract",
                    "partner_id": partner.id,
                    "contract_type": "purchase",
                },
            ]
        )
        (customer | supplier).message_subscribe(partner_ids=partner.ids)
        self._create_new_portal_user(
            partner_id=partner.id, login="portal_split", password="portal_split"
        )
        self.authenticate("portal_split", "portal_split")
        session_store().save(self.session)

        counters = self.url_open(
            url="/my/counters",
            data=json.dumps(
                {
                    "params": {
                        "counters": {
                            "contract_count": "client_category",
                            "supplier_contract_count": "vendor_category",
                        }
                    }
                }
            ),
            headers={"Content-Type": "application/json"},
        ).json()["result"]
        self.assertEqual(counters["contract_count"], 1)
        self.assertEqual(counters["supplier_contract_count"], 1)
        home = self.url_open(url="/my").text
        self.assertIn("Your Contracts", home)
        self.assertIn("Our Contracts", home)

        customer_page = self.url_open(url="/my/contracts?filterby=customer").text
        self.assertIn(customer.name, customer_page)
        self.assertNotIn(supplier.name, customer_page)
        supplier_page = self.url_open(url="/my/contracts?filterby=supplier").text
        self.assertIn(supplier.name, supplier_page)
        self.assertNotIn(customer.name, supplier_page)

    def test_portal_contract_empty_list(self):
        partner = self.env["res.partner"].create({"name": "partner no contracts"})
        self._create_new_portal_user(
            partner_id=partner.id, login="portal_empty", password="portal_empty"
        )
        self.authenticate("portal_empty", "portal_empty")
        session_store().save(self.session)
        page = self.url_open(url="/my/contracts").text
        self.assertIn("alert-warning", page)
        self.assertNotIn("o_portal_my_doc_table", page)

    def test_portal_contract_report(self):
        """The sidebar "View Details" button renders the contract report."""
        partner = self.env["res.partner"].create({"name": "partner test report"})
        contract = self.env["contract.contract"].create(
            {"name": "Reported Contract", "partner_id": partner.id}
        )
        self._create_new_portal_user(
            partner_id=partner.id, login="portal_report", password="portal_report"
        )
        url_report = (
            f"/my/contracts/{contract.id}"
            f"?access_token={contract._portal_ensure_token()}&report_type=html"
        )
        # Anonymous visitor coming from the e-mail link: the token alone grants
        # access.
        response = self.url_open(url=url_report)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Recurring Items", response.text)
        # Logged-in portal user
        self.authenticate("portal_report", "portal_report")
        session_store().save(self.session)
        response = self.url_open(url=url_report)
        self.assertEqual(response.status_code, 200)
        self.assertIn("Recurring Items", response.text)
        # The PDF variant names the downloaded file after the contract, and
        # names it the same way the backend Print action does.
        filename = contract._get_report_base_filename()
        self.assertEqual(filename, f"Contract - {contract.display_name}")
        report = self.env.ref("contract.report_contract")
        self.assertEqual(
            safe_eval(report.print_report_name, {"object": contract, "time": time}),
            filename,
        )
