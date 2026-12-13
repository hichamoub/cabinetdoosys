// Odoo 20: BadgeSelectionField became BadgesSelectionField (badges_selection)
// and only supports selection fields: the many2one support (options fetched
// with web_search_read, like the radio widget does) is implemented here.
import {
    BadgesSelectionField,
    badgesSelectionField,
} from "@web/views/fields/badges_selection/badges_selection_field";
import {ConnectionLostError} from "@web/core/network/rpc";
import {standardFieldProps} from "@web/views/fields/standard_field_props";
import {t, useProps} from "@odoo/owl";
import {getFieldDomain} from "@web/model/relational_model/utils";
import {registry} from "@web/core/registry";
import {useSpecialData} from "@web/views/fields/relational_utils";

export class FieldSelectionBadgeUncheck extends BadgesSelectionField {
    // Owl 3: useProps() only exposes the declared keys, so the whole schema
    // of BadgesSelectionField is repeated here, plus the many2one domain.
    props = useProps({
        ...standardFieldProps,
        iconMapping: t.object().optional({}),
        allowedSelectionField: t.string().optional(),
        excludedSelectionField: t.string().optional(),
        badgeLimit: t.number().optional(),
        defaultIcon: t.string().optional(),
        canDeselect: t.boolean().optional(),
        domain: t.or([t.array(), t.function()]).optional(),
    });

    setup() {
        super.setup(...arguments);
        this.type = this.props.record.fields[this.props.name].type;
        if (this.type === "many2one") {
            this.specialData = useSpecialData(async (orm, props) => {
                const {relation} = props.record.fields[props.name];
                const domain = getFieldDomain(props.record, props.name, props.domain);
                const kwargs = {
                    specification: {display_name: 1},
                    domain,
                };
                const {records} = await orm
                    .call(relation, "web_search_read", [], kwargs)
                    .catch((error) => {
                        if (error instanceof ConnectionLostError) {
                            if (this.props.record.data[this.props.name]) {
                                return {
                                    records: [this.props.record.data[this.props.name]],
                                };
                            }
                            return {records: []};
                        }
                        throw error;
                    });
                return records.map((record) => [record.id, record.display_name]);
            });
        }
    }

    get options() {
        if (this.type === "many2one") {
            return (this.specialData.data || []).map(([value, label]) => [
                value,
                label,
                this.props.iconMapping[value] ?? this.props.defaultIcon,
            ]);
        }
        return super.options;
    }

    get string() {
        if (this.type === "many2one") {
            const selected = this.options.find((o) => o[0] === this.value);
            return selected ? selected[1] : "";
        }
        return super.string;
    }

    get value() {
        const value = this.props.record.data[this.props.name];
        if (this.type === "many2one") {
            return (value && value.id) || false;
        }
        return value;
    }

    onChange(value) {
        // Clicking on the selected badge unselects it
        if (value === this.value || value === false) {
            this.props.record.update({[this.props.name]: false});
            return;
        }
        if (this.type === "many2one") {
            const option = this.options.find((item) => item[0] === value);
            this.props.record.update({
                [this.props.name]: {
                    id: value,
                    display_name: option ? option[1] : undefined,
                },
            });
            return;
        }
        super.onChange(...arguments);
    }

    get baseBadgeProps() {
        return {
            ...super.baseBadgeProps,
            // Always allow unchecking the current badge
            canDeselect: true,
        };
    }
}

export const FieldSelectionBadgeUncheckField = {
    ...badgesSelectionField,
    component: FieldSelectionBadgeUncheck,
    supportedTypes: ["many2one", "selection"],
    extractProps(staticInfo, dynamicInfo) {
        return {
            ...badgesSelectionField.extractProps(staticInfo, dynamicInfo),
            domain: dynamicInfo.domain,
        };
    },
};
registry
    .category("fields")
    .add("selection_badge_uncheck", FieldSelectionBadgeUncheckField);
