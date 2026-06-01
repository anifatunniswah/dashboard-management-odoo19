/** @odoo-module **/

import { registry } from "@web/core/registry";
import { Component, useState, onWillStart } from "@odoo/owl";
import { useService } from "@web/core/utils/hooks";

class BltiManagementDashboard extends Component {
    static template = "dashboard_blti.ManagementDashboard";

    setup() {
        this.orm = useService("orm");
        this.action = useService("action");
        this.state = useState({
            loading: true,
            period: "this_month",
            data: null,
            error: null,
        });
        onWillStart(async () => { await this.load(); });
    }

    async load() {
        this.state.loading = true;
        this.state.error = null;
        try {
            this.state.data = await this.orm.call(
                "blti.dashboard.service",
                "get_management_overview",
                [this.state.period],
                {}
            );
        } catch (e) {
            this.state.error = "Gagal memuat data: " + (e.message || e);
        } finally {
            this.state.loading = false;
        }
    }

    async onChangePeriod(ev) {
        this.state.period = ev.target.value;
        await this.load();
    }

    formatNumber(val) {
        return (val || 0).toLocaleString("id-ID");
    }

    formatCurrency(val) {
        return `Rp ${this.formatNumber(val)}`;
    }

    // Generic open list action
    async openList(model, domain, name) {
        return this.action.doAction({
            type: "ir.actions.act_window",
            name: name,
            res_model: model,
            views: [[false, "list"], [false, "form"]],
            domain: domain,
        });
    }

    // Sales specific
    async openSalesOrders() {
        const { date_from, date_to } = this.state.data.period;
        await this.openList("sale.order", [
            ["state", "in", ["sale", "done"]],
            ["date_order", ">=", date_from],
            ["date_order", "<=", date_to]
        ], "Sales Orders");
    }

    async openQuotations() {
        const { date_from, date_to } = this.state.data.period;
        await this.openList("sale.order", [
            ["state", "in", ["draft", "sent"]],
            ["date_order", ">=", date_from],
            ["date_order", "<=", date_to]
        ], "Quotations");
    }

    async openPipelineBySalesperson() {
        const { date_from, date_to } = this.state.data.period;
        await this.openList("crm.lead", [
            ["type", "=", "opportunity"],
            ["create_date", ">=", date_from],
            ["create_date", "<=", date_to]
        ], "Pipeline Opportunities");
    }

    async openTopSalespersons() {
        const { date_from, date_to } = this.state.data.period;
        await this.openList("sale.order", [
            ["state", "in", ["sale", "done"]],
            ["date_order", ">=", date_from],
            ["date_order", "<=", date_to]
        ], "Sales Orders by Salesperson");
    }

    // Purchase
    async openRFQ() {
        const { date_from, date_to } = this.state.data.period;
        await this.openList("purchase.order", [
            ["state", "in", ["draft", "sent"]],
            ["date_order", ">=", date_from],
            ["date_order", "<=", date_to]
        ], "RFQ");
    }

    async openLateRFQ() {
        const cutoff = new Date();
        cutoff.setDate(cutoff.getDate() - 7);
        await this.openList("purchase.order", [
            ["state", "in", ["draft", "sent"]],
            ["create_date", "<", cutoff.toISOString().slice(0,10)]
        ], "Late RFQ");
    }

    async openPurchaseOrders() {
        const { date_from, date_to } = this.state.data.period;
        await this.openList("purchase.order", [
            ["state", "in", ["purchase", "done"]],
            ["date_order", ">=", date_from],
            ["date_order", "<=", date_to]
        ], "Purchase Orders");
    }

    async openRFQDetail(rfqId) {
        return this.action.doAction({
            type: "ir.actions.act_window",
            name: "RFQ Details",
            res_model: "purchase.order",
            views: [[false, "form"]],
            res_id: rfqId,
        });
    }

    async openReceiptStatus(status) {
        let state_filter = [];
        if (status === 'draft') state_filter = ['draft'];
        else if (status === 'ready') state_filter = ['confirmed', 'assigned'];
        else if (status === 'done') state_filter = ['done'];
        else if (status === 'cancel') state_filter = ['cancel'];
        await this.openList("stock.picking", [
            ["picking_type_code", "=", "incoming"],
            ["state", "in", state_filter]
        ], "Receipts");
    }

    async openLateReceipts() {
        await this.openList("stock.picking", [
            ["picking_type_code", "=", "incoming"],
            ["scheduled_date", "<", new Date().toISOString().slice(0,10)],
            ["state", "not in", ["done", "cancel"]]
        ], "Late Receipts");
    }

    async openVendorPurchase() {
        await this.openList("purchase.order", [], "Vendor Purchases");
    }

    // Inventory
    async openDeliveryDone() {
        await this.openList("stock.picking", [
            ["state", "=", "done"],
            ["picking_type_code", "=", "outgoing"]
        ], "Deliveries Done");
    }

    async openReceiptDone() {
        await this.openList("stock.picking", [
            ["state", "=", "done"],
            ["picking_type_code", "=", "incoming"]
        ], "Receipts Done");
    }

    async openInternalTransferDone() {
        await this.openList("stock.picking", [
            ["state", "=", "done"],
            ["picking_type_code", "=", "internal"]
        ], "Internal Transfers");
    }

    // Invoicing
    async openCustomerInvoices() {
        const { date_from, date_to } = this.state.data.period;
        await this.openList("account.move", [
            ["move_type", "=", "out_invoice"],
            ["state", "=", "posted"],
            ["invoice_date", ">=", date_from],
            ["invoice_date", "<=", date_to]
        ], "Customer Invoices");
    }

    async openVendorBills() {
        const { date_from, date_to } = this.state.data.period;
        await this.openList("account.move", [
            ["move_type", "=", "in_invoice"],
            ["state", "=", "posted"],
            ["invoice_date", ">=", date_from],
            ["invoice_date", "<=", date_to]
        ], "Vendor Bills");
    }

    async openFundRequests() {
        const { date_from, date_to } = this.state.data.period;
        await this.openList("hr.expense", [
            ["date", ">=", date_from],
            ["date", "<=", date_to]
        ], "Expenses (Fund Requests)");
    }

    async openReimbursements() {
        const { date_from, date_to } = this.state.data.period;
        await this.openList("hr.expense", [
            ["date", ">=", date_from],
            ["date", "<=", date_to],
            ["state", "in", ["approved", "done", "post"]]
        ], "Reimbursements");
    }

    // Project
    async openProjects() {
        await this.openList("project.project", [["active", "=", true]], "Projects");
    }

    async openCancelledProjects() {
        await this.openList("project.project", [["stage_id.name", "=", "Cancelled"]], "Cancelled Projects");
    }

    async openTasks() {
        await this.openList("project.task", [["active", "=", true]], "Tasks");
    }

    async openOverdueTasks() {
        await this.openList("project.task", [
            ["date_deadline", "<", new Date().toISOString().slice(0,10)],
            ["stage_id.fold", "=", false]
        ], "Overdue Tasks");
    }
}

registry.category("actions").add("blti_management_dashboard", BltiManagementDashboard);