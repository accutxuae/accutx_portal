"""Idempotent setup, run after install and after every migrate."""

import frappe
from frappe.custom.doctype.custom_field.custom_field import create_custom_fields
from frappe.permissions import add_permission, update_permission_property
from accutx_portal.einvoice import credits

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
    # own company's invoice numbering (Document Naming Settings is site-wide, so not that)
    "Sales Invoice Series": "edit",
}
PURCHASE_DOCTYPES = {
    "Purchase Invoice": "full",
    # Inbound e-invoices link to a Purchase Order and can make a Purchase Receipt.
    "Purchase Order": "full",
    "Purchase Receipt": "full",
    "Supplier": "edit",
    "Inbound E-Invoice": "edit",
}
# Masters the invoice forms link to; read-only so dropdowns work.
SUPPORT_READ = [
    "Company", "Address", "Contact", "Account", "Cost Center", "Currency",
    "Price List", "UOM", "Item Group", "Customer Group", "Supplier Group",
    "Territory", "Warehouse", "Sales Taxes and Charges Template",
    "Purchase Taxes and Charges Template", "Item Tax Template",
    "Mode of Payment", "Payment Terms Template", "Fiscal Year", "Brand",
    "Country", "Tax Category",
    # The Purchase Invoice form reads Buying Settings (maintain_same_rate) on every refresh;
    # without read access portal users get "No permission for Buying Settings".
    "Buying Settings",
    # The Purchase Receipt form reads Stock Settings the same way.
    "Stock Settings",
]

FULL = ["read", "write", "create", "submit", "cancel", "print", "email", "report", "export"]
EDIT = ["read", "write", "create", "print", "email", "report", "export"]


def after_install():
    make_custom_fields()
    make_einvoice_mandatory()
    make_roles()
    make_permissions()
    make_role_profiles()
    make_module_profile()
    backfill_credits()
    # Records with an empty Company field must NOT be visible to restricted users.
    frappe.db.set_single_value("System Settings", "apply_strict_user_permissions", 1)
    frappe.db.commit()


_mv = {"read_only": 1, "no_copy": 1, "allow_on_submit": 1, "print_hide": 1}
MV_SALES_INVOICE_FIELDS = [
    dict(_mv, fieldname="custom_mv_section", label="E-Invoice", fieldtype="Section Break",
         insert_after="company_tax_id", collapsible=1),
    dict(_mv, fieldname="custom_mv_einvoice_status", label="E-Invoice Status", fieldtype="Select",
         options="\nPending\nGenerated\nFailed\nCancelled", insert_after="custom_mv_section",
         in_standard_filter=1, in_list_view=1),
    dict(_mv, fieldname="custom_mv_uuid", label="Peppol UUID", fieldtype="Data", insert_after="custom_mv_einvoice_status"),
    dict(_mv, fieldname="custom_mv_invoice_id", label="Micro Vista Invoice ID", fieldtype="Data", insert_after="custom_mv_uuid"),
    dict(_mv, fieldname="custom_mv_col", fieldtype="Column Break", insert_after="custom_mv_invoice_id"),
    dict(_mv, fieldname="custom_mv_generated_on", label="Generated On", fieldtype="Datetime", insert_after="custom_mv_col"),
    # PINT AE field 5: eight 1/0 flags (free zone, deemed supply, margin scheme, summary invoice,
    # continuous supply, disclosed agent billing, e-commerce, exports). Blank = Micro Vista Settings.
    dict(_mv, fieldname="custom_mv_transaction_type", label="Transaction Type", fieldtype="Data", length=8,
         insert_after="custom_mv_generated_on", read_only=0, allow_on_submit=0,
         description="8 digits of 1/0, e.g. 00000000. Blank uses the code in Micro Vista Settings."),
    # PINT AE field 9 (UNCL 4461). Blank = Micro Vista Settings.
    dict(_mv, fieldname="custom_mv_payment_means", label="Payment Means", fieldtype="Select",
         options="\n10 - In cash\n20 - Cheque\n30 - Credit transfer\n31 - Debit transfer"
                 "\n42 - Payment to bank account\n48 - Bank card\n49 - Direct debit",
         insert_after="custom_mv_transaction_type", read_only=0, allow_on_submit=0,
         description="Blank uses the code in Micro Vista Settings."),
    # Micro Vista's raw answers are long: keep them on their own tab, after More Info.
    dict(_mv, fieldname="custom_uae_compliance_tab", label="UAE Compliance", fieldtype="Tab Break",
         insert_after="remarks"),
    dict(_mv, fieldname="custom_mv_remark", label="Remark", fieldtype="Small Text",
         insert_after="custom_uae_compliance_tab"),
]


ITEM_EINVOICE_FIELDS = [
    {"fieldname": "custom_einvoice_item_type", "label": "E-Invoice Item Type", "fieldtype": "Select",
     "options": "\nGoods\nServices\nBoth", "reqd": 1, "allow_in_quick_entry": 1, "insert_after": "company", "in_standard_filter": 1,
     "description": "PINT AE item type (BTAE-13)"},
    {"fieldname": "custom_item_classification_code", "label": "Item Classification Code (HS)", "fieldtype": "Data",
     "insert_after": "custom_einvoice_item_type", "allow_in_quick_entry": 1,
     "depends_on": "eval:['Goods','Both'].includes(doc.custom_einvoice_item_type)",
     "mandatory_depends_on": "eval:['Goods','Both'].includes(doc.custom_einvoice_item_type)",
     "description": "Commodity / HS code, required for Goods and Both"},
    {"fieldname": "custom_service_accounting_code", "label": "Service Accounting Code", "fieldtype": "Data",
     "insert_after": "custom_item_classification_code", "allow_in_quick_entry": 1,
     "depends_on": "eval:['Services','Both'].includes(doc.custom_einvoice_item_type)",
     "mandatory_depends_on": "eval:['Services','Both'].includes(doc.custom_einvoice_item_type)",
     "description": "Required for Services and Both (BTAE-17)"},
]
_line = {"read_only": 1, "print_hide": 1}
SI_ITEM_EINVOICE_FIELDS = [
    dict(_line, fieldname="custom_einvoice_item_type", label="E-Invoice Item Type", fieldtype="Data",
         fetch_from="item_code.custom_einvoice_item_type", insert_after="item_name", in_list_view=1, columns=1),
    dict(_line, fieldname="custom_item_classification_code", label="Item Classification Code (HS)",
         fieldtype="Data", fetch_from="item_code.custom_item_classification_code",
         insert_after="custom_einvoice_item_type"),
    dict(_line, fieldname="custom_service_accounting_code", label="Service Accounting Code", fieldtype="Data",
         fetch_from="item_code.custom_service_accounting_code", insert_after="custom_item_classification_code"),
]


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
            # Company, then the PINT AE item type (BTAE-13) and its codes: ibr-184-ae (Goods: item
            # classification code, ibt-158), ibr-185-ae (Services: service accounting code, BTAE-17),
            # ibr-186-ae (Both: both codes).
            "Item": [dict(company_link, insert_after="item_group")] + ITEM_EINVOICE_FIELDS,
            # Address/Contact link to parties through a child table, so they
            # need their own Company field to be isolated per customer.
            "Sales Invoice": MV_SALES_INVOICE_FIELDS,
            "Purchase Invoice": [
                {"fieldname": "custom_inbound_einvoice", "label": "Inbound E-Invoice",
                 "fieldtype": "Link", "options": "Inbound E-Invoice", "read_only": 1,
                 "no_copy": 1, "allow_on_submit": 1, "insert_after": "bill_date"},
            ],
            "Address": [dict(company_link, insert_after="address_type")],
            # PINT AE field 41: UN/ECE Recommendation 20 unit code per UOM.
            "UOM": [{"fieldname": "custom_mv_unit_code", "label": "E-Invoice Unit Code (UN/ECE)",
                     "fieldtype": "Data", "insert_after": "uom_name",
                     "description": "e.g. H87 piece, KGM kilogram, MTR metre, LTR litre, HUR hour. "
                                    "Blank uses the code in Micro Vista Settings."}],
            "Contact": [dict(company_link, insert_after="company_name")],
            "Sales Invoice Item": SI_ITEM_EINVOICE_FIELDS,
        },
        update=True,
    )
    # PINT AE fields 19 and 28 (country subdivision). ERPNext's UAE regional setup adds this
    # field only when a UAE company is created; add the same field if it is missing.
    if not frappe.get_meta("Address").has_field("emirate"):
        create_custom_fields({"Address": [{
            "fieldname": "emirate", "label": "Emirate", "fieldtype": "Select", "insert_after": "state",
            "options": "\nAbu Dhabi\nAjman\nDubai\nFujairah\nRas Al Khaimah\nSharjah\nUmm Al Quwain",
        }]})


def make_einvoice_mandatory():
    """Mark the master-data fields a UAE e-invoice needs (PINT AE) as required on the forms."""
    from frappe.custom.doctype.property_setter.property_setter import make_property_setter

    from accutx_portal.einvoice.customer_rules import CUSTOMER_FIELDS

    create_custom_fields({"Customer": CUSTOMER_FIELDS}, update=True)
    # Customer rules follow the validation proposal (E-Invoicing tab): Tax ID does not
    # replace TRN and is no longer required on Customer.
    frappe.db.delete("Property Setter", {"doc_type": "Customer", "field_name": "tax_id",
                                         "property": ["in", ["reqd", "label", "description"]]})
    frappe.clear_cache(doctype="Customer")
    for dt in ("Supplier",):
        # PINT AE seller on inbound invoices: the TRN
        make_property_setter(dt, "tax_id", "reqd", "1", "Check", validate_fields_for_doctype=False)
        make_property_setter(dt, "tax_id", "label", "Tax ID (TRN)", "Data", validate_fields_for_doctype=False)
        make_property_setter(dt, "tax_id", "description",
                             "15-digit UAE Tax Registration Number, required for e-invoicing",
                             "Text", validate_fields_for_doctype=False)
    # PINT AE 19 / 28: emirate of a UAE address (address line 1, city and country are already required)
    if frappe.get_meta("Address").has_field("emirate"):
        make_property_setter("Address", "emirate", "mandatory_depends_on",
                             'eval:doc.country=="United Arab Emirates"', "Code",
                             validate_fields_for_doctype=False)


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
    # credit fields on Micro Vista Settings (permlevel 1): portal users may see, not change them
    for role in (ROLE_SALES, ROLE_PURCHASE):
        add_permission("Micro Vista Settings", role, 1)
        update_permission_property("Micro Vista Settings", role, 1, "read", 1, validate=False)
    # Once Custom DocPerms exist they replace the doctype's own permissions, so System Manager
    # needs its permlevel 1 row here too, or nobody could top up credits.
    add_permission("Micro Vista Settings", "System Manager", 1)
    for ptype in ("read", "write"):
        update_permission_property("Micro Vista Settings", "System Manager", 1, ptype, 1, validate=False)


def backfill_credits():
    frappe.db.sql(
        "update `tabMicro Vista Settings` set einvoice_credits = 300 where einvoice_credits is null"
    )
    frappe.db.sql("update `tabMicro Vista Settings` set credits_used = 0 where credits_used is null")
    # Inbound invoices Micro Vista received before a company's settings existed use no credit.
    frappe.db.sql("update `tabMicro Vista Settings` set credits_count_from = creation where credits_count_from is null")
    # Split of credits used. The inbound part is counted from Micro Vista by the next inbound run.
    for company in frappe.get_all("Micro Vista Settings", filters={"inbound_count_synced": ["is", "not set"]}, pluck="name"):
        frappe.db.set_value("Micro Vista Settings", company, "sales_credits_used",
                            credits.sales_count(company), update_modified=False)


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


EINVOICE_FIELDS = {
    "Item": ["custom_einvoice_item_type", "custom_item_classification_code", "custom_service_accounting_code"],
    "Sales Invoice Item": ["custom_einvoice_item_type", "custom_item_classification_code",
                           "custom_service_accounting_code"],
    "Customer": ["custom_buyer_category", "custom_uae_vat_registered", "custom_peppol_registered", "custom_trn",
                 "custom_peppol_tin", "custom_legal_registration_id", "custom_legal_registration_type",
                 "custom_licence_issuing_authority", "custom_passport_issuing_country"],
    "Sales Invoice": ["custom_mv_payment_means", "custom_mv_transaction_type"],
    "UOM": ["custom_mv_unit_code"],
    "Address": ["emirate"],
}


def _field_status():
    return {dt: {f: bool(frappe.db.exists("Custom Field", {"dt": dt, "fieldname": f})
                         or frappe.get_meta(dt).has_field(f)) for f in fields}
            for dt, fields in EINVOICE_FIELDS.items()}


@frappe.whitelist(methods=["GET", "POST"])
def repair_einvoice_fields():
    """System Manager: create the e-invoice custom fields now (what migrate does) and report
    which exist. Open /api/method/accutx_portal.setup.install.repair_einvoice_fields while logged in."""
    frappe.only_for("System Manager")
    before = _field_status()
    try:
        make_custom_fields()
        make_einvoice_mandatory()
        frappe.db.commit()
        error = None
    except Exception:
        frappe.db.rollback()
        error = frappe.get_traceback()[-3000:]
    for dt in EINVOICE_FIELDS:
        frappe.clear_cache(doctype=dt)
    return {"before": before, "after": _field_status(), "error": error}
