frappe.ui.form.on("Sales Invoice Series", {
    onload(frm) {
        if (frm.is_new() && !frm.doc.company) {
            frm.set_value("company", frappe.defaults.get_user_default("Company"));
        }
    },
    refresh(frm) {
        if (!frm.is_new() && !frm.doc.enabled) {
            frm.dashboard.set_headline(__("Disabled: new invoices use the standard ERPNext series."), "orange");
        }
    },
});
