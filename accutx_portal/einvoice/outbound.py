"""Outbound (sales) e-invoicing. Ported from accutxerp's tested Server Scripts:
"Micro Vista - Queue Sales Invoice", "Micro Vista - Send and Poll" and
"Micro Vista - Resubmit", made per company.
"""

import frappe
from frappe import _

from accutx_portal.einvoice import credits
from accutx_portal.einvoice.client import MicroVistaClient, MicroVistaError, enabled_settings
from accutx_portal.einvoice.mandatory import invoice_missing
from accutx_portal.einvoice.payload import build_sales_invoice


def _settings_for(company):
    if not company or not frappe.db.exists("Micro Vista Settings", company):
        return None
    return frappe.get_doc("Micro Vista Settings", company)


# --- Sales Invoice on_submit -------------------------------------------------
def queue_sales_invoice(doc, method=None):
    if frappe.db.get_value("Micro Vista Settings", doc.company, "enabled"):
        doc.db_set("custom_mv_einvoice_status", "Pending", update_modified=False)
        doc.db_set("custom_mv_remark", "Queued for Micro Vista", update_modified=False)


# --- scheduler: every minute ---------------------------------------------------
def send_and_poll_all():
    for company in enabled_settings():
        frappe.enqueue(
            "accutx_portal.einvoice.outbound.send_and_poll",
            company=company, queue="short", job_id=f"mv-send-{company}", deduplicate=True,
        )


def send_and_poll(company):
    st = _settings_for(company)
    if not st or not st.enabled:
        return
    client = MicroVistaClient(st)
    if not client.ready:
        return
    validate_only = st.validate_only

    to_send = frappe.get_all(
        "Sales Invoice",
        filters={"docstatus": 1, "company": company, "custom_mv_einvoice_status": "Pending",
                 "custom_mv_invoice_id": ["is", "not set"]},
        fields=["name", "custom_mv_remark"], order_by="creation asc", limit=20,
    )
    if validate_only:
        to_send = [r for r in to_send if not (r.custom_mv_remark or "").startswith(("Validated OK", "Validation failed"))]
    to_poll = [] if validate_only else frappe.get_all(
        "Sales Invoice",
        filters={"docstatus": 1, "company": company, "custom_mv_einvoice_status": "Pending",
                 "custom_mv_invoice_id": ["is", "set"]},
        fields=["name", "custom_mv_invoice_id", "posting_date"], limit=50,
    )
    if not (to_send or to_poll):
        return

    try:
        client.token()
    except MicroVistaError as e:
        frappe.log_error(f"Micro Vista token error ({company})", f"HTTP {e.status_code}\n{e.text}")
        return

    for row in to_send:
        if not validate_only and credits.remaining(company) <= 0:
            _set(row.name, {"custom_mv_remark": "Waiting: no e-invoice credits left. It will be sent once credits are added."})
            frappe.db.commit()
            continue
        _send_one(client, st, row.name)
        frappe.db.commit()
    for row in to_poll:
        _poll_one(client, st, row)
        frappe.db.commit()


def _set(name, values):
    frappe.db.set_value("Sales Invoice", name, values, update_modified=False)


def _error_lines(res):
    lines = []
    if isinstance(res, dict) and isinstance(res.get("data"), list):
        for e in res["data"]:
            if isinstance(e, dict):
                lines.append(f"- [{str(e.get('errorId') or '')[:40]}] {e.get('errorText') or e}")
            else:
                lines.append(f"- {e}")
    return lines


def _send_one(client, st, name):
    si = frappe.get_doc("Sales Invoice", name)
    validate_only = st.validate_only
    try:
        body = build_sales_invoice(si, st)
    except Exception:
        _set(name, {"custom_mv_remark": "Could not build the e-invoice: " + frappe.get_traceback()[-1500:]})
        frappe.log_error(f"Micro Vista payload error {name}")
        return
    missing = invoice_missing(si, body)
    if missing:
        # Not sent, so no credit is used. Fix the fields, then press Resubmit.
        _set(name, {"custom_mv_einvoice_status": "Failed",
                    "custom_mv_remark": ("Not sent. Mandatory e-invoice fields missing:\n" + "\n".join(missing))[:8000]})
        return
    try:
        res = client.einvoice("validate-invoice" if validate_only else "generate-invoice", json=body)
    except MicroVistaError as e:
        prefix = "HTTP "
        values = {}
        if 400 <= e.status_code < 500 and e.status_code not in (401, 403):
            if validate_only:
                prefix = "Validation failed: HTTP "
            else:
                values["custom_mv_einvoice_status"] = "Failed"
        values["custom_mv_remark"] = f"{prefix}{e.status_code}: {e.text}"
        _set(name, values)
        frappe.log_error(f"Micro Vista send error {name}", f"HTTP {e.status_code}\n{e.text}")
        return
    except Exception:
        _set(name, {"custom_mv_remark": "Could not build the e-invoice: " + frappe.get_traceback()[-1500:]})
        frappe.log_error(f"Micro Vista payload error {name}")
        return

    raw = str(res)[:4000]
    if validate_only:
        low = raw.lower()
        ok = not ("fail" in low or "error" in low or "required" in low)
        text = "\n".join(_error_lines(res)) or raw
        _set(name, {"custom_mv_remark": (("Validated OK: " + raw) if ok else ("Validation failed:\n" + text))[:8000]})
    elif isinstance(res, dict) and (res.get("success") is False or res.get("statusCode") == 3
                                    or "fail" in str(res.get("message") or "").lower()):
        text = "\n".join(_error_lines(res)) or raw
        _set(name, {"custom_mv_einvoice_status": "Failed", "custom_mv_remark": ("Rejected by Micro Vista:\n" + text)[:8000]})
    else:
        inv_id = None
        if isinstance(res, dict) and isinstance(res.get("data"), str) and len(res["data"]) > 8:
            inv_id = res["data"]
        cands = [res, res.get("data"), res.get("result"), res.get("Data")] if isinstance(res, dict) else [res]
        for c in cands:
            if isinstance(c, dict) and not inv_id:
                for k in ("invoiceId", "InvoiceId", "uuid", "UUID", "invoiceUUID", "id", "Id"):
                    if c.get(k):
                        inv_id = str(c[k])
                        break
        _set(name, {"custom_mv_invoice_id": inv_id or si.name, "custom_mv_remark": "Sent: " + raw})
        credits.consume(si.company)


def _poll_one(client, st, row):
    try:
        inv_ref = row.custom_mv_invoice_id
        if inv_ref == row.name:
            # Invoice ID not captured at send time: look it up in Micro Vista's sent list.
            pdate = str(row.posting_date)
            det = client.einvoice("get-invoice-details", json={
                "tin": st.tin, "fromDate": pdate + "T00:00:00", "toDate": pdate + "T23:59:59",
                "pageStart": 0, "pageSize": 100})
            rows = []
            if isinstance(det, dict):
                d = det.get("data")
                if isinstance(d, list):
                    rows = d
                elif isinstance(d, dict):
                    rows = next((v for v in d.values() if isinstance(v, list)), [])
            for r in rows:
                if isinstance(r, dict) and row.name in [str(v) for v in r.values()]:
                    for k in ("uuid", "UUID", "invoiceUUID", "invoiceUuid", "invoiceId", "InvoiceId", "invoiceMasterId", "id", "Id"):
                        if r.get(k) and str(r[k]) != row.name:
                            inv_ref = str(r[k])
                            break
            if inv_ref != row.name:
                _set(row.name, {"custom_mv_invoice_id": inv_ref})

        res = client.einvoice("get-invoice-status", params={"invoiceId": inv_ref})
        raw = str(res)[:4000]
        if isinstance(res, dict) and res.get("success") is False:
            _set(row.name, {"custom_mv_remark": "Sent. Waiting for status: " + raw})
            return
        sdata = res.get("data") if isinstance(res, dict) else None
        if isinstance(sdata, dict) and sdata.get("uuid"):
            _set(row.name, {"custom_mv_uuid": sdata["uuid"]})
        body = str(sdata.get("invoicestatus") or "").lower() if isinstance(sdata, dict) else str(sdata).lower()
        if isinstance(sdata, dict) and sdata.get("invoicestatuscode") == 200:
            body += " delivered"
        new_status = None
        if any(w in body for w in ("clear", "generated", "accepted", "delivered", "success")):
            new_status = "Generated"
        if any(w in body for w in ("reject", "fail", "invalid")):
            new_status = "Failed"
        if not new_status:
            _set(row.name, {"custom_mv_remark": "Status: " + raw})
            return
        short = (sdata.get("invoicestatus") or "") if isinstance(sdata, dict) else ""
        values = {"custom_mv_einvoice_status": new_status, "custom_mv_remark": short or ("Status: " + raw)}
        if new_status == "Generated":
            values["custom_mv_generated_on"] = frappe.utils.now_datetime()
        _set(row.name, values)
        if new_status == "Failed":
            try:
                er = client.einvoice("get-invoice-errors", params={"invoiceId": inv_ref})
                lines = _error_lines(er)
                _set(row.name, {"custom_mv_remark": ("Failed in Micro Vista:\n" + "\n".join(lines)) if lines else ("Errors: " + str(er))[:8000]})
            except MicroVistaError:
                pass
    except MicroVistaError as e:
        frappe.log_error(f"Micro Vista status error {row.name}", f"HTTP {e.status_code}\n{e.text}")


# --- Resubmit button --------------------------------------------------------
@frappe.whitelist(methods=["POST"])
def resubmit(name):
    si = frappe.get_doc("Sales Invoice", name)
    si.check_permission("write")
    if si.docstatus != 1:
        frappe.throw(_("Only submitted invoices can be sent to Micro Vista"))
    if si.custom_mv_einvoice_status == "Generated":
        frappe.throw(_("This invoice is already generated in Micro Vista. Issue a credit note instead."))
    if not frappe.db.get_value("Micro Vista Settings", si.company, "enabled"):
        frappe.throw(_("Micro Vista is not enabled for {0}").format(si.company))
    _set(name, {
        "custom_mv_einvoice_status": "Pending", "custom_mv_uuid": None, "custom_mv_invoice_id": None,
        "custom_mv_remark": f"Queued for Micro Vista (resubmitted by {frappe.session.user})",
    })
    return "queued"
