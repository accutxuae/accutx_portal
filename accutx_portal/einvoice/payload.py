"""Build Micro Vista (PINT AE) request bodies from ERPNext documents.

Request field names follow Micro Vista's API definition (InvoiceRequestModel).
Codes marked ASSUMPTION were accepted by the sandbox on accutxerp but are not
confirmed by Micro Vista.
"""

import frappe
from frappe import _
from frappe.utils import flt, get_datetime, getdate

# ASSUMPTION: emirate codes
EMIRATE_CODES = {
    "abu dhabi": "AUH", "dubai": "DXB", "sharjah": "SHJ", "ajman": "AJM",
    "umm al quwain": "UAQ", "ras al khaimah": "RAK", "fujairah": "FUJ",
}


class MissingData(frappe.ValidationError):
    pass


def emirate_code(*candidates):
    for c in candidates:
        code = EMIRATE_CODES.get((c or "").strip().lower())
        if code:
            return code
        if (c or "").strip().upper() in EMIRATE_CODES.values():
            return c.strip().upper()
    return None


def tin_from_trn(trn):
    """UAE TIN = first 10 digits of the 15-digit TRN (used in the Peppol ID). ASSUMPTION."""
    trn = "".join(ch for ch in (trn or "") if ch.isdigit())
    return trn[:10] if len(trn) == 15 else None


def _address(name):
    return frappe.get_doc("Address", name) if name else None


def company_address(company):
    name = frappe.db.get_value(
        "Dynamic Link",
        {"link_doctype": "Company", "link_name": company, "parenttype": "Address"},
        "parent",
        order_by="creation asc",
    )
    return _address(name)


def customer_address(si):
    if si.customer_address:
        return _address(si.customer_address)
    rows = frappe.get_all(
        "Dynamic Link",
        filters={"link_doctype": "Customer", "link_name": si.customer, "parenttype": "Address"},
        pluck="parent",
    )
    if not rows:
        return None
    primary = frappe.get_all("Address", {"name": ["in", rows], "is_primary_address": 1}, pluck="name", limit=1)
    return _address(primary[0] if primary else rows[0])


def default_iban(company):
    return frappe.db.get_value(
        "Bank Account", {"company": company, "is_company_account": 1, "is_default": 1, "disabled": 0}, "iban"
    ) or frappe.db.get_value("Bank Account", {"company": company, "is_company_account": 1, "disabled": 0}, "iban")


def tax_category(rate):
    # ASSUMPTION: S = standard 5%, Z = zero-rated; exempt (E) / out of scope (O)
    # are taken from the item flags when ERPNext's UAE regional fields are used.
    return "S" if flt(rate) > 0 else "Z"


def build_sales_invoice(si, settings):
    """Return (body, problems). problems lists missing master data in plain words."""
    problems = []
    company = frappe.get_doc("Company", si.company)
    s_addr = company_address(si.company)
    b_addr = customer_address(si)
    customer = frappe.get_doc("Customer", si.customer)
    iban = default_iban(si.company)

    seller_trn = (company.tax_id or "").strip()
    if not (len(seller_trn) == 15 and seller_trn.isdigit()):
        problems.append(_("Company Tax ID must be the 15-digit TRN"))
    if not s_addr or not (s_addr.address_line1 and s_addr.city):
        problems.append(_("Company address needs Address Line 1 and City"))
    if not (settings.legal_registration_type and settings.legal_registration_no):
        problems.append(_("Micro Vista Settings needs Legal Registration Type and No."))
    if not iban:
        problems.append(_("Company needs a default company Bank Account with IBAN"))
    buyer_trn = (customer.tax_id or "").strip()
    if not buyer_trn:
        problems.append(_("Customer {0} needs a Tax ID (TRN)").format(si.customer))
    if not b_addr or not (b_addr.address_line1 and b_addr.city):
        problems.append(_("Customer address needs Address Line 1 and City"))

    is_return = bool(si.is_return)
    sign = -1 if is_return else 1
    issued = get_datetime(f"{si.posting_date} {si.posting_time or '00:00:00'}")

    items, lines_net, lines_vat = [], 0.0, 0.0
    item_tax = _item_tax_amounts(si)
    for idx, row in enumerate(si.items, start=1):
        net = sign * flt(row.net_amount, 2)
        vat = sign * flt(item_tax.get(row.name, {}).get("amount"), 2)
        rate = flt(item_tax.get(row.name, {}).get("rate"))
        is_goods = frappe.db.get_value("Item", row.item_code, "is_stock_item")
        hs = frappe.db.get_value("Item", row.item_code, "customs_tariff_number") if is_goods else None
        if is_goods and not (hs and hs.isdigit()):
            problems.append(_("Item {0} is goods and needs a numeric Customs Tariff Number (HS code)").format(row.item_code))
        items.append({
            "invoiceLineIdentifier": str(idx),
            "itemType": "Goods" if is_goods else "Services",
            "itemClassificationSchemeIdentifier": settings.item_classification_type if hs else None,
            "itemClassificationIdentifier": hs,
            "itemName": row.item_name,
            "itemDescription": row.description and frappe.utils.strip_html(row.description)[:500],
            "itemSellerIdentifier": row.item_code,
            "itemPriceBaseQuantity": 1,
            "itemGrossPrice": flt(row.price_list_rate or row.rate, 2),
            "itemPriceDiscount": flt(row.discount_amount, 2),
            "itemNetPrice": flt(row.net_rate, 2),
            "invoicedQuantity": abs(flt(row.qty)),
            "invoicedQuantityUnitOfMeasureCode": settings.unit_code,
            "invoiceLineNetAmount": abs(net),
            "invoicedItemTaxCategoryCode": tax_category(rate),
            "invoicedItemTaxRate": rate,
            "vatLineAmount": abs(vat),
            "invoiceLineAmountInAED": abs(net),
            "vatLineAmountInAED": abs(vat),
            "taxScheme": "VAT",
        })
        lines_net += abs(net)
        lines_vat += abs(vat)

    total_vat = abs(flt(si.total_taxes_and_charges, 2))
    grand = abs(flt(si.grand_total, 2))
    std_net = sum(i["invoiceLineNetAmount"] for i in items if i["invoicedItemTaxCategoryCode"] == "S")
    zero_net = sum(i["invoiceLineNetAmount"] for i in items if i["invoicedItemTaxCategoryCode"] == "Z")

    body = {
        "invoice": {
            "invoiceNumber": si.name,
            "invoiceIssueDate": issued.strftime("%Y-%m-%dT00:00:00"),
            "invoiceIssueTime": issued.strftime("%H:%M:%S"),
            "invoiceTypeCode": settings.credit_note_type_code if is_return else settings.invoice_type_code,
            "invoiceTransactionTypeCode": settings.transaction_type_code,
            "invoiceCurrencyCode": si.currency,
            "currencyExchangeRate": flt(si.conversion_rate) if si.currency != "AED" else None,
            "taxAccountingCurrency": "AED",
            "precedingInvoices": [{
                "precedingInvoiceReference": si.return_against,
                "precedingInvoiceIssueDate": str(getdate(frappe.db.get_value("Sales Invoice", si.return_against, "posting_date"))) + "T00:00:00",
            }] if is_return and si.return_against else None,
        },
        "seller": {
            "name": company.company_name,
            "legalRegistrationIdentifier": settings.legal_registration_no,
            "legalRegistrationIdentifierType": settings.legal_registration_type,
            "passportIssuingCountryCode": settings.passport_issuing_country if settings.legal_registration_type == "Passport" else None,
            "vatIdentifier": seller_trn,
            "tin": settings.tin,
            "electronicaddressScheme": settings.electronic_address_scheme,
            "electronicAddress": tin_from_trn(seller_trn),
            "addressLine1": s_addr and s_addr.address_line1,
            "addressLine2": s_addr and s_addr.address_line2,
            "city": s_addr and s_addr.city,
            "postCode": s_addr and s_addr.pincode,
            "countryCode": "AE",
            "uaeStateCodes": s_addr and emirate_code(s_addr.get("emirate"), s_addr.state, s_addr.city),
            "emailId": s_addr and s_addr.email_id,
            "contactNumber": s_addr and s_addr.phone,
        },
        "buyer": {
            "buyerName": customer.customer_name,
            "buyerCode": customer.name,
            "vatIdentifier": buyer_trn,
            "tin": tin_from_trn(buyer_trn),
            "electronicAddress": tin_from_trn(buyer_trn),
            "electronicAddressSchemeIdentifier": settings.electronic_address_scheme,
            "addressLine1": b_addr and b_addr.address_line1,
            "addressLine2": b_addr and b_addr.address_line2,
            "city": b_addr and b_addr.city,
            "postCode": b_addr and b_addr.pincode,
            "countryCode": "AE",
            "uaeStateCodes": b_addr and emirate_code(b_addr.get("emirate"), b_addr.state, b_addr.city),
            "emailID": b_addr and b_addr.email_id,
            "contactNo": b_addr and b_addr.phone,
        },
        "invoiceDetail": {
            "sumOfInvoiceLineNetAmount": flt(lines_net, 2),
            "invoiceTotalAmountWithoutTax": abs(flt(si.net_total, 2)),
            "suMofDocumentLevelcharges": 0,
            "suMofDocumentLevelallowances": 0,
            "invoiceTotalTaxAmount": total_vat,
            "invoiceTotalAmountWithTax": grand,
            "invoiceTotalAmountWithVAT": grand,
            "invoiceTotalTaxAmountInTaxAccountingCurrency": abs(flt(si.base_total_taxes_and_charges, 2)),
            "paidAmount": 0,
            "roundingAmount": abs(flt(si.rounding_adjustment, 2)),
            "amountDueForPayment": abs(flt(si.rounded_total or si.grand_total, 2)),
            "taxableStandardRate": flt(std_net, 2),
            "taxAmountStandardRate": total_vat if std_net else 0,
            "taxableZeroRated": flt(zero_net, 2),
            "taxAmountZeroRated": 0,
            "taxCategoryCodeStandardRate": "S" if std_net else None,
            "taxCategoryRateStandardRate": 5 if std_net else None,
            "taxCategoryCodeZeroRated": "Z" if zero_net else None,
            "taxCategoryRateZeroRated": 0 if zero_net else None,
        },
        "payment": {
            "paymentMeansTypeCode": "30",  # bank transfer
            "paymentAccountIdentifier": iban,
            "paymentDueDate": (str(si.due_date) + "T00:00:00") if si.due_date else None,
        },
        "items": items,
        "additionalDocumentDetails": {"purchaseOrderReference": si.po_no} if si.po_no else None,
    }
    return body, problems


def _item_tax_amounts(si):
    """Map Sales Invoice Item row name -> {rate, amount} using ERPNext's item_wise_tax_detail."""
    import json

    out = {}
    by_code = {}
    for tax in si.taxes:
        try:
            detail = json.loads(tax.item_wise_tax_detail or "{}")
        except ValueError:
            continue
        for code, val in detail.items():
            rate, amount = (val + [0, 0])[:2] if isinstance(val, list) else (0, val)
            agg = by_code.setdefault(code, {"rate": 0.0, "amount": 0.0})
            agg["rate"] += flt(rate)
            agg["amount"] += flt(amount)
    # item_wise_tax_detail is keyed by item_code (amounts summed across rows): split by net share.
    totals = {}
    for row in si.items:
        totals[row.item_code] = totals.get(row.item_code, 0) + flt(row.net_amount)
    for row in si.items:
        agg = by_code.get(row.item_code)
        if not agg:
            out[row.name] = {"rate": 0, "amount": 0}
            continue
        share = flt(row.net_amount) / totals[row.item_code] if totals[row.item_code] else 0
        out[row.name] = {"rate": agg["rate"], "amount": agg["amount"] * share}
    return out
