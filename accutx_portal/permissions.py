import frappe


def _user_company():
    return frappe.defaults.get_user_default("Company") or frappe.db.get_value(
        "User Permission",
        {"user": frappe.session.user, "allow": "Company", "is_default": 1},
        "for_value",
    )


def set_company_from_user(doc, method=None):
    """Tie new Customer/Supplier/Item/Address/Contact records to the user's Company."""
    if frappe.session.user in ("Administrator", "Guest"):
        return
    # Frappe may already have filled `company` from the user's defaults.
    company = doc.get("company") or _user_company()
    if not company:
        return
    doc.company = company

    if doc.doctype == "Item":
        # Without this, ERPNext copies the site's global default company
        # (and its warehouse) into Item Defaults. Keep only this company.
        rows = [r for r in (doc.get("item_defaults") or []) if r.company == company]
        doc.set("item_defaults", rows or [{"company": company, "default_warehouse": None}])


PORTAL_ROLES = {"Portal Sales User", "Portal Purchase User", "Portal Signup User"}


def _is_portal_user(user):
    roles = set(frappe.get_roles(user))
    return bool(roles & PORTAL_ROLES) and "System Manager" not in roles


def user_query_conditions(user=None):
    """Portal users must not list other customers' logins."""
    user = user or frappe.session.user
    if not _is_portal_user(user):
        return ""
    return f"`tabUser`.name = {frappe.db.escape(user)}"


def user_has_permission(doc, ptype=None, user=None):
    user = user or frappe.session.user
    if _is_portal_user(user) and doc.name != user:
        return False
    return None
