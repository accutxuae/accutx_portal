"""E-invoice credits, kept per company on Micro Vista Settings.

Credits used = Sales Invoices + Inbound Invoices:
- Sales: every sales e-invoice or credit note generated in Micro Vista (generate-invoice,
  not validate-only). Counted from the Sales Invoices that hold a Micro Vista invoice id.
- Inbound: every inbound e-invoice Micro Vista (the ASP) has received for the company's
  TRN since "Count Credits From". Counted from Micro Vista's own purchase invoice list,
  not from the Inbound E-Invoices saved here, so invoices not fetched yet count too.

The inbound count is refreshed by the inbound job every 10 minutes. When no credits are
left, sending and inbound fetching pause; they resume on their own once credits are added.
"""

import frappe
from frappe.utils import cint, get_datetime, now_datetime

DT = "Micro Vista Settings"


def remaining(company):
    row = frappe.db.get_value(DT, company, ["einvoice_credits", "credits_used"], as_dict=True)
    if not row:
        return 0
    return cint(row.einvoice_credits) - cint(row.credits_used)


def consume(company, n=1):
    """One sales e-invoice generated. A single UPDATE so two jobs can't lose an increment."""
    frappe.db.sql(
        """update `tabMicro Vista Settings`
        set credits_used = ifnull(credits_used, 0) + %(n)s,
            sales_credits_used = ifnull(sales_credits_used, 0) + %(n)s
        where name = %(company)s""",
        {"n": cint(n), "company": company},
    )


def sales_count(company):
    return frappe.db.count("Sales Invoice", {
        "company": company, "docstatus": ["!=", 0], "custom_mv_invoice_id": ["is", "set"],
    })


def count_from(company):
    row = frappe.db.get_value(DT, company, ["credits_count_from", "creation"], as_dict=True)
    return get_datetime(row.credits_count_from or row.creation) if row else None


def refresh(company, client=None):
    """Recount both kinds. The inbound count needs a ready Micro Vista client; without one,
    or when Micro Vista doesn't answer, the last inbound count is kept."""
    from accutx_portal.einvoice.client import MicroVistaError
    from accutx_portal.einvoice.inbound import sandbox_inbound_count

    values = {"sales_credits_used": sales_count(company)}
    inbound = None
    trn = (frappe.db.get_value("Company", company, "tax_id") or "").strip()
    if client is not None and client.ready and trn:
        try:
            inbound = sandbox_inbound_count(client, trn, count_from(company))
        except MicroVistaError as e:
            frappe.log_error(f"Micro Vista inbound count error ({company})", f"HTTP {e.status_code}\n{e.text}")
    if inbound is not None:
        values.update(inbound_credits_used=inbound, inbound_count_synced=now_datetime())
    else:
        inbound = cint(frappe.db.get_value(DT, company, "inbound_credits_used"))
    values["credits_used"] = values["sales_credits_used"] + inbound
    frappe.db.set_value(DT, company, values, update_modified=False)
    return values


@frappe.whitelist()
def get_credits(company=None):
    """Credit balance for the portal banner. Only returns a company the user may read."""
    company = company or frappe.defaults.get_user_default("Company") or _user_company()
    if not company or not frappe.db.exists(DT, company):
        return None
    doc = frappe.get_doc(DT, company)
    if not doc.has_permission("read"):
        return None
    total = cint(doc.einvoice_credits)
    used = cint(doc.credits_used)
    return {
        "company": company, "total": total, "used": used, "remaining": total - used,
        "sales": cint(doc.sales_credits_used), "inbound": cint(doc.inbound_credits_used),
        "inbound_checked": doc.inbound_count_synced,
    }


@frappe.whitelist(methods=["POST"])
def recount(company):
    """Recount now (System Manager), instead of waiting for the next inbound run."""
    frappe.only_for("System Manager")
    from accutx_portal.einvoice.client import MicroVistaClient

    st = frappe.get_doc(DT, company)
    return refresh(company, MicroVistaClient(st))


def _user_company():
    rows = frappe.get_all(
        "User Permission",
        filters={"user": frappe.session.user, "allow": "Company"},
        fields=["for_value"], order_by="is_default desc", limit=1,
    )
    return rows[0].for_value if rows else None
