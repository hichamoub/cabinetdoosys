import {KanbanRecord, kanbanRecordProps} from "@web/views/kanban/kanban_record";
import {t, useProps} from "@odoo/owl";

export class ReconcileKanbanRecord extends KanbanRecord {
    // Owl 3: useProps() only exposes the declared keys
    props = useProps({
        ...kanbanRecordProps,
        selectedRecordId: t.any().optional(),
    });
    // Odoo 20: getRecordClasses() was renamed getCardClasses()
    getCardClasses() {
        var result = super.getCardClasses();
        if (this.props.selectedRecordId === this.props.record.resId) {
            result += " o_kanban_record_reconcile_oca_selected";
        }
        return result;
    }
}
