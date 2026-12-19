"""Inbound (purchase) e-invoicing. Ported from accutxerp's tested Server Scripts
"Micro Vista - Fetch Inbound", "Inbound E-Invoice - Create Purchase Invoice" and
"Inbound E-Invoice - Match Purchase Invoice", made per company, with the
Purchase Order link and Purchase Receipt creation the accutxerp buttons had. Suppliers and
items are only matched within the receiving company.
"""

import frappe
from frappe import _
from frappe.utils import add_days, cint, flt, get_datetime, nowdate

from accutx_portal.einvoice import credits
from accutx_portal.einvoice.client import MicroVistaClient, MicroVistaError, enabled_settings

MAX_NEW_PER_RUN = 5  # the sandbox is slow; save a few per run, commit each
COUNT_PAGE_SIZE = 500
COUNT_MAX_PAGES = 40


def fetch_inbound_all():
    for company in enabled_settings():
        frappe.enqueue(
            "accutx_portal.einvoice.inbound.fetch_inbound",
            company=company, queue="long", timeout=900, job_id=f"mv-inbound-{company}", deduplicate=True,
        )


def _supplier_for(company, trn):
    if not trn:
        return None
    return (frappe.db.get_value("Supplier", {"tax_id": trn, "company": company, "disabled": 0}, "name")
            or frappe.db.get_value("Supplier", {"tax_id": trn, "company": ["is", "not set"], "disabled": 0}, "name"))


def _item_for(company, supplier, seller_code, name):
    code = None
    if supplier and seller_code:
        code = frappe.db.get_value("Item Supplier", {"supplier": supplier, "supplier_part_no": seller_code}, "parent")
    if not code and name:
        code = frappe.db.get_value("Item", {"item_name": name, "disabled": 0, "company": company}, "name")
    return code


def sandbox_inbound_count(client, company_trn, since):
    """Inbound e-invoices Micro Vista has received for this TRN since `since`.

    Micro Vista filters fromDate/toDate on the date it received (generated) the invoice.
    The list is per TIN and can hold other TRNs, so only rows whose buyer TRN is the
    company's own are counted, the same rule fetch_inbound uses. pageStart is a page index.
    """
    body = {"tin": client.st.tin, "fromDate": get_datetime(since).strftime("%Y-%m-%dT%H:%M:%S"),
            "toDate": f"{add_days(nowdate(), 1)}T23:59:59", "pageSize": COUNT_PAGE_SIZE}
    ids, seen = set(), 0
    for page in range(COUNT_MAX_PAGES):
        res = client.einvoice("get-purchase-invoice-details", json=dict(body, pageStart=page))
        d = res.get("data") if isinstance(res, dict) else None
        rows = (d.get("paginationData") if isinstance(d, dict) else d) or []
        if not isinstance(rows, list) or not rows:
            break
        for r in rows:
            if isinstance(r, dict) and r.get("invoiceMasterId") and (r.get("buyerTRN") or "").strip() == company_trn:
                ids.add(r["invoiceMasterId"])
        seen += len(rows)
        total = cint(rows[0].get("totalCount")) if isinstance(rows[0], dict) else 0
        if len(rows) < COUNT_PAGE_SIZE or (total and seen >= total):
            break
    return len(ids)


def fetch_inbound(company):
    st = frappe.get_doc("Micro Vista Settings", company)
    client = MicroVistaClient(st)
    company_trn = (frappe.db.get_value("Company", company, "tax_id") or "").strip()
    if not (client.ready and company_trn):
        return
    # Inbound credits are counted from Micro Vista's own list, before saving anything new.
    try:
        credits.refresh(company, client)
        frappe.db.commit()
    except Exception:
        frappe.db.rollback()
        frappe.log_error(f"Micro Vista credit count error ({company})")
    try:
        if not client.token():
            return
        to_date = nowdate()
        from_date = st.inbound_from_date if st.inbound_from_date and str(st.inbound_from_date) > str(add_days(to_date, -30)) else add_days(to_date, -7)
        lst = client.einvoice("get-purchase-invoice-details", json={
            "tin": st.tin, "fromDate": f"{from_date}T00:00:00", "toDate": f"{to_date}T23:59:59",
            "pageStart": 0, "pageSize": 100})
    except MicroVistaError as e:
        frappe.log_error(f"Micro Vista inbound list error ({company})", f"HTTP {e.status_code}\n{e.text}")
        return
    d = lst.get("data") if isinstance(lst, dict) else None
    rows = (d.get("paginationData") if isinstance(d, dict) else d) or []

    created = 0
    for r in rows:
        if created >= MAX_NEW_PER_RUN:
            break
        if not isinstance(r, dict):
            continue
        mid = r.get("invoiceMasterId")
        if not mid or (r.get("buyerTRN") or "").strip() != company_trn:
            continue
        existing = frappe.db.get_value("Inbound E-Invoice", {"mv_invoice_id": mid, "company": company}, ["name", "mv_status"], as_dict=True)
        if existing:
            if r.get("invoiceStatusText") and existing.mv_status != r.get("invoiceStatusText"):
                frappe.db.set_value("Inbound E-Invoice", existing.name, "mv_status", r["invoiceStatusText"], update_modified=False)
                frappe.db.commit()
            continue
        if credits.remaining(company) <= 0:
            break  # no credits left: picked up on a later run once credits are added
        try:
            one = client.einvoice("get-purchase-invoice-details-by-id", params={"invoiceId": mid})
            data = one.get("data") if isinstance(one, dict) else None
            if not isinstance(data, dict):
                continue
            # no credit consumed here: it was counted from Micro Vista's list in credits.refresh()
            _make_inbound(company, r, mid, data).insert(ignore_permissions=True)
            frappe.db.commit()
            created += 1
        except Exception:
            frappe.db.rollback()
            frappe.log_error(f"Micro Vista inbound fetch error {mid} ({company})")
    frappe.db.set_value("Micro Vista Settings", company, "last_inbound_fetch", frappe.utils.now_datetime(), update_modified=False)
    frappe.db.commit()


def _make_inbound(company, r, mid, data):
    inv = data.get("Invoice") or {}
    sel = data.get("Seller") or {}
    det = data.get("InvoiceDetail") or {}
    seller_trn = (sel.get("VATIdentifier") or r.get("sellerTRN") or "").strip()
    supplier = _supplier_for(company, seller_trn)
    is_cn = "credit" in str(inv.get("InvoiceTypeCode") or r.get("invoiceType") or "").lower()
    cur_text = str(inv.get("InvoiceCurrencyCode") or "")
    currency = "AED" if ("dirham" in cur_text.lower() or not cur_text) else cur_text[:3].upper()
    pre = inv.get("PrecedingInvoices") or []
    preceding = (pre[0].get("PrecedingInvoiceReference") or "") if pre and isinstance(pre[0], dict) else ""

    items = []
    for it in data.get("Items") or []:
        iname = it.get("ItemName") or ""
        desc = it.get("ItemDescription")
        items.append({
            "line_no": str(it.get("InvoiceLineIdentifier") or ""),
            "description": (iname + (" - " + desc if desc and desc != iname else ""))[:500],
            "seller_item_code": it.get("ItemSellerIdentifier"),
            "item_code": _item_for(company, supplier, it.get("ItemSellerIdentifier"), iname),
            "qty": abs(flt(it.get("InvoicedQuantity"))),
            "rate": flt(it.get("ItemNetPrice")),
            "net_amount": abs(flt(it.get("InvoiceLineNetAmount"))),
            "vat_rate": flt(it.get("InvoicedItemTaxRate")),
            "vat_amount": abs(flt(it.get("VatLineAmount"))),
            "tax_category": it.get("InvoicedItemTaxCategoryCode"),
            "hs_code": it.get("ItemClassificationIdentifier") or it.get("ServiceAccountingCode"),
            "currency": currency,
        })
    notes = []
    for dd in det.get("InvoiceDetailDocuments") or []:
        if isinstance(dd, dict) and dd.get("ComponentType"):
            amt = dd.get("ChargesOnDocumentLevel") or dd.get("AllowancesOnDocumentLevel") or 0
            reason = dd.get("ChargesReasonCode") or dd.get("AllowanceReasonCode") or ""
            notes.append(f"Document-level {str(dd['ComponentType']).lower()}: {amt} ({reason})")

    return frappe.get_doc({
        "doctype": "Inbound E-Invoice",
        "company": company,
        "invoice_number": inv.get("InvoiceNumber") or r.get("invoiceNumber"),
        "invoice_type": "Credit Note" if is_cn else "Invoice",
        "invoice_date": str(inv.get("InvoiceIssueDate") or "")[:10] or None,
        "status": "New",
        "supplier": supplier,
        "currency": currency,
        "seller_name": sel.get("Name") or r.get("sellerName"),
        "seller_trn": seller_trn,
        "mv_invoice_id": mid,
        "uuid": inv.get("UUID") or r.get("uuid"),
        "mv_status": r.get("invoiceStatusText"),
        "preceding_invoice_number": preceding,
        "credit_note_reason": inv.get("CreditNoteReasonCode"),
        "net_total": abs(flt(det.get("InvoiceTotalAmountWithoutTax") or r.get("totalAmount"))),
        "tax_total": abs(flt(det.get("InvoiceTotalTaxAmount") or r.get("taxAmount"))),
        "grand_total": abs(flt(det.get("InvoiceTotalAmountWithTax"))),
        "remark": "\n".join(notes) or None,
        "raw_json": frappe.as_json(data)[:60000],
        "items": items,
    })


def _vat_account(company):
    acc = frappe.db.get_value("Micro Vista Settings", company, "vat_account")
    if acc:
        return acc, frappe.get_cached_value("Company", company, "cost_center")
    tpl = frappe.db.get_value("Purchase Taxes and Charges Template", {"company": company, "is_default": 1, "disabled": 0}, "name")
    rows = frappe.get_all("Purchase Taxes and Charges", filters={"parenttype": "Purchase Taxes and Charges Template", "parent": tpl},
                          fields=["account_head", "cost_center"]) if tpl else []
    if not rows:
        for tn in frappe.get_all("Purchase Taxes and Charges Template", filters={"company": company, "disabled": 0}, pluck="name"):
            rows = frappe.get_all("Purchase Taxes and Charges", filters={"parenttype": "Purchase Taxes and Charges Template", "parent": tn, "rate": 5},
                                  fields=["account_head", "cost_center"])
            if rows:
                break
    return (rows[0].account_head, rows[0].cost_center) if rows else (None, None)


def _check_purchase_order(src, purchase_order):
    po = frappe.get_doc("Purchase Order", purchase_order)
    po.check_permission("read")
    if po.docstatus != 1:
        frappe.throw(_("Purchase Order {0} must be submitted").format(po.name))
    if po.company != src.company:
        frappe.throw(_("{0} belongs to {1}, the e-invoice to {2}").format(po.name, po.company, src.company))
    if src.supplier and po.supplier != src.supplier:
        frappe.throw(_("{0} is for supplier {1}, the e-invoice is for {2}").format(po.name, po.supplier, src.supplier))
    if po.status in ("Closed", "On Hold"):
        frappe.throw(_("Purchase Order {0} is {1}").format(po.name, po.status))
    return po


def _order_lines(po, done_field):
    """Open qty per Purchase Order line, in order. done_field: received_qty for receipts,
    and the qty already billed (from billed_amt) for invoices."""
    lines = []
    for r in po.items:
        if done_field == "received_qty":
            done = flt(r.received_qty)
        else:
            done = flt(r.billed_amt) / flt(r.rate) if flt(r.rate) else 0
        lines.append({"row": r, "open": max(flt(r.qty) - done, 0)})
    return lines


def _take_order_line(lines, item_code, qty):
    """First Purchase Order line for this item with qty left; falls back to any line for the item."""
    match = next((l for l in lines if l["row"].item_code == item_code and l["open"] > 0), None) \
        or next((l for l in lines if l["row"].item_code == item_code), None)
    if match:
        match["open"] -= flt(qty)
        return match["row"]
    return None


def _uom_from_order(row, it, po_row):
    """Use the order line's UOM (and its conversion factor) unless the e-invoice line names another UOM."""
    if not it.uom or it.uom == po_row.uom:
        row.update({"uom": po_row.uom, "conversion_factor": po_row.conversion_factor})


@frappe.whitelist(methods=["POST"])
def link_purchase_order(name, purchase_order=None):
    """Set (or clear, with no purchase_order) the Purchase Order of an Inbound E-Invoice."""
    src = frappe.get_doc("Inbound E-Invoice", name)
    src.check_permission("write")
    if src.invoice_type == "Credit Note":
        frappe.throw(_("A credit note is not linked to a Purchase Order"))
    if src.purchase_invoice and frappe.db.exists("Purchase Invoice", src.purchase_invoice):
        frappe.throw(_("Already linked to {0}").format(src.purchase_invoice))
    if not purchase_order:
        src.db_set("purchase_order", None)
        return None
    po = _check_purchase_order(src, purchase_order)
    src.purchase_order = po.name
    if not src.supplier:
        src.supplier = po.supplier
    src.save()  # re-runs validate, so the status follows a supplier taken from the order
    src.add_comment("Comment", f"Linked to Purchase Order {po.name}")
    return po.name


@frappe.whitelist(methods=["POST"])
def create_purchase_receipt(name, purchase_order=None):
    """Inbound E-Invoice -> draft Purchase Receipt, lines linked to the Purchase Order if one is set."""
    src = frappe.get_doc("Inbound E-Invoice", name)
    src.check_permission("write")
    if src.invoice_type == "Credit Note":
        frappe.throw(_("Make a Purchase Receipt only from an invoice, not a credit note"))
    if src.purchase_receipt and frappe.db.get_value("Purchase Receipt", src.purchase_receipt, "docstatus") in (0, 1):
        frappe.throw(_("Already linked to Purchase Receipt {0}").format(src.purchase_receipt))
    if src.purchase_invoice and frappe.db.exists("Purchase Invoice", src.purchase_invoice):
        frappe.throw(_("Already linked to {0}").format(src.purchase_invoice))
    if src.status not in ("Ready", "Completed"):
        frappe.throw(_("Set the supplier and map every item first (status must be Ready)."))
    if purchase_order:
        link_purchase_order(name, purchase_order)
        src.reload()
    po = _check_purchase_order(src, src.purchase_order) if src.purchase_order else None
    lines = _order_lines(po, "received_qty") if po else []

    pr = frappe.new_doc("Purchase Receipt")
    pr.update({"supplier": src.supplier, "company": src.company, "currency": src.currency or "AED",
               "supplier_delivery_note": src.invoice_number})
    if po and po.get("set_warehouse"):
        pr.set_warehouse = po.set_warehouse
    for it in src.items:
        row = {"item_code": it.item_code, "qty": flt(it.qty), "rate": it.rate,
               "uom": it.uom or frappe.db.get_value("Item", it.item_code, "stock_uom"), "description": it.description}
        po_row = _take_order_line(lines, it.item_code, it.qty) if po else None
        if po_row:
            row.update({"purchase_order": po.name, "purchase_order_item": po_row.name, "warehouse": po_row.warehouse})
            _uom_from_order(row, it, po_row)
        pr.append("items", row)
    _add_vat(pr, src, 1)
    pr.insert()
    src.db_set("purchase_receipt", pr.name)
    src.add_comment("Comment", f"Purchase Receipt {pr.name} created")
    return pr.name


def _add_vat(doc, src, sign):
    vat_acc, vat_cc = _vat_account(src.company)
    if flt(src.tax_total) and vat_acc:
        doc.append("taxes", {
            "charge_type": "Actual", "account_head": vat_acc, "cost_center": vat_cc,
            "description": "VAT as per supplier e-invoice " + (src.invoice_number or ""),
            "tax_amount": sign * flt(src.tax_total), "category": "Total", "add_deduct_tax": "Add",
        })
    elif flt(src.tax_total):
        frappe.msgprint(_("No VAT account found. Set one in Micro Vista Settings, then add the VAT row manually."), indicator="orange")


@frappe.whitelist(methods=["POST"])
def create_purchase_invoice(name, purchase_order=None):
    """Inbound E-Invoice -> draft Purchase Invoice (or Debit Note for a credit note)."""
    src = frappe.get_doc("Inbound E-Invoice", name)
    src.check_permission("write")
    if src.purchase_invoice and frappe.db.exists("Purchase Invoice", src.purchase_invoice):
        frappe.throw(_("Already linked to {0}").format(src.purchase_invoice))
    if src.status not in ("Ready", "Completed"):
        frappe.throw(_("Set the supplier and map every item first (status must be Ready)."))
    is_cn = src.invoice_type == "Credit Note"
    dup = frappe.db.get_value("Purchase Invoice", {"supplier": src.supplier, "bill_no": src.invoice_number,
                                                     "company": src.company, "docstatus": ["<", 2], "is_return": int(is_cn)}, "name")
    if dup:
        frappe.throw(_("Purchase Invoice {0} already has supplier invoice no {1}. Use Match in the reconciliation report instead.").format(dup, src.invoice_number))
    if purchase_order and not is_cn:
        link_purchase_order(name, purchase_order)
        src.reload()

    # Lines come from the Purchase Receipt when there is one, else from the Purchase Order.
    pr = None
    if not is_cn and src.purchase_receipt:
        pr = frappe.get_doc("Purchase Receipt", src.purchase_receipt)
        if pr.docstatus == 2:
            pr = None
        elif pr.docstatus != 1:
            frappe.throw(_("Submit Purchase Receipt {0} first, then create the Purchase Invoice.").format(pr.name))
    po = _check_purchase_order(src, src.purchase_order) if (not is_cn and not pr and src.purchase_order) else None
    po_lines = _order_lines(po, "billed") if po else []
    pr_lines = [{"row": r, "open": flt(r.qty)} for r in pr.items] if pr else []

    pi = frappe.new_doc("Purchase Invoice")
    pi.update({"supplier": src.supplier, "company": src.company, "currency": src.currency or "AED",
               "bill_no": src.invoice_number, "bill_date": src.invoice_date, "custom_inbound_einvoice": src.name})
    if is_cn:
        pi.is_return = 1
        pi.return_against = src.original_purchase_invoice
    for it in src.items:
        row = {
            "item_code": it.item_code, "qty": (-1 if is_cn else 1) * flt(it.qty), "rate": it.rate,
            "uom": it.uom or frappe.db.get_value("Item", it.item_code, "stock_uom"), "description": it.description,
        }
        if pr:
            pr_row = _take_order_line(pr_lines, it.item_code, it.qty)
            if pr_row:
                row.update({"purchase_receipt": pr.name, "pr_detail": pr_row.name, "uom": pr_row.uom,
                            "conversion_factor": pr_row.conversion_factor, "warehouse": pr_row.warehouse,
                            "purchase_order": pr_row.purchase_order, "po_detail": pr_row.purchase_order_item})
        elif po:
            po_row = _take_order_line(po_lines, it.item_code, it.qty)
            if po_row:
                row.update({"purchase_order": po.name, "po_detail": po_row.name})
                _uom_from_order(row, it, po_row)
        pi.append("items", row)
    _add_vat(pi, src, -1 if is_cn else 1)
    pi.insert()
    src.db_set({"purchase_invoice": pi.name, "status": "Completed"})
    return pi.name


@frappe.whitelist(methods=["POST"])
def match_purchase_invoice(name, purchase_invoice=None, action="match"):
    """Link or unlink an Inbound E-Invoice and an existing Purchase Invoice (reconciliation report)."""
    src = frappe.get_doc("Inbound E-Invoice", name)
    src.check_permission("write")

    if action == "unmatch":
        old = src.purchase_invoice
        for other in frappe.get_all("Purchase Invoice", filters={"custom_inbound_einvoice": src.name}, pluck="name"):
            frappe.db.set_value("Purchase Invoice", other, "custom_inbound_einvoice", None, update_modified=False)
        ok = (src.supplier and len(src.items) > 0 and all(i.item_code for i in src.items)
              and (src.invoice_type != "Credit Note" or src.original_purchase_invoice))
        src.db_set({"purchase_invoice": None, "status": "Ready" if ok else "Needs Review"})
        src.add_comment("Comment", f"Unmatched from Purchase Invoice {old or '-'} in the reconciliation report")
        return "unmatched"

    if not purchase_invoice:
        frappe.throw(_("Purchase Invoice is required"))
    pi_doc = frappe.get_doc("Purchase Invoice", purchase_invoice)
    pi_doc.check_permission("read")
    pi = pi_doc
    if pi.docstatus == 2:
        frappe.throw(_("{0} is cancelled").format(pi.name))
    if pi.company != src.company:
        frappe.throw(_("{0} belongs to {1}, the e-invoice to {2}").format(pi.name, pi.company, src.company))
    if src.supplier and pi.supplier != src.supplier:
        frappe.throw(_("{0} is for supplier {1}, the e-invoice is for {2}").format(pi.name, pi.supplier, src.supplier))
    if bool(pi.is_return) != (src.invoice_type == "Credit Note"):
        frappe.throw(_("A credit note must be matched to a return (debit note), and an invoice to a normal Purchase Invoice"))
    if pi.custom_inbound_einvoice and pi.custom_inbound_einvoice != src.name:
        frappe.throw(_("{0} is already matched to {1}. Unmatch it first.").format(pi.name, pi.custom_inbound_einvoice))
    if src.purchase_invoice and src.purchase_invoice != pi.name and frappe.db.exists("Purchase Invoice", src.purchase_invoice):
        frappe.throw(_("{0} is already matched to {1}. Unmatch it first.").format(src.name, src.purchase_invoice))
    frappe.db.set_value("Purchase Invoice", pi.name, "custom_inbound_einvoice", src.name, update_modified=False)
    values = {"purchase_invoice": pi.name, "status": "Completed"}
    if not src.supplier:
        values["supplier"] = pi.supplier
    src.db_set(values)
    src.add_comment("Comment", f"Matched to Purchase Invoice {pi.name} in the reconciliation report")
    sign = -1 if pi.is_return else 1
    return {"purchase_invoice": pi.name, "total_diff": flt(src.grand_total, 2) - flt(flt(pi.grand_total) * sign, 2)}
