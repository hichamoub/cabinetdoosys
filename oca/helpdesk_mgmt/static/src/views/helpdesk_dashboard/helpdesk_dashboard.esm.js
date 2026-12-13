import {Component, onWillStart, proxy} from "@odoo/owl";
import {useBus, useService} from "@web/core/utils/hooks";
import {SIZES} from "@web/core/ui/ui_utils";

// Odoo 20 / Owl 3: no static props, proxy() instead of useState(), `ui.size` is a signal.
export class HelpdeskDashboard extends Component {
    static template = "helpdesk_mgmt.HelpdeskDashboard";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.uiService = useService("ui");
        useBus(this.uiService.bus, "resize", () => this.updateGridTemplateColumns());
        this.state = proxy({
            gridTemplateColumns: this._getGridTemplateColumns(),
        });
        onWillStart(async () => {
            this.helpdeskData = await this.orm.call(
                "helpdesk.ticket.team",
                "retrieve_dashboard"
            );
        });
    }

    onClickSection(section) {
        if (section.action) {
            this.action.doAction(section.action);
        }
    }

    _getGridTemplateColumns() {
        const size =
            typeof this.uiService.size === "function"
                ? this.uiService.size()
                : this.uiService.size;
        switch (size) {
            case SIZES.XS:
                return 2;
            case SIZES.SM:
                return 3;
            case SIZES.XXL:
                return 6;
            default:
                return 4;
        }
    }

    updateGridTemplateColumns() {
        this.state.gridTemplateColumns = this._getGridTemplateColumns();
    }
}
