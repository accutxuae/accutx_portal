import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class InboundEInvoice(Document):
    def validate(self):
        self.fill_totals_from_items()
        self.check_duplicate()
        self.check_purchase_order()
        if self.status not in ("Completed", "Ignored"):
            self.status = "Ready" if self.supplier and all(i.item_code for i in self.items) else "Needs Review"

    def fill_totals_from_items(self):
        # Micro Vista sometimes sends empty header totals with filled lines.
        if self.items and not flt(self.grand_total):
            self.net_total = sum(flt(i.net_amount) for i in self.items)
            self.tax_total = sum(flt(i.vat_amount) for i in self.items)
            self.grand_total = flt(self.net_total) + flt(self.tax_total)

    def check_duplicate(self):
        # The sandbox delivered the same invoice twice under two IDs.
        if not (self.invoice_number and self.seller_trn):
            return
        dup = frappe.db.get_value(
            "Inbound E-Invoice",
            {"company": self.company, "seller_trn": self.seller_trn, "invoice_number": self.invoice_number,
             "invoice_type": self.invoice_type, "name": ["!=", self.name or ""], "status": ["!=", "Ignored"]},
            "name",
        )
        if dup:
            msg = _("Possible duplicate of {0} (same seller TRN and invoice number)").format(dup)
            if msg not in (self.review_note or ""):
                self.review_note = "\n".join(filter(None, [self.review_note, msg]))

    def check_purchase_order(self):
        if not self.purchase_order:
            return
        po = frappe.db.get_value("Purchase Order", self.purchase_order, ["supplier", "company", "docstatus"], as_dict=1)
        if not po or po.docstatus != 1 or po.company != self.company or (self.supplier and po.supplier != self.supplier):
            frappe.throw(_("Purchase Order must be submitted and belong to the same supplier and company"))
        po_items = set(frappe.get_all("Purchase Order Item", {"parent": self.purchase_order}, pluck="item_code"))
        missing = [i.item_code for i in self.items if i.item_code and i.item_code not in po_items]
        if missing:
            frappe.msgprint(_("Not on the Purchase Order: {0}").format(", ".join(missing)), indicator="orange", alert=True)
