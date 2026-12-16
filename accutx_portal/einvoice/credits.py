"""E-invoice credits, kept per company on Micro Vista Settings.

Every sales e-invoice accepted by Micro Vista (generate-invoice, not validate-only)
and every inbound e-invoice saved here uses one credit. When no credits are left,
sending and inbound fetching pause; they resume on their own once credits are added.
"""

import frappe
from frappe.utils import cint

DT = "Micro Vista Settings"


def remaining(company):
    row = frappe.db.get_value(DT, company, ["einvoice_credits", "credits_used"], as_dict=True)
    if not row:
        return 0
    return cint(row.einvoice_credits) - cint(row.credits_used)


def consume(company, n=1):
    # single UPDATE so two jobs can't lose an increment
    frappe.db.sql(
        "update `tabMicro Vista Settings` set credits_used = ifnull(credits_used, 0) + %s where name = %s",
        (cint(n), company),
    )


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
    return {"company": company, "total": total, "used": used, "remaining": total - used}


def _user_company():
    rows = frappe.get_all(
        "User Permission",
        filters={"user": frappe.session.user, "allow": "Company"},
        fields=["for_value"], order_by="is_default desc", limit=1,
    )
    return rows[0].for_value if rows else None
