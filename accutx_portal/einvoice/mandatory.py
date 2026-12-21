"""The 51 mandatory fields of a PINT AE Tax eInvoice (UAE eInvoicing Programme,
MoF "Mandatory Fields in a PINT AE Tax eInvoice"), checked on the Micro Vista
request body built by payload.build_sales_invoice before it is sent.

Fields 7 (Business process type), 8 (Specification identifier), 16 and 25
(Seller and buyer tax scheme code) have fixed values and are not part of
Micro Vista's InvoiceRequestModel: Micro Vista fills them. Field 12 (Seller
electronic identifier) is the fixed scheme 0235. They are checked here only
where the request body carries them.
"""

import re

import frappe
from frappe import _

# (number in the MoF list, label, section, key in the request body)
HEADER_FIELDS = [
    (1, "Invoice number", "invoice", "invoiceNumber"),
    (2, "Invoice date", "invoice", "invoiceIssueDate"),
    (3, "Invoice type code", "invoice", "invoiceTypeCode"),
    (4, "Invoice currency code", "invoice", "invoiceCurrencyCode"),
    (5, "Invoice transaction type code", "invoice", "invoiceTransactionTypeCode"),
    (9, "Payment means type code", "payment", "paymentMeansTypeCode"),
    (10, "Seller name", "seller", "name"),
    (11, "Seller electronic address (TIN in Micro Vista Settings)", "seller", "electronicAddress"),
    (12, "Seller electronic identifier", "seller", "electronicaddressScheme"),
    (13, "Seller legal registration identifier (Micro Vista Settings)", "seller", "legalRegistrationIdentifier"),
    (14, "Seller legal registration identifier type (Micro Vista Settings)", "seller", "legalRegistrationIdentifierType"),
    (15, "Seller tax identifier (Company Tax ID / TRN)", "seller", "vatIdentifier"),
    (17, "Seller address line 1 (Company Address)", "seller", "addressLine1"),
    (18, "Seller city (Company Address)", "seller", "city"),
    (19, "Seller country subdivision (Emirate on the Company Address)", "seller", "uaeStateCodes"),
    (20, "Seller country code (Company Address Country)", "seller", "countryCode"),
    (21, "Buyer name", "buyer", "buyerName"),
    (22, "Buyer electronic address (customer TRN)", "buyer", "electronicAddress"),
    (23, "Buyer electronic identifier (customer TRN)", "buyer", "electronicAddressSchemeIdentifier"),
    (24, "Buyer tax identifier (customer Tax ID / TRN)", "buyer", "vatIdentifier"),
    (26, "Buyer address line 1 (Customer Address)", "buyer", "addressLine1"),
    (27, "Buyer city (Customer Address)", "buyer", "city"),
    (29, "Buyer country code (Customer Address Country)", "buyer", "countryCode"),
    (30, "Sum of invoice line net amount", "invoiceDetail", "sumOfInvoiceLineNetAmount"),
    (31, "Invoice total amount without tax", "invoiceDetail", "invoiceTotalAmountWithoutTax"),
    (32, "Invoice total tax amount", "invoiceDetail", "invoiceTotalTaxAmount"),
    (33, "Invoice total amount with tax", "invoiceDetail", "invoiceTotalAmountWithTax"),
    (34, "Amount due for payment", "invoiceDetail", "amountDueForPayment"),
]

LINE_FIELDS = [
    (39, "Invoice line identifier", "invoiceLineIdentifier"),
    (40, "Invoiced quantity", "invoicedQuantity"),
    (41, "Unit of measure code", "invoicedQuantityUnitOfMeasureCode"),
    (42, "Invoice line net amount", "invoiceLineNetAmount"),
    (43, "Item net price", "itemNetPrice"),
    (44, "Item gross price", "itemGrossPrice"),
    (45, "Item price base quantity", "itemPriceBaseQuantity"),
    (46, "Invoiced item tax category code", "invoicedItemTaxCategoryCode"),
    (47, "Invoiced item tax rate", "invoicedItemTaxRate"),
    (48, "VAT line amount in AED", "vatLineAmountInAED"),
    (49, "Invoice line amount in AED", "invoiceLineAmountInAED"),
    (50, "Item name", "itemName"),
    (51, "Item description", "itemDescription"),
]

# (taxable key, tax amount key, category code key, rate key or None)
TAX_BREAKDOWN = [
    ("taxableStandardRate", "taxAmountStandardRate", "taxCategoryCodeStandardRate", "taxCategoryRateStandardRate"),
    ("taxableZeroRated", "taxAmountZeroRated", "taxCategoryCodeZeroRated", None),
    ("taxableExempt", "taxAmountExempt", "taxCategoryCodeExempted", None),
    ("taxableNotSubject", "taxAmountNotSubject", "taxCategoryCodeNotSubjectToVAT", None),
]

TAX_INVOICE_CODE = "380"


def _blank(v):
    return v is None or (isinstance(v, str) and not v.strip())


def missing_fields(body):
    """Return the mandatory PINT AE fields that are empty in a Micro Vista request body."""
    missing = []
    for no, label, section, key in HEADER_FIELDS:
        if _blank((body.get(section) or {}).get(key)):
            missing.append(f"{no}. {label}")

    inv = body.get("invoice") or {}
    pay = body.get("payment") or {}
    buyer = body.get("buyer") or {}
    # 6. Payment due date: a credit note has none of its own.
    if inv.get("invoiceTypeCode") == TAX_INVOICE_CODE and _blank(pay.get("paymentDueDate")):
        missing.append("6. Payment due date")
    # 28. Buyer country subdivision: an emirate for a UAE buyer.
    if (buyer.get("countryCode") or "").upper() == "AE" and _blank(buyer.get("uaeStateCodes")):
        missing.append("28. Buyer country subdivision (Emirate on the Customer Address)")

    # 35-38. Tax breakdown: every category used needs its code, and the standard rate its rate.
    det = body.get("invoiceDetail") or {}
    used = [row for row in TAX_BREAKDOWN if det.get(row[0])]
    if not used:
        missing.append("35. Tax category taxable amount")
    for taxable, amount, code, rate in used:
        if _blank(det.get(amount)):
            missing.append(f"36. Tax category tax amount ({taxable})")
        if _blank(det.get(code)):
            missing.append(f"37. Tax category code ({taxable})")
        if rate and _blank(det.get(rate)):
            missing.append(f"38. Tax category rate ({taxable})")

    items = body.get("items") or []
    if not items:
        missing.append("39. Invoice line identifier (the invoice has no items)")
    for line in items:
        ref = line.get("invoiceLineIdentifier") or "?"
        for no, label, key in LINE_FIELDS:
            # A 'Not subject to VAT' (O) line has no VAT rate (BR-O-05), so 47 does not apply.
            if key == "invoicedItemTaxRate" and line.get("invoicedItemTaxCategoryCode") == "O":
                continue
            if _blank(line.get(key)):
                missing.append(f"{no}. {label} (row {ref})")
        # PINT AE ibr-184/185/186-ae: codes required by the item type (set on the Item master)
        itype = line.get("itemType")
        if itype in ("G", "B") and _blank(line.get("itemClassificationIdentifier")):
            missing.append(f"50. Item Classification Code (HS) on item {line.get('itemSellerIdentifier')} (row {ref})")
        if itype in ("S", "B") and _blank(line.get("serviceAccountingCode")):
            missing.append(f"50. Service Accounting Code on item {line.get('itemSellerIdentifier')} (row {ref})")
    missing.sort(key=lambda m: int(m.split(".", 1)[0]))  # in the MoF list's order
    return missing


def _num(m):
    return int(m.split(".", 1)[0])


def invoice_missing(si, body):
    """missing_fields, adjusted for the customer's e-invoicing classification (proposal page 1)."""
    from accutx_portal.einvoice.customer_rules import customer_missing
    from accutx_portal.einvoice.payload import _customer_einvoice

    missing = missing_fields(body)
    cust = _customer_einvoice(si.customer)
    ctype, cat = cust.get("customer_type"), cust.get("custom_buyer_category")
    if ctype == "Individual" or (ctype == "Company" and cat == "B2C"):
        # B2C and individual sales are outside the buyer identifier checks.
        return [m for m in missing if _num(m) not in (22, 23, 24)]
    if ctype == "Company" and not cat and frappe.get_meta("Customer").has_field("custom_buyer_category"):
        missing.append(f"21. Buyer Category on customer {si.customer} (E-Invoicing tab)")
    if cust.get("custom_peppol_registered") == "No":
        missing = [m for m in missing if _num(m) not in (22, 23)]
    if cust.get("custom_uae_vat_registered") == "No":
        missing = [m for m in missing if _num(m) != 24]
    if ctype == "Company" and cat in ("B2B", "B2G"):
        cdoc = frappe.get_doc("Customer", si.customer)
        for label, why in customer_missing(cdoc):
            missing.append(f"24. {label} on customer {si.customer}: {why}")
    missing.sort(key=_num)
    return missing


def vat_missing(doc, body):
    """VAT must be chosen on every line: 5%, zero-rated or exempt.

    Without a VAT row a line goes to Micro Vista as 'Not subject to VAT' (O), which
    is almost always a forgotten Sales Taxes and Charges Template (INV-00003).
    """
    rows = [line.get("invoiceLineIdentifier") or "?" for line in body.get("items") or []
            if line.get("invoicedItemTaxCategoryCode") == "O"]
    if not rows:
        return []
    has_vat_row = any(t.charge_type == "On Net Total" for t in doc.taxes or [])
    if not has_vat_row:
        return ["37. VAT: select a Sales Taxes and Charges Template (UAE VAT 5%, "
                "UAE VAT Zero or UAE VAT Exempted) in the Taxes and Charges section"]
    return [f"46. VAT category for row {r}: the 0% VAT row's account must name Zero or Exempt, "
            "or mark the item Zero Rated / Exempt" for r in rows]


def validate_sales_invoice(doc, method=None):
    """Sales Invoice before_submit: refuse to submit an invoice Micro Vista would reject
    for a missing mandatory field, when Micro Vista is enabled for its company."""
    if not frappe.db.get_value("Micro Vista Settings", doc.company, "enabled"):
        return
    from accutx_portal.einvoice.payload import build_sales_invoice

    st = frappe.get_doc("Micro Vista Settings", doc.company)
    body = build_sales_invoice(doc, st)
    missing = invoice_missing(doc, body)
    missing += vat_missing(doc, body)
    ttype = body["invoice"].get("invoiceTransactionTypeCode") or ""
    if ttype and not re.fullmatch(r"[01]{8}", ttype):
        missing.append(f"5. Invoice transaction type code must be 8 digits of 1 or 0, not {ttype}")
    if missing:
        frappe.throw(
            _("This invoice is missing fields that are mandatory for a UAE e-invoice (PINT AE):")
            + "<br><br>" + "<br>".join(frappe.utils.escape_html(m) for m in missing),
            title=_("E-Invoice mandatory fields missing"),
        )


def _party_address(doctype, name):
    from accutx_portal.einvoice.payload import _first_linked_address

    field = "customer_primary_address" if doctype == "Customer" else "supplier_primary_address"
    addr = None
    if frappe.get_meta(doctype).has_field(field):
        addr = frappe.db.get_value(doctype, name, field)
    return addr or _first_linked_address(doctype, name)


@frappe.whitelist()
def party_missing(doctype, name):
    """E-invoice (PINT AE) fields missing on a Customer or Supplier and its address."""
    if doctype not in ("Customer", "Supplier"):
        frappe.throw(_("Only Customer or Supplier"))
    doc = frappe.get_doc(doctype, name)
    doc.check_permission("read")
    missing = []
    if doctype == "Customer":
        from accutx_portal.einvoice.customer_rules import customer_missing

        missing = [f"{label} ({why})" for label, why in customer_missing(doc)]
        if doc.customer_type != "Company" or doc.get("custom_buyer_category") not in ("B2B", "B2G"):
            return missing
    elif not (doc.tax_id or "").strip():
        missing.append(_("Tax ID (TRN)"))
    addr_name = _party_address(doctype, name)
    if not addr_name:
        if doctype == "Supplier":
            missing.append(_("Address (Address Line 1, City, Emirate, Country)"))
        return missing
    addr = frappe.get_doc("Address", addr_name)
    for field, label in (("address_line1", "Address Line 1"), ("city", "City"), ("country", "Country")):
        if not addr.get(field):
            missing.append(_("{0} on address {1}").format(_(label), addr_name))
    if addr.country == "United Arab Emirates" and addr.meta.has_field("emirate") and not addr.get("emirate"):
        missing.append(_("Emirate on address {0}").format(addr_name))
    return missing
