import re

import frappe
from frappe import _

from accutx_portal.setup.install import (
    MODULE_PROFILE,
    PROFILE_BOTH,
    PROFILE_SALES_ONLY,
    ROLE_SIGNUP,
)

WORKSPACE = "Accutx Portal"


def _pending_signup(user):
    name = frappe.db.get_value("Portal Signup", {"user": user, "status": "Pending"}, "name")
    if not name:
        frappe.throw(_("No pending signup found for your account."), frappe.PermissionError)
    return frappe.get_doc("Portal Signup", name)


def _make_abbr(company_name):
    words = re.findall(r"[A-Za-z0-9]+", company_name)
    base = "".join(w[0] for w in words).upper()[:5] or "CO"
    abbr, n = base, 1
    while frappe.db.exists("Company", {"abbr": abbr}):
        n += 1
        abbr = f"{base}{n}"
    return abbr


@frappe.whitelist(methods=["POST"])
def create_company(company_name, address_line1, city, emirate, trn, peppol_id, tin=None, address_line2=None):
    """Steps 2-3: create the customer's Company and turn their login into a restricted desk user."""
    user = frappe.session.user
    if user == "Guest" or ROLE_SIGNUP not in frappe.get_roles(user):
        frappe.throw(_("Not permitted"), frappe.PermissionError)
    signup = _pending_signup(user)

    company_name = (company_name or "").strip()
    if not company_name:
        frappe.throw(_("Company Name is required"))
    if frappe.db.exists("Company", company_name):
        frappe.throw(_("A company with this name already exists."))
    if not re.fullmatch(r"\d{15}", (trn or "").strip()):
        frappe.throw(_("TRN must be 15 digits."))
    if frappe.db.exists("Company", {"peppol_id": peppol_id}):
        frappe.throw(_("This Peppol ID is already registered."))

    company = frappe.get_doc(
        {
            "doctype": "Company",
            "company_name": company_name,
            "abbr": _make_abbr(company_name),
            "country": "United Arab Emirates",
            "default_currency": "AED",
            "tax_id": trn.strip(),
            "peppol_id": peppol_id.strip(),
            "tin": (tin or "").strip(),
            "create_chart_of_accounts_based_on": "Standard Template",
            "chart_of_accounts": "Standard",
        }
    ).insert(ignore_permissions=True)

    frappe.get_doc(
        {
            "doctype": "Address",
            "address_title": company.name,
            "address_type": "Billing",
            "address_line1": address_line1,
            "address_line2": address_line2,
            "city": city,
            "emirate": emirate,
            "country": "United Arab Emirates",
            "is_your_company_address": 1,
            "company": company.name,
            "links": [{"link_doctype": "Company", "link_name": company.name}],
        }
    ).insert(ignore_permissions=True)

    # Only this company, everywhere a Company link exists.
    frappe.get_doc(
        {
            "doctype": "User Permission",
            "user": user,
            "allow": "Company",
            "for_value": company.name,
            "apply_to_all_doctypes": 1,
            "is_default": 1,
        }
    ).insert(ignore_permissions=True)

    frappe.get_doc({"doctype": "Micro Vista Settings", "company": company.name}).insert(
        ignore_permissions=True
    )

    profile = PROFILE_BOTH if signup.e_invoice_scope == "Sales and Purchase" else PROFILE_SALES_ONLY
    u = frappe.get_doc("User", user)
    u.user_type = "System User"
    u.role_profile_name = profile
    u.module_profile = MODULE_PROFILE
    u.set("roles", [])
    u.append_roles(*[r.role for r in frappe.get_doc("Role Profile", profile).roles])
    if u.meta.has_field("default_workspace") and frappe.db.exists("Workspace", WORKSPACE):
        u.default_workspace = WORKSPACE
    u.flags.ignore_permissions = True
    u.save()

    signup.db_set({"status": "Completed", "company": company.name})
    frappe.db.commit()
    # Changing user_type makes Frappe log the user out of every session
    # (User.on_update -> clear_sessions). Start a fresh session so the
    # redirect to the workspace doesn't land on the login page.
    frappe.local.login_manager.login_as(user)

    # ERPNext's UAE regional setup posts admin alerts on every new company;
    # they mean nothing to the customer.
    frappe.clear_messages()
    return {"company": company.name, "redirect_to": "/app/accutx-portal"}
