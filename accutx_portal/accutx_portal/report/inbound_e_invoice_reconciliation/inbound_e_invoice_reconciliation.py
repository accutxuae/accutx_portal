"""Inbound E-Invoice Reconciliation. Ported from accutxerp's tested Script Report
(15 Dec 2026). Uses frappe.get_list so each portal user only sees their own company.
"""

import frappe
from frappe.utils import flt


def execute(filters=None):
    f = filters or {}
    company = f.get("company")
    tol = flt(f.get("tolerance")) if f.get("tolerance") not in (None, "") else 0.05
    show_pi_only = f.get("show_pi_without_einvoice")
    want_status = f.get("recon_status")


    def diff(a, b):
        d = frappe.utils.flt(a, 2) - frappe.utils.flt(b, 2)
        if d < 0:
            return -d
        return d


    def norm(s):
        return (s or "").strip().upper()


    # 1. Inbound e-invoices in the period
    iconds = {}
    if company:
        iconds["company"] = company
    if f.get("from_date") and f.get("to_date"):
        iconds["invoice_date"] = ["between", [f.get("from_date"), f.get("to_date")]]
    if f.get("supplier"):
        iconds["supplier"] = f.get("supplier")
    if not f.get("include_ignored"):
        iconds["status"] = ["!=", "Ignored"]

    inbound = frappe.get_list("Inbound E-Invoice", filters=iconds,
        fields=["name", "invoice_number", "invoice_type", "invoice_date", "status", "supplier", "seller_name",
                "seller_trn", "company", "currency", "purchase_invoice", "net_total", "tax_total", "grand_total"],
        order_by="invoice_date desc, name desc")

    inb_names = [i.name for i in inbound]
    inv_nos = list(dict.fromkeys([i.invoice_number for i in inbound if i.invoice_number]).keys())
    linked_pi = list(dict.fromkeys([i.purchase_invoice for i in inbound if i.purchase_invoice]).keys())

    # line totals, used when the e-invoice header totals are empty
    lines = {}
    if inb_names:
        # parents above are already permission-filtered, so reading their child rows directly is safe
        for it in frappe.get_all("Inbound E-Invoice Item", filters={"parent": ["in", inb_names], "parenttype": "Inbound E-Invoice"},
                fields=["parent", "net_amount", "vat_amount"]):
            t = lines.get(it.parent)
            if not t:
                t = {"net": 0, "vat": 0}
                lines[it.parent] = t
            t["net"] = t["net"] + flt(it.net_amount)
            t["vat"] = t["vat"] + flt(it.vat_amount)

    # 2. Candidate Purchase Invoices (not cancelled)
    pi_fields = ["name", "supplier", "bill_no", "bill_date", "posting_date", "docstatus", "status", "tax_id",
                 "net_total", "total_taxes_and_charges", "grand_total", "is_return", "custom_inbound_einvoice", "company"]
    pis = {}


    def add_pis(pis, extra, company, pi_fields):
        c = {"docstatus": ["<", 2]}
        if company:
            c["company"] = company
        for k in extra:
            c[k] = extra[k]
        for p in frappe.get_list("Purchase Invoice", filters=c, fields=pi_fields):
            pis[p.name] = p


    if inb_names:
        add_pis(pis, {"custom_inbound_einvoice": ["in", inb_names]}, company, pi_fields)
    if inv_nos:
        add_pis(pis, {"bill_no": ["in", inv_nos]}, company, pi_fields)
    if linked_pi:
        add_pis(pis, {"name": ["in", linked_pi]}, company, pi_fields)

    by_link = {}
    by_bill = {}
    for p in pis.values():
        if p.custom_inbound_einvoice:
            by_link.setdefault(p.custom_inbound_einvoice, []).append(p.name)
        if p.bill_no:
            by_bill.setdefault(norm(p.bill_no), []).append(p.name)

    # duplicates: same seller TRN + invoice number fetched more than once
    seen = {}
    for i in inbound:
        k = norm(i.seller_trn) + "||" + norm(i.invoice_number)
        seen[k] = seen.get(k, 0) + 1

    used_pi = {}
    rows = []
    for i in inbound:
        issues = []
        lt = lines.get(i.name) or {"net": 0, "vat": 0}
        if not flt(i.net_total) and not flt(i.tax_total) and not flt(i.grand_total) and (lt["net"] or lt["vat"]):
            i.net_total = lt["net"]
            i.tax_total = lt["vat"]
            i.grand_total = lt["net"] + lt["vat"]
            issues.append("E-invoice header totals empty, used line totals")
        elif (lt["net"] or lt["vat"]) and (diff(i.net_total, lt["net"]) > tol or diff(i.tax_total, lt["vat"]) > tol):
            issues.append("E-invoice header and lines differ")
        is_cn = i.invoice_type == "Credit Note"
        cands = []
        for n in by_link.get(i.name, []):
            if n not in cands:
                cands.append(n)
        if i.purchase_invoice and i.purchase_invoice in pis and i.purchase_invoice not in cands:
            cands.append(i.purchase_invoice)
        saved_link = 1 if cands else 0
        if not cands and i.invoice_number:
            for n in by_bill.get(norm(i.invoice_number), []):
                p = pis[n]
                if i.supplier and p.supplier == i.supplier:
                    cands.append(n)
                elif (not i.supplier) and i.seller_trn and norm(p.tax_id) == norm(i.seller_trn):
                    cands.append(n)
            if cands:
                issues.append("Matched by bill no, not linked")
        # prefer a return for credit notes, and submitted over draft
        same_type = []
        for n in cands:
            if bool(pis[n].is_return) == bool(is_cn):
                same_type.append(n)
        if same_type:
            cands = same_type
        sub = []
        drafts = []
        for n in cands:
            if pis[n].docstatus == 1:
                sub.append(n)
            else:
                drafts.append(n)
        cands = sub + drafts
        if len(cands) > 1:
            issues.append(str(len(cands)) + " purchase invoices found")

        p = pis.get(cands[0]) if cands else None
        sign = -1 if (p and p.is_return) else 1
        pnet = flt(p.net_total) * sign if p else 0
        ptax = flt(p.total_taxes_and_charges) * sign if p else 0
        pgt = flt(p.grand_total) * sign if p else 0

        if seen.get(norm(i.seller_trn) + "||" + norm(i.invoice_number), 0) > 1:
            issues.append("Duplicate e-invoice")
        if not i.supplier:
            issues.append("Supplier not mapped")

        if not p:
            status = "Missing in ERPNext"
        else:
            used_pi[p.name] = 1
            if p.tax_id and i.seller_trn and norm(p.tax_id) != norm(i.seller_trn):
                issues.append("TRN differs")
            if p.bill_no and i.invoice_number and norm(p.bill_no) != norm(i.invoice_number):
                issues.append("Bill no differs")
            if p.bill_date and i.invoice_date and str(p.bill_date) != str(i.invoice_date):
                issues.append("Bill date differs")
            if p.supplier and i.supplier and p.supplier != i.supplier:
                issues.append("Supplier differs")
            mism = []
            if diff(i.net_total, pnet) > tol:
                mism.append("net")
            if diff(i.tax_total, ptax) > tol:
                mism.append("VAT")
            if diff(i.grand_total, pgt) > tol:
                mism.append("total")
            if mism:
                status = "Amount Mismatch"
                issues.append("Differs: " + ", ".join(mism))
            elif p.docstatus == 0:
                status = "Draft Purchase Invoice"
            else:
                status = "Matched"

        rows.append({
            "recon_status": status,
            "inbound_einvoice": i.name,
            "invoice_type": i.invoice_type,
            "invoice_number": i.invoice_number,
            "invoice_date": i.invoice_date,
            "seller_trn": i.seller_trn,
            "supplier": i.supplier or i.seller_name,
            "inbound_status": i.status,
            "purchase_invoice": p.name if p else None,
            "pi_status": ("Draft" if p.docstatus == 0 else p.status) if p else None,
            "bill_no": p.bill_no if p else None,
            "posting_date": p.posting_date if p else None,
            "einv_net": flt(i.net_total),
            "pi_net": pnet,
            "net_diff": flt(i.net_total, 2) - flt(pnet, 2),
            "einv_vat": flt(i.tax_total),
            "pi_vat": ptax,
            "vat_diff": flt(i.tax_total, 2) - flt(ptax, 2),
            "einv_total": flt(i.grand_total),
            "pi_total": pgt,
            "total_diff": flt(i.grand_total, 2) - flt(pgt, 2),
            "issues": "; ".join(issues),
            "is_linked": saved_link,
            "action": "Unmatch" if saved_link else "Match",
        })

    # 3. Purchase Invoices in the period with no inbound e-invoice
    if show_pi_only:
        c = {"docstatus": ["<", 2]}
        if company:
            c["company"] = company
        if f.get("from_date") and f.get("to_date"):
            c["posting_date"] = ["between", [f.get("from_date"), f.get("to_date")]]
        if f.get("supplier"):
            c["supplier"] = f.get("supplier")
        for p in frappe.get_list("Purchase Invoice", filters=c, fields=pi_fields, order_by="posting_date desc"):
            if p.name in used_pi:
                continue
            if p.custom_inbound_einvoice and p.custom_inbound_einvoice in inb_names:
                continue
            sign = -1 if p.is_return else 1
            issues = []
            if p.custom_inbound_einvoice:
                issues.append("Linked e-invoice " + p.custom_inbound_einvoice + " is outside the filters")
            rows.append({
                "recon_status": "No E-Invoice Received",
                "purchase_invoice": p.name,
                "pi_status": "Draft" if p.docstatus == 0 else p.status,
                "supplier": p.supplier,
                "seller_trn": p.tax_id,
                "bill_no": p.bill_no,
                "posting_date": p.posting_date,
                "pi_net": flt(p.net_total) * sign,
                "pi_vat": flt(p.total_taxes_and_charges) * sign,
                "pi_total": flt(p.grand_total) * sign,
                "net_diff": -flt(p.net_total) * sign,
                "vat_diff": -flt(p.total_taxes_and_charges) * sign,
                "total_diff": -flt(p.grand_total) * sign,
                "issues": "; ".join(issues),
                "is_linked": 0,
                "action": "Match",
            })

    if want_status:
        keep = []
        for r in rows:
            if r.get("recon_status") == want_status:
                keep.append(r)
        rows = keep

    columns = [
        {"label": "Reconciliation Status", "fieldname": "recon_status", "fieldtype": "Data", "width": 170},
        {"label": "Action", "fieldname": "action", "fieldtype": "Data", "width": 90},
        {"label": "Inbound E-Invoice", "fieldname": "inbound_einvoice", "fieldtype": "Link", "options": "Inbound E-Invoice", "width": 120},
        {"label": "Type", "fieldname": "invoice_type", "fieldtype": "Data", "width": 85},
        {"label": "Supplier Invoice No", "fieldname": "invoice_number", "fieldtype": "Data", "width": 150},
        {"label": "E-Invoice Date", "fieldname": "invoice_date", "fieldtype": "Date", "width": 100},
        {"label": "Seller TRN", "fieldname": "seller_trn", "fieldtype": "Data", "width": 130},
        {"label": "Supplier", "fieldname": "supplier", "fieldtype": "Data", "width": 140},
        {"label": "Inbound Status", "fieldname": "inbound_status", "fieldtype": "Data", "width": 100},
        {"label": "Purchase Invoice", "fieldname": "purchase_invoice", "fieldtype": "Link", "options": "Purchase Invoice", "width": 160},
        {"label": "PI Status", "fieldname": "pi_status", "fieldtype": "Data", "width": 90},
        {"label": "PI Bill No", "fieldname": "bill_no", "fieldtype": "Data", "width": 120},
        {"label": "PI Posting Date", "fieldname": "posting_date", "fieldtype": "Date", "width": 100},
        {"label": "E-Invoice Net", "fieldname": "einv_net", "fieldtype": "Currency", "width": 110},
        {"label": "PI Net", "fieldname": "pi_net", "fieldtype": "Currency", "width": 110},
        {"label": "Net Diff", "fieldname": "net_diff", "fieldtype": "Currency", "width": 100},
        {"label": "E-Invoice VAT", "fieldname": "einv_vat", "fieldtype": "Currency", "width": 105},
        {"label": "PI Taxes", "fieldname": "pi_vat", "fieldtype": "Currency", "width": 100},
        {"label": "VAT Diff", "fieldname": "vat_diff", "fieldtype": "Currency", "width": 95},
        {"label": "E-Invoice Total", "fieldname": "einv_total", "fieldtype": "Currency", "width": 115},
        {"label": "PI Total", "fieldname": "pi_total", "fieldtype": "Currency", "width": 110},
        {"label": "Total Diff", "fieldname": "total_diff", "fieldtype": "Currency", "width": 100},
        {"label": "Issues", "fieldname": "issues", "fieldtype": "Data", "width": 280},
    ]

    counts = {}
    for r in rows:
        counts[r["recon_status"]] = counts.get(r["recon_status"], 0) + 1
    colors = {"Matched": "Green", "Draft Purchase Invoice": "Blue", "Amount Mismatch": "Red",
              "Missing in ERPNext": "Orange", "No E-Invoice Received": "Grey"}
    summary = []
    for s in ["Matched", "Draft Purchase Invoice", "Amount Mismatch", "Missing in ERPNext", "No E-Invoice Received"]:
        summary.append({"label": s, "value": counts.get(s, 0), "indicator": colors[s], "datatype": "Int"})

    return columns, rows, None, None, summary
