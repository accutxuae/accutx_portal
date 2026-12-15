import frappe

from accutx_portal.setup.install import ROLE_SIGNUP

no_cache = 1


def get_context(context):
    if frappe.session.user == "Guest":
        frappe.local.flags.redirect_location = "/login?redirect-to=/setup_company"
        raise frappe.Redirect
    if ROLE_SIGNUP not in frappe.get_roles():
        frappe.local.flags.redirect_location = "/app"
        raise frappe.Redirect
    context.title = "Set up your company"
    context.emirates = ["Abu Dhabi", "Ajman", "Dubai", "Fujairah", "Ras Al Khaimah", "Sharjah", "Umm Al Quwain"]
