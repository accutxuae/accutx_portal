import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import flt


class InboundEInvoice(Document):
    def validate(self):
        # Ported from accutxerp "Inbound E-Invoice - Before Save" (tested), minus Purchase Order/Receipt.
        all_mapped = True
        for it in self.items:
            it.mapping_status = "Mapped" if it.item_code else "Unmapped"
            if not it.item_code:
                all_mapped = False
        if self.supplier and frappe.db.get_value("Supplier", self.supplier, "company") not in (None, self.company):
            frappe.throw(_("Supplier {0} belongs to another company").format(self.supplier))
        if (self.invoice_type == "Credit Note" and not self.original_purchase_invoice
                and self.preceding_invoice_number and self.supplier):
            self.original_purchase_invoice = frappe.db.get_value(
                "Purchase Invoice",
                {"bill_no": self.preceding_invoice_number, "supplier": self.supplier,
                 "company": self.company, "docstatus": 1, "is_return": 0},
                "name",
            )
        self.fill_totals_from_items()
        if self.status in ("New", "Needs Review", "Ready"):
            ok = (self.supplier and all_mapped and len(self.items) > 0
                  and (self.invoice_type != "Credit Note" or self.original_purchase_invoice))
            self.status = "Ready" if ok else "Needs Review"

    def fill_totals_from_items(self):
        # Micro Vista sometimes sends empty header totals with filled lines (seen on 17 sandbox invoices).
        if self.items and not (flt(self.net_total) or flt(self.tax_total) or flt(self.grand_total)):
            self.net_total = sum(flt(i.net_amount) for i in self.items)
            self.tax_total = sum(flt(i.vat_amount) for i in self.items)
            self.grand_total = flt(self.net_total) + flt(self.tax_total)
