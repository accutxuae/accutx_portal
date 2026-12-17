// Ported from accutxerp Client Script "Micro Vista - Resubmit Button" (tested).
frappe.ui.form.on("Sales Invoice", {
    refresh(frm) {
        if (frm.doc.docstatus !== 1) return;
        const st = frm.doc.custom_mv_einvoice_status || "";
        const remark = frm.doc.custom_mv_remark || "";
        const canResend = st === "Failed" || (st === "Pending" && (remark.startsWith("Validation failed") || remark.startsWith("HTTP")));
        if (!canResend) return;
        frm.add_custom_button(__("Resubmit to Micro Vista"), () => {
            frappe.confirm(__("Send this invoice to Micro Vista again? Fix the errors in the Remark (UAE Compliance tab) first."), () => {
                frappe.call({ method: "accutx_portal.einvoice.outbound.resubmit", args: { name: frm.doc.name }, freeze: true }).then(() => {
                    frappe.show_alert({ message: __("Queued. Micro Vista\'s answer appears in the Remark on the UAE Compliance tab within about a minute."), indicator: "green" });
                    frm.reload_doc();
                });
            });
        }, __("E-Invoice"));
    }
});

// Own-company invoice numbering (Sales Invoice Series): the standard series dropdown is ignored
// when the company has one, so hide it and show the number the invoice will get.
frappe.ui.form.on("Sales Invoice", {
    refresh(frm) { accutx_show_series(frm); },
    company(frm) { accutx_show_series(frm); },
    is_return(frm) { accutx_show_series(frm); },
});

function accutx_show_series(frm) {
    if (!frm.is_new() || !frm.doc.company) return;
    frappe.call({
        method: "accutx_portal.accutx_portal.doctype.sales_invoice_series.sales_invoice_series.get_for_company",
        args: { company: frm.doc.company },
    }).then(r => {
        const s = r.message;
        frm.toggle_display("naming_series", !s);
        if (!s) return;
        const next = (frm.doc.is_return && s.next_credit_note_name) || s.next_invoice_name;
        frm.set_intro(__("This will be numbered from your Sales Invoice Series, next number {0}.", [next.bold()]), "blue");
    });
}
