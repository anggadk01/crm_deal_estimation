import { Component, onWillStart, useState } from "@odoo/owl";
import { registry } from "@web/core/registry";
import { useService } from "@web/core/utils/hooks";
import { deserializeDateTime } from "@web/core/l10n/dates";

export class CrmEstimationDashboard extends Component {
    static template = "crm_estimation.Dashboard";
    static props = ["*"];

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            loading: true,
            data: { total_count: 0, total_amount: 0, overall_count: 0, overall_amount: 0, records: [] },
        });
        onWillStart(() => this.loadData());}

    async loadData() {
        this.state.loading = true;
        this.state.data = await this.orm.call(
            "crm.lead",
            "get_high_priority_pipeline_summary",
            [],
            { limit: 20 }
        );
        this.state.loading = false;}

    formatAmount(value) {
        return new Intl.NumberFormat(undefined, { maximumFractionDigits: 0 }).format(value || 0);}

    formatDate(value) {
        return value ? deserializeDateTime(value).toFormat("yyyy-MM-dd HH:mm") : "-";}

    openLead(leadId) {
        this.action.doAction({
            type: "ir.actions.act_window",
            res_model: "crm.lead",
            res_id: leadId,
            views: [[false, "form"]],
        });
    }
}

registry.category("actions").add("crm_estimation.dashboard", CrmEstimationDashboard);
