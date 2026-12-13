/* Portage Odoo 20 (Owl 3) : le bouton de configuration du champ produit est désormais piloté par
   hasConfigurationButton / configurationButtonHelp / onEditConfiguration du composant de base (sale) ;
   on s'y greffe au lieu d'étendre le gabarit. */
import {patch} from "@web/core/utils/patch";
import {useService} from "@web/core/utils/hooks";
import {_t} from "@web/core/l10n/translation";
import {SaleOrderLineProductField} from "@sale/js/sale_product_field/sale_product_field";

patch(SaleOrderLineProductField.prototype, {
    setup() {
        super.setup(...arguments);
        this.action = useService("action");
    },

    get isConfigurableContract() {
        return Boolean(this.props.record.data.is_contract);
    },

    get hasConfigurationButton() {
        return super.hasConfigurationButton || this.isConfigurableContract;
    },

    get configurationButtonHelp() {
        if (this.isConfigurableContract) {
            return _t("Configure contract");
        }
        return super.configurationButtonHelp;
    },

    async _onProductUpdate() {
        await super._onProductUpdate(...arguments);
        if (this.isConfigurableContract) {
            this._openContractConfigurator(true);
        }
    },

    async onEditConfiguration() {
        if (this.isConfigurableContract) {
            return this._openContractConfigurator();
        }
        return super.onEditConfiguration(...arguments);
    },

    get contractContext() {
        const data = this.props.record.data;
        const root = this.props.record.model.root.data;
        return {
            active_model: this.props.record.resModel,
            active_id: this.props.record.resId,
            default_product_id: data.product_id && data.product_id.id,
            default_partner_id: root.partner_id && root.partner_id.id,
            default_company_id: root.company_id && root.company_id.id,
            default_recurrence_number: data.recurrence_number,
            default_recurrence_interval: data.recurrence_interval,
            default_recurring_rule_type: data.recurring_rule_type,
            default_recurring_invoicing_type: data.recurring_invoicing_type,
            default_product_uom_qty: data.product_uom_qty,
            default_contract_id: data.contract_id && data.contract_id.id,
            default_recurring_interval: data.recurring_interval,
            default_date_start: data.date_start,
            default_date_end: data.date_end,
            default_is_auto_renew: data.is_auto_renew,
            default_auto_renew_interval: data.auto_renew_interval,
            default_auto_renew_rule_type: data.auto_renew_rule_type,
            default_contract_start_date_method: data.contract_start_date_method,
        };
    },

    async _openContractConfigurator(isNew = false) {
        const actionContext = this.contractContext;
        this.action.doAction("product_contract.product_contract_configurator_action", {
            additionalContext: actionContext,
            onClose: async (closeInfo) => {
                if (closeInfo && !closeInfo.special && closeInfo.productContractConfiguration) {
                    await this.props.record._update(closeInfo.productContractConfiguration, {
                        withoutOnchange: true,
                    });
                } else if (isNew) {
                    await this.props.record.update({
                        [this.props.name]: false,
                    });
                }
            },
        });
    },
});
