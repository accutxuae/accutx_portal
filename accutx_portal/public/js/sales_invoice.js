// Ported from accutxerp Client Script "Micro Vista - Resubmit Button" (tested).
const ACCUTX_EINV_COLORS = { Pending: "orange", Generated: "green", Failed: "red", Cancelled: "gray" };

// Title: the invoice number (e.g. INV-00001) instead of the customer name.
function accutx_title_is_name(frm) {
    if (!frm.toolbar || frm.toolbar.__accutx_title) return;
    const orig = frm.toolbar.set_title.bind(frm.toolbar);
    frm.toolbar.set_title = function () {
        orig();
        if (!frm.is_new()) frm.page.set_title(frm.doc.name);
    };
    frm.toolbar.__accutx_title = true;
    frm.toolbar.set_title();
}

// E-Invoice status pill next to the payment status pill.
function accutx_einvoice_pill(frm) {
    const area = frm.page.indicator && frm.page.indicator.parent();
    if (!area || !area.length) return;
    area.find(".accutx-einv-pill").remove();
    const st = frm.doc.custom_mv_einvoice_status;
    if (frm.is_new() || !st) return;
    $(`<span class="indicator-pill no-indicator-dot whitespace-nowrap accutx-einv-pill ${ACCUTX_EINV_COLORS[st] || "gray"}"
             style="margin-left: var(--margin-sm, 8px)" title="${__("E-Invoice Status")}">
         <span>${__("E-Invoice")}: ${__(st)}</span></span>`).insertAfter(frm.page.indicator);
}

frappe.ui.form.on("Sales Invoice", {
    refresh(frm) {
        accutx_title_is_name(frm);
        accutx_einvoice_pill(frm);
        if (frm.doc.docstatus !== 1) return;
        const st = frm.doc.custom_mv_einvoice_status || "";
        const remark = frm.doc.custom_mv_remark || "";
        const canResend = st === "Failed" || (st === "Pending" && (remark.startsWith("Validation failed") || remark.startsWith("HTTP")));
        if (!canResend) return;
        frm.add_custom_button(__("Resubmit to Micro Vista"), () => {
            frappe.confirm(__("Send this invoice to Micro Vista again? Fix the errors in the Remark (UAE Compliance tab) first."), () => {
                frappe.call({ method: "accutx_portal.einvoice.outbound.resubmit", args: { name: frm.doc.name }, freeze: true }).then(() => {
                    frappe.show_alert({ message: __("Queued. Micro Vista's answer appears in the Remark on the UAE Compliance tab within about a minute."), indicator: "green" });
                    frm.reload_doc();
                });
            });
        }, __("E-Invoice"));
    },
    custom_mv_einvoice_status: accutx_einvoice_pill,
});
