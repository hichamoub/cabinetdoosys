// Odoo 20: the chatter component now lives in @mail/chatter/web_portal_project
import {Chatter} from "@mail/chatter/web_portal_project/chatter";
import {Component, useProps} from "@odoo/owl";
import {registry} from "@web/core/registry";
import {standardFieldProps} from "@web/views/fields/standard_field_props";

export class AccountReconcileChatterWidget extends Component {
    static template = "account_reconcile_oca.AccountReconcileChatterWidget";
    static components = {Chatter};
    props = useProps({...standardFieldProps});

    get threadModel() {
        return this.props.record.fields[this.props.name].relation;
    }
    get threadId() {
        // Odoo 20: many2one values are {id, display_name} objects (or false)
        const value = this.props.record.data[this.props.name];
        return (value && value.id) || false;
    }
}
export const AccountReconcileChatterWidgetField = {
    component: AccountReconcileChatterWidget,
    supportedTypes: ["many2one"],
};
registry
    .category("fields")
    .add("account_reconcile_oca_chatter", AccountReconcileChatterWidgetField);
