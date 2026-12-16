import frappe
from frappe import _
from frappe.model.document import Document

LEGAL_TYPES = ("Commercial/Trade license", "Emirates ID", "Passport", "Cabinet decision")


class MicroVistaSettings(Document):
    @property
    def credits_remaining(self):
        return (self.einvoice_credits or 0) - (self.credits_used or 0)

    def validate(self):
        # credits_used only moves through accutx_portal.einvoice.credits.consume(); never from a form save
        if not self.is_new():
            self.credits_used = frappe.db.get_value(self.doctype, self.name, "credits_used") or 0
        self.base_url = (self.base_url or "").strip().rstrip("/")
        self.api_version = (self.api_version or "").strip().lstrip("vV")
        if self.api_version and not self.api_version.replace(".", "").isdigit():
            frappe.throw(_("API Version must be a number such as 1 (it fills /api/einvoice/v{version}/ in Micro Vista's URLs), not a web address"))
        if self.passport_issuing_country:
            self.passport_issuing_country = self.passport_issuing_country.strip().upper()
        if self.vat_account:
            acc_company = frappe.db.get_value("Account", self.vat_account, "company")
            if acc_company != self.company:
                frappe.throw(_("VAT Account {0} does not belong to {1}").format(self.vat_account, self.company))
        if self.enabled:
            missing = [
                self.meta.get_label(f)
                for f in ("base_url", "api_version", "tin", "client_code", "legal_registration_type", "legal_registration_no")
                if not self.get(f)
            ]
            for f in ("api_secret", "secret_key"):
                if not self.get(f):
                    missing.append(self.meta.get_label(f))
            if missing:
                frappe.throw(_("Fill these before enabling Micro Vista: {0}").format(", ".join(missing)))
