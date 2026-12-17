// Customer and Supplier: show the fields a UAE e-invoice (PINT AE) needs.
function accutx_einvoice_party_check(frm) {
    if (frm.is_new()) {
        frm.set_intro(frm.doctype === "Customer"
            ? __("For e-invoicing, Company customers need a Buyer Category. B2B and B2G also need the E-Invoicing tab answers and a primary address with Emirate.")
            : __("For e-invoicing, fill Tax ID (TRN) and an address with Address Line 1, City, Emirate and Country."), "blue");
        return;
    }
    frappe.call({
        method: "accutx_portal.einvoice.mandatory.party_missing",
        args: { doctype: frm.doctype, name: frm.doc.name },
    }).then((r) => {
        const missing = r.message || [];
        frm.set_intro("");
        if (missing.length) {
            frm.set_intro(
                __("Missing for e-invoicing (mandatory): ") + missing.map((m) => frappe.utils.escape_html(m)).join(", "),
                "red"
            );
        }
    });
}

["Customer", "Supplier"].forEach((dt) => {
    frappe.ui.form.on(dt, {
        refresh: accutx_einvoice_party_check,
        after_save: accutx_einvoice_party_check,
    });
});
