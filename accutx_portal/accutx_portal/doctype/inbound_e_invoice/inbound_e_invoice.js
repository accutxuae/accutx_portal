// Ported from accutxerp Client Script "Inbound E-Invoice - Buttons" (tested), without Purchase Order/Receipt.
frappe.ui.form.on("Inbound E-Invoice", {
    setup(frm) {
        frm.set_query("supplier", () => ({ filters: { disabled: 0 } }));
        frm.set_query("item_code", "items", () => ({ filters: { disabled: 0 } }));
        frm.set_query("original_purchase_invoice", () => ({
            filters: { supplier: frm.doc.supplier || "", company: frm.doc.company, docstatus: 1, is_return: 0 }
        }));
    },
    refresh(frm) {
        if (frm.is_new()) return;
        const is_cn = frm.doc.invoice_type === "Credit Note";
        if (frm.doc.status === "Ready" && !frm.doc.purchase_invoice) {
            const label = is_cn ? __("Create Debit Note") : __("Create Purchase Invoice");
            frm.add_custom_button(label, () => {
                frappe.call({ method: "accutx_portal.einvoice.inbound.create_purchase_invoice", args: { name: frm.doc.name }, freeze: true })
                    .then(r => { if (r.message) frappe.set_route("Form", "Purchase Invoice", r.message); });
            }).addClass("btn-primary");
        }
        if (["New", "Needs Review", "Ready"].includes(frm.doc.status)) {
            frm.add_custom_button(__("Ignore"), () => { frm.set_value("status", "Ignored"); frm.save(); }, __("Actions"));
        }
        if (frm.doc.status === "Ignored") {
            frm.add_custom_button(__("Restore"), () => { frm.set_value("status", "Needs Review"); frm.save(); }, __("Actions"));
        }
        frm.add_custom_button(__("Reconciliation"), () => frappe.set_route("query-report", "Inbound E-Invoice Reconciliation"), __("Actions"));
        const colors = { "Ready": "green", "Needs Review": "orange", "Completed": "blue", "Ignored": "gray", "New": "red" };
        frm.page.set_indicator(__(frm.doc.status), colors[frm.doc.status] || "gray");
    }
});
