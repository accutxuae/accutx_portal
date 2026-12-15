import frappe
from frappe import _
from frappe.model.document import Document

from accutx_portal.setup.install import ROLE_SIGNUP


class PortalSignup(Document):
    def before_insert(self):
        # Link fields named "company" get the site's default Company; a new
        # signup must not be tied to any company until step 2 creates one.
        self.company = None
        self.status = "Pending"
        self.user = None

    def validate(self):
        self.email = (self.email or "").strip().lower()
        if self.is_new() and frappe.db.exists("User", self.email):
            frappe.throw(_("An account with this email already exists. Please log in."))
        self.mobile_no = (self.mobile_no or "").strip()
        if self.is_new() and frappe.db.exists("User", {"mobile_no": self.mobile_no}):
            # User.mobile_no is unique in Frappe; fail with a clear message instead.
            frappe.throw(_("This mobile number is already registered."))

    def after_insert(self):
        """Step 1: create a website user; they set a password from the welcome email."""
        user = frappe.get_doc(
            {
                "doctype": "User",
                "email": self.email,
                "first_name": self.contact_person,
                "mobile_no": self.mobile_no,
                "user_type": "Website User",
                "send_welcome_email": 1,
                "roles": [{"role": ROLE_SIGNUP}],
            }
        )
        user.flags.ignore_permissions = True
        user.insert()
        self.db_set("user", user.name)
