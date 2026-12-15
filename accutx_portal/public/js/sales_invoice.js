// Ported from accutxerp Client Script "Micro Vista - Resubmit Button" (tested).
frappe.ui.form.on("Sales Invoice", {
    refresh(frm) {
        if (frm.doc.docstatus !== 1) return;
        const st = frm.doc.custom_mv_einvoice_status || "";
        const remark = frm.doc.custom_mv_remark || "";
        const canResend = st === "Failed" || (st === "Pending" && (remark.startsWith("Validation failed") || remark.startsWith("HTTP")));
        if (!canResend) return;
        frm.add_custom_button(__("Resubmit to Micro Vista"), () => {
            frappe.confirm(__("Send this invoice to Micro Vista again? Fix the errors in the Remark first."), () => {
                frappe.call({ method: "accutx_portal.einvoice.outbound.resubmit", args: { name: frm.doc.name }, freeze: true }).then(() => {
                    frappe.show_alert({ message: __("Queued. Micro Vista's answer appears in the Remark within about a minute."), indicator: "green" });
                    frm.reload_doc();
                });
            });
        }, __("E-Invoice"));
    }
});
