app_name = "accutx_portal"
app_title = "Accutx Portal"
app_publisher = "Accutx"
app_description = "Self-service customer portal for e-invoicing on ERPNext"
app_email = "admin@accutxglobal.com"
app_license = "mit"
required_apps = ["frappe/erpnext"]

# Accutx desk theme (Odoo-style app bar, AccuTx red, role-based app list) on every desk page.
# Portal users get a portal-only bar. Remove this line and redeploy to turn the theme off.
app_include_js = ["/assets/accutx_portal/js/accutx_desk_theme.js"]

# Install / migrate: custom fields, roles, permissions, role profiles
after_install = "accutx_portal.setup.install.after_install"
after_migrate = "accutx_portal.setup.install.after_install"

# Stamp the user's company on masters that ERPNext does not tie to a company,
# so the Company user permission isolates them per customer.
_stamp = {"before_insert": "accutx_portal.permissions.set_company_from_user"}
doc_events = {
    "Sales Invoice": {
        # Refuse to submit when a PINT AE mandatory field is missing (Micro Vista enabled only).
        "before_submit": "accutx_portal.einvoice.mandatory.validate_sales_invoice",
        "on_submit": "accutx_portal.einvoice.outbound.queue_sales_invoice",
    },
    "Customer": dict(_stamp, validate="accutx_portal.einvoice.customer_rules.validate_customer"),
    "Supplier": _stamp,
    "Item": _stamp,
    "Address": _stamp,
    "Contact": _stamp,
}

# Send logged-in portal users without a company to the company setup page
# (step 2); send users who finished setup to their workspace.
role_home_page = {
    "Portal Signup User": "setup_company",
}

permission_query_conditions = {
    "User": "accutx_portal.permissions.user_query_conditions",
}
has_permission = {
    "User": "accutx_portal.permissions.user_has_permission",
}

# --- Micro Vista e-invoicing ---------------------------------------------------
doctype_js = {
    "Sales Invoice": "public/js/sales_invoice.js",
    "Customer": "public/js/einvoice_party.js",
    "Supplier": "public/js/einvoice_party.js",
}
scheduler_events = {
    "cron": {
        "* * * * *": ["accutx_portal.einvoice.outbound.send_and_poll_all"],
        "*/10 * * * *": ["accutx_portal.einvoice.inbound.fetch_inbound_all"],
    },
}
