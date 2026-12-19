// Ported from accutxerp Client Script "Inbound E-Invoice - Buttons" (tested), with its Purchase Order and Purchase Receipt options.
const po_filters = (frm) => ({ supplier: frm.doc.supplier || "", company: frm.doc.company, docstatus: 1,
    status: ["not in", ["Closed", "On Hold", "Completed"]] });
const inbound_call = (frm, method, args, doctype) => frappe.call({
    method: "accutx_portal.einvoice.inbound." + method, args: Object.assign({ name: frm.doc.name }, args || {}), freeze: true
}).then(r => { if (doctype && r.message) frappe.set_route("Form", doctype, r.message); else frm.reload_doc(); });

frappe.ui.form.on("Inbound E-Invoice", {
    setup(frm) {
        frm.set_query("supplier", () => ({ filters: { disabled: 0 } }));
        frm.set_query("item_code", "items", () => ({ filters: { disabled: 0 } }));
        frm.set_query("purchase_order", () => ({ filters: po_filters(frm) }));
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
        const open_invoice = !is_cn && !frm.doc.purchase_invoice && ["New", "Needs Review", "Ready"].includes(frm.doc.status);
        if (open_invoice && frm.doc.status === "Ready" && !frm.doc.purchase_receipt) {
            frm.add_custom_button(__("Purchase Receipt"), () => inbound_call(frm, "create_purchase_receipt", {}, "Purchase Receipt"), __("Create"));
        }
        if (open_invoice) {
            frm.add_custom_button(frm.doc.purchase_order ? __("Change Purchase Order") : __("Link Purchase Order"), () => {
                const d = new frappe.ui.Dialog({
                    title: __("Link Purchase Order"),
                    fields: [{ fieldname: "purchase_order", fieldtype: "Link", options: "Purchase Order", label: __("Purchase Order"),
                               reqd: 1, default: frm.doc.purchase_order, get_query: () => ({ filters: po_filters(frm) }) }],
                    primary_action_label: __("Link"),
                    primary_action(v) { d.hide(); inbound_call(frm, "link_purchase_order", { purchase_order: v.purchase_order }); }
                });
                d.show();
            }, __("Purchase Order"));
            if (frm.doc.purchase_order) {
                frm.add_custom_button(__("Unlink Purchase Order"), () => inbound_call(frm, "link_purchase_order", {}), __("Purchase Order"));
            }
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
