"""Sales Invoice -> Micro Vista (PINT AE) request body.

Ported from accutxerp's tested "Micro Vista - Send and Poll" Server Script
(sandbox invoices ACC-SINV-2026-00037 to 00040). Field names follow Micro
Vista's API definition (InvoiceRequestModel).
"""

import frappe
from frappe.utils import flt

EMIRATE_CODES = {
    "abu dhabi": "AUH", "dubai": "DXB", "sharjah": "SHJ", "ajman": "AJM",
    "umm al quwain": "UAQ", "ras al khaimah": "RAK", "fujairah": "FUJ",
}


def _emirate(addr):
    if not addr:
        return None
    return EMIRATE_CODES.get((addr.get("emirate") or addr.state or addr.city or "").strip().lower())


def _address(name):
    return frappe.get_doc("Address", name) if name else None


def _first_linked_address(link_doctype, link_name):
    rows = frappe.get_all(
        "Dynamic Link",
        filters={"link_doctype": link_doctype, "link_name": link_name, "parenttype": "Address"},
        fields=["parent"], limit=1,
    )
    return rows[0].parent if rows else None


def _country(addr):
    if not addr:
        return "AE"
    return (frappe.db.get_value("Country", addr.country, "code") or "ae").upper()


def _unit_code(uom):
    if not uom or not frappe.get_meta("UOM").has_field("custom_mv_unit_code"):
        return None
    return (frappe.db.get_value("UOM", uom, "custom_mv_unit_code") or "").strip().upper() or None


CUSTOMER_EINVOICE_FIELDS = (
    "custom_buyer_category", "custom_uae_vat_registered", "custom_peppol_registered", "custom_trn",
    "custom_peppol_tin", "custom_legal_registration_id", "custom_legal_registration_type",
    "custom_licence_issuing_authority", "custom_passport_issuing_country",
)


def _customer_einvoice(customer):
    meta = frappe.get_meta("Customer")
    fields = ["tax_id", "customer_type"] + [f for f in CUSTOMER_EINVOICE_FIELDS if meta.has_field(f)]
    return frappe.db.get_value("Customer", customer, fields, as_dict=True) or {}


ITEM_TYPE_CODES = {"Goods": "G", "Services": "S", "Both": "B"}


def _item_codes(it):
    """(item type G/S/B, item classification code, service accounting code) for an invoice line.

    The line's own fields (fetched from the Item) win; then the Item master; items not yet
    classified fall back to the old rule (stock item = Goods) and the Customs Tariff Number.
    """
    meta = frappe.get_meta("Item")
    fields = ["is_stock_item", "customs_tariff_number"] + [
        f for f in ("custom_einvoice_item_type", "custom_item_classification_code", "custom_service_accounting_code")
        if meta.has_field(f)]
    iv = frappe.db.get_value("Item", it.item_code, fields, as_dict=True) or {}
    label = it.get("custom_einvoice_item_type") or iv.get("custom_einvoice_item_type")
    hs = (it.get("custom_item_classification_code") or iv.get("custom_item_classification_code")
          or iv.get("customs_tariff_number") or "").strip()
    sac = (it.get("custom_service_accounting_code") or iv.get("custom_service_accounting_code") or "").strip()
    if label in ITEM_TYPE_CODES:
        return ITEM_TYPE_CODES[label], hs or None, sac or None
    itype = "G" if iv.get("is_stock_item") else "S"
    return itype, hs or None, (sac or (hs if itype == "S" else "")) or None


def vat_zero_category(si):
    """VAT category of a 0% line that is not flagged zero-rated or exempt on the item.

    The "UAE VAT Zero" and "UAE VAT Exempted" templates both charge 0%, so the
    VAT row's account or description says which one it is: Z or E. A 0% VAT row
    that names neither, or no VAT row at all, is O (Not subject to VAT).
    """
    for t in si.taxes or []:
        if t.charge_type != "On Net Total" or flt(t.rate):
            continue
        text = " ".join(str(t.get(f) or "") for f in ("account_head", "description")).lower()
        if "exempt" in text:
            return "E"
        if "zero" in text:
            return "Z"
    return "O"


def build_sales_invoice(si, st):
    sign = -1 if si.is_return else 1  # noqa: F841  (amounts are sent as absolute values)
    caddr = _address(si.company_address or _first_linked_address("Company", si.company))
    baddr = _address(
        si.customer_address
        or frappe.db.get_value("Customer", si.customer, "customer_primary_address")
        or _first_linked_address("Customer", si.customer)
    )
    cust = _customer_einvoice(si.customer)
    if cust.get("custom_uae_vat_registered"):
        # Classified customer (E-Invoicing tab): Tax ID does not replace TRN.
        buyer_trn = (cust.get("custom_trn") or "").strip() if cust.get("custom_uae_vat_registered") == "Yes" else ""
    else:
        buyer_trn = (si.tax_id or cust.get("tax_id") or "").strip()
    if cust.get("custom_peppol_registered"):
        buyer_tin = (cust.get("custom_peppol_tin") or "").strip() if cust.get("custom_peppol_registered") == "Yes" else ""
    else:
        buyer_tin = buyer_trn[:10] if len(buyer_trn) >= 10 else ""
    seller_trn = (si.company_tax_id or frappe.db.get_value("Company", si.company, "tax_id") or "").strip()

    inv_rate = sum(flt(t.rate) for t in si.taxes if t.charge_type == "On Net Total")
    zero_cat = vat_zero_category(si)

    items = []
    taxable = {"S": 0.0, "Z": 0.0, "E": 0.0, "O": 0.0}
    taxamt = {"S": 0.0, "Z": 0.0, "E": 0.0, "O": 0.0}
    for it in si.items:
        rate = it.get("tax_rate") or inv_rate
        cat = "E" if it.get("is_exempt") else ("Z" if it.get("is_zero_rated") else ("S" if rate else zero_cat))
        if cat != "S":
            rate = 0
        net = abs(flt(it.net_amount))
        vat = abs(flt(it.get("tax_amount"))) or round(net * flt(rate) / 100.0, 2)
        taxable[cat] += net
        taxamt[cat] += vat
        itype, hs, sac = _item_codes(it)
        gross = abs(flt(it.price_list_rate or it.rate))
        items.append({
            "invoiceLineIdentifier": str(it.idx),
            "itemType": itype,
            "itemClassificationIdentifier": hs if (hs and itype in ("G", "B")) else None,
            "itemClassificationSchemeIdentifier": (st.item_classification_type or "HS") if (hs and itype in ("G", "B")) else None,
            "serviceAccountingCode": sac if (sac and itype in ("S", "B")) else None,
            "itemSellerIdentifier": it.item_code,
            "itemName": it.item_name,
            "itemDescription": (it.description or it.item_name or "")[:500],
            "itemPriceBaseQuantity": 1,
            "itemGrossPrice": gross,
            "itemPriceDiscount": abs(gross - flt(it.net_rate)) if it.price_list_rate else 0,
            "itemNetPrice": abs(flt(it.net_rate)),
            "invoicedQuantity": abs(flt(it.qty)),
            "invoicedQuantityUnitOfMeasureCode": _unit_code(it.uom) or st.unit_code or "H87",
            "invoiceLineNetAmount": net,
            "invoicedItemTaxCategoryCode": cat,
            # PINT AE / EN 16931 BR-O-05: a 'Not subject to VAT' (O) line must not carry a VAT rate.
            "invoicedItemTaxRate": None if cat == "O" else rate,
            "vatLineAmount": vat,
            "invoiceLineAmountInAED": abs(flt(it.base_net_amount)),
            "vatLineAmountInAED": round(vat * flt(si.conversion_rate or 1), 2),
            "taxScheme": "VAT",
        })

    banks = frappe.get_all(
        "Bank Account", filters={"company": si.company, "is_company_account": 1},
        fields=["iban", "bank_account_no", "account_name", "bank"], order_by="is_default desc", limit=1,
    )
    payment = {
        "paymentMeansTypeCode": (si.get("custom_mv_payment_means") or "").split(" ")[0] or st.payment_means_code or "30",
        "paymentDueDate": (str(si.due_date) + "T00:00:00") if si.due_date else None,
    }
    if banks and (banks[0].iban or banks[0].bank_account_no):
        payment["paymentAccountIdentifier"] = banks[0].iban or banks[0].bank_account_no
        payment["paymentAccountName"] = banks[0].account_name or banks[0].bank

    grand = abs(flt(si.grand_total))
    return {
        "invoice": {
            "invoiceNumber": si.name,
            "invoiceIssueDate": str(si.posting_date) + "T00:00:00",
            "invoiceIssueTime": ("0" + str(si.posting_time).split(".")[0])[-8:],
            "invoiceTypeCode": (st.credit_note_type_code or "381") if si.is_return else (st.invoice_type_code or "380"),
            "invoiceTransactionTypeCode": si.get("custom_mv_transaction_type") or st.transaction_type_code or "00000000",
            "invoiceCurrencyCode": si.currency,
            "currencyExchangeRate": si.conversion_rate or 1,
            "taxAccountingCurrency": "AED",
            "invoiceNote": (si.remarks or "")[:500] if si.remarks and si.remarks != "No Remarks" else None,
            "precedingInvoices": [{
                "precedingInvoiceReference": si.return_against,
                "precedingInvoiceIssueDate": str(frappe.db.get_value("Sales Invoice", si.return_against, "posting_date")) + "T00:00:00",
            }] if si.is_return and si.return_against else [],
        },
        "seller": {
            "name": si.company,
            "vatIdentifier": seller_trn,
            "tin": st.tin,
            "legalRegistrationIdentifier": st.legal_registration_no,
            "legalRegistrationIdentifierType": st.legal_registration_type,
            "authorityName": st.seller_authority_name,
            "passportIssuingCountryCode": (st.passport_issuing_country or "").strip().upper() or None,
            "electronicAddress": st.tin,
            "electronicaddressScheme": st.electronic_address_scheme or "0235",
            "addressLine1": caddr.address_line1 if caddr else None,
            "addressLine2": caddr.address_line2 if caddr else None,
            "city": caddr.city if caddr else None,
            "postCode": caddr.pincode if caddr else None,
            "countryCode": _country(caddr),
            "uaeStateCodes": _emirate(caddr),
            "emailId": caddr.email_id if caddr else None,
            "contactNumber": caddr.phone if caddr else None,
        },
        "buyer": {
            "buyerName": si.customer_name,
            "buyerCode": si.customer,
            "vatIdentifier": buyer_trn or None,
            "tin": buyer_tin or None,
            "electronicAddress": buyer_tin or None,
            "electronicAddressSchemeIdentifier": (st.electronic_address_scheme or "0235") if buyer_tin else None,
            "legalRegistrationIdentifier": cust.get("custom_legal_registration_id") or None,
            "legalRegistrationIdentifierType": cust.get("custom_legal_registration_type") or None,
            "authorityName": cust.get("custom_licence_issuing_authority") or None,
            "passportIssuingCountryCode": (frappe.db.get_value("Country", cust.get("custom_passport_issuing_country"), "code") or "").upper() or None
            if cust.get("custom_passport_issuing_country") else None,
            "addressLine1": baddr.address_line1 if baddr else None,
            "addressLine2": baddr.address_line2 if baddr else None,
            "city": baddr.city if baddr else None,
            "postCode": baddr.pincode if baddr else None,
            "countryCode": _country(baddr),
            "uaeStateCodes": _emirate(baddr),
            "emailID": baddr.email_id if baddr else None,
            "contactNo": baddr.phone if baddr else None,
        },
        "invoiceDetail": {
            "sumOfInvoiceLineNetAmount": round(sum(x["invoiceLineNetAmount"] for x in items), 2),
            "invoiceTotalAmountWithoutTax": abs(flt(si.net_total)),
            "suMofDocumentLevelcharges": 0,
            "suMofDocumentLevelallowances": 0,
            "invoiceTotalTaxAmount": abs(flt(si.total_taxes_and_charges)),
            "invoiceTotalAmountWithTax": grand,
            "invoiceTotalAmountWithVAT": grand,
            "paidAmount": abs(flt(si.paid_amount)),
            "roundingAmount": flt(si.rounding_adjustment),
            "amountDueForPayment": abs(flt(si.rounded_total or si.grand_total)) - abs(flt(si.paid_amount)),
            "invoiceTotalTaxAmountInTaxAccountingCurrency": abs(flt(si.base_total_taxes_and_charges)),
            "taxableStandardRate": round(taxable["S"], 2), "taxAmountStandardRate": round(taxamt["S"], 2),
            "taxableZeroRated": round(taxable["Z"], 2), "taxAmountZeroRated": 0,
            "taxableExempt": round(taxable["E"], 2), "taxAmountExempt": 0,
            "taxableNotSubject": round(taxable["O"], 2), "taxAmountNotSubject": 0,
            "taxCategoryCodeStandardRate": "S" if taxable["S"] else None,
            "taxCategoryRateStandardRate": inv_rate if taxable["S"] else None,
            "taxCategoryCodeZeroRated": "Z" if taxable["Z"] else None,
            "taxCategoryCodeExempted": "E" if taxable["E"] else None,
            "taxCategoryCodeNotSubjectToVAT": "O" if taxable["O"] else None,
            "taxInclusivePricing": "false",
        },
        "payment": payment,
        "items": items,
    }
