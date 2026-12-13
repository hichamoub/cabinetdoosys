// Tableau de bord du cabinet (Owl 3) : indicateurs, échéances à venir, dossiers en retard, charge par collaborateur.
import { Component, onWillStart, proxy, useProps } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { standardActionServiceProps } from "@web/webclient/actions/action_plugin";

export class CabinetDashboard extends Component {
    static template = "doosys_cabinet.Dashboard";
    props = useProps(standardActionServiceProps);

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = proxy({ data: null, loading: true });
        onWillStart(() => this.load());
    }

    async load() {
        this.state.loading = true;
        this.state.data = await this.orm.call("cabinet.dossier", "get_dashboard_data", []);
        this.state.loading = false;
    }

    openObligations(domain, name) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: name,
            res_model: "cabinet.obligation",
            views: [[false, "list"], [false, "form"]],
            domain: domain,
            context: { search_default_group_dossier: 1 },
        });
    }

    openDossiers(domain, name) {
        this.action.doAction({
            type: "ir.actions.act_window",
            name: name,
            res_model: "cabinet.dossier",
            views: [[false, "list"], [false, "form"]],
            domain: domain,
        });
    }

    openDossier(id) {
        this.action.doAction({ type: "ir.actions.act_window", res_model: "cabinet.dossier", res_id: id, views: [[false, "form"]] });
    }

    openObligation(id) {
        this.action.doAction({ type: "ir.actions.act_window", res_model: "cabinet.obligation", res_id: id, views: [[false, "form"]] });
    }
}

registry.category("actions").add("cabinet_dashboard", CabinetDashboard);
