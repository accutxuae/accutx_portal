"""Idempotent setup, run after install and after every migrate."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.permissions import add_permission, update_permission_property

ROLE_SALES = "Portal Sales User"
ROLE_PURCHASE = "Portal Purchase User"
ROLE_SIGNUP = "Portal Signup User"

MODULE_PROFILE = "Accutx Portal Only"
PROFILE_SALES_ONLY = "Portal - Sales Invoice Only"
PROFILE_BOTH = "Portal - Sales and Purchase"

# doctype -> rights ("full" = read/write/create/submit/cancel/print/email/report/export)
SALES_DOCTYPES = {
    "Sales Invoice": "full",
    "Customer": "edit",
    "Item": "edit",
    "Micro Vista Settings": "edit",
}
PURCHASE_DOCTYPES = {
    "Purchase Invoice": "full",
    "Supplier": "edit",
}
# Masters the invoice forms link to; read-only so dropdowns work.
SUPPORT_READ = [
    "Company", "Address", "Contact", "Account", "Cost Center", "Currency",
    "Price List", "UOM", "Item Group", "Customer Group", "Supplier Group",
    "Territory", "Warehouse", "Sales Taxes and Charges Template",
    "Purchase Taxes and Charges Template", "Item Tax Template",
    "Mode of Payment", "Payment Terms Template", "Fiscal Year", "Brand",
    "Country", "Tax Category",
]

FULL = ["read", "write", "create", "submit", "cancel", "print", "email", "report", "export"]
EDIT = ["read", "write", "create", "print", "email", "report", "export"]


def after_install():
    make_custom_fields()
    make_roles()
    make_permissions()
    make_role_profiles()
    make_module_profile()
    # Records with an empty Company field must NOT be visible to restricted users.
    frappe.db.set_single_value("System Settings", "apply_strict_user_permissions", 1)
    frappe.db.commit()


def make_custom_fields():
    company_link = {
        "fieldname": "company",
        "label": "Company",
        "fieldtype": "Link",
        "options": "Company",
        "in_standard_filter": 1,
        "search_index": 1,
    }
    create_custom_fields(
        {
            "Company": [
                {"fieldname": "peppol_id", "label": "Peppol ID", "fieldtype": "Data",
                 "insert_after": "tax_id", "unique": 1},
                {"fieldname": "tin", "label": "TIN", "fieldtype": "Data",
                 "insert_after": "peppol_id"},
            ],
            "Customer": [dict(company_link, insert_after="customer_group")],
            "Supplier": [dict(company_link, insert_after="supplier_group")],
            "Item": [dict(company_link, insert_after="item_group")],
            # Address/Contact link to parties through a child table, so they
            # need their own Company field to be isolated per customer.
            "Address": [dict(company_link, insert_after="address_type")],
            "Contact": [dict(company_link, insert_after="company_name")],
        },
        update=True,
    )


def make_roles():
    for role, desk in ((ROLE_SALES, 1), (ROLE_PURCHASE, 1), (ROLE_SIGNUP, 0)):
        if not frappe.db.exists("Role", role):
            frappe.get_doc({"doctype": "Role", "role_name": role, "desk_access": desk}).insert(
                ignore_permissions=True
            )


def _grant(doctype, role, rights):
    if not frappe.db.exists("DocType", doctype):
        return
    add_permission(doctype, role, 0)
    for ptype in rights:
        update_permission_property(doctype, role, 0, ptype, 1, validate=False)


def make_permissions():
    for role, doctypes in ((ROLE_SALES, SALES_DOCTYPES), (ROLE_PURCHASE, PURCHASE_DOCTYPES)):
        for dt, level in doctypes.items():
            _grant(dt, role, FULL if level == "full" else EDIT)
        for dt in SUPPORT_READ:
            _grant(dt, role, ["read"])


def make_role_profiles():
    profiles = {
        PROFILE_SALES_ONLY: [ROLE_SALES],
        PROFILE_BOTH: [ROLE_SALES, ROLE_PURCHASE],
    }
    for name, roles in profiles.items():
        if frappe.db.exists("Role Profile", name):
            doc = frappe.get_doc("Role Profile", name)
            if sorted(r.role for r in doc.roles) == sorted(roles):
                # Saving a Role Profile queues a job that updates every user on
                # it and locks the document; don't do that on every migrate.
                continue
        else:
            doc = frappe.new_doc("Role Profile")
            doc.role_profile = name
        doc.set("roles", [{"role": r} for r in roles])
        doc.save(ignore_permissions=True)


def make_module_profile():
    """Hide every desk module except Accutx Portal from portal users' sidebar."""
    blocked = sorted(m for m in frappe.get_all("Module Def", pluck="name") if m != "Accutx Portal")
    if frappe.db.exists("Module Profile", MODULE_PROFILE):
        doc = frappe.get_doc("Module Profile", MODULE_PROFILE)
        if sorted(r.module for r in doc.block_modules) == blocked:
            return  # saving queues a locked job that updates every user on it
    else:
        doc = frappe.new_doc("Module Profile")
        doc.module_profile_name = MODULE_PROFILE
    doc.set("block_modules", [{"module": m} for m in blocked])
    doc.save(ignore_permissions=True)
