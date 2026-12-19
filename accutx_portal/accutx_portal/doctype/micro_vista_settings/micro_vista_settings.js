frappe.ui.form.on("Micro Vista Settings", {
  refresh(frm) {
    if (frm.is_new() || !frappe.user.has_role("System Manager")) return;
    frm.add_custom_button(__("Recount Credits Used"), () => {
      frappe.call({
        method: "accutx_portal.einvoice.credits.recount",
        args: { company: frm.doc.name },
        freeze: true,
        freeze_message: __("Counting inbound invoices in Micro Vista..."),
        callback: () => frm.reload_doc(),
      });
    });
  },
});
