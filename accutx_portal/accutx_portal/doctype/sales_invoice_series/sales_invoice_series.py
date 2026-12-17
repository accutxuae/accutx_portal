"""Per-company Sales Invoice numbering that portal users can edit.

ERPNext's Document Naming Settings changes one series list shared by every company on the
site, and only a System Manager may change its counter. Here each company gets its own
Document Naming Rule (condition: company = this company), which Frappe applies before the
naming series. The rules are kept in sync from this record; portal users never touch them.
"""

import re

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.model.naming import parse_naming_series

RULE = "Document Naming Rule"
# letters, digits and - / _ space, with dots around date parts such as .YYYY.
PREFIX_PATTERN = re.compile(r"^[A-Za-z0-9\-/_ .]+$")
DATE_PARTS = {"YYYY", "YY", "MM", "DD"}
INVOICE_PRIORITY = 100
CREDIT_NOTE_PRIORITY = 110  # checked first, so returns get the credit note series


def _counter(rule):
    return (frappe.db.get_value(RULE, rule, "counter") or 0) if rule and frappe.db.exists(RULE, rule) else 0


def _preview(prefix, digits, last):
    if not prefix:
        return ""
    return parse_naming_series(prefix) + ("%0" + str(digits or 5) + "d") % ((last or 0) + 1)


class SalesInvoiceSeries(Document):
    # virtual fields: the live counters are on the naming rules, which change with every invoice
    @property
    def last_number(self):
        return _counter(self.invoice_rule)

    @property
    def next_invoice_name(self):
        return _preview(self.prefix, self.digits, self.last_number) if self.prefix else ""

    @property
    def credit_note_last_number(self):
        return _counter(self.credit_note_rule)

    @property
    def next_credit_note_name(self):
        if not self.credit_note_prefix:
            return ""
        return _preview(self.credit_note_prefix, self.credit_note_digits, self.credit_note_last_number)

    def validate(self):
        self.prefix = self._clean_prefix(self.prefix, _("Prefix"))
        self.credit_note_prefix = self._clean_prefix(self.credit_note_prefix, _("Credit Note Prefix"))
        for field in ("digits", "credit_note_digits"):
            self.set(field, self.get(field) or 5)
            if not 3 <= self.get(field) <= 10:
                frappe.throw(_("Number of Digits must be between 3 and 10"))
        if self.credit_note_prefix and self.credit_note_prefix == self.prefix:
            frappe.throw(_("Use a different prefix for credit notes, or leave it blank"))
        for check, value in (("change_last_number", "new_last_number"),
                             ("change_credit_note_last_number", "new_credit_note_last_number")):
            if self.get(check) and (self.get(value) or 0) < 0:
                frappe.throw(_("Last Number Used cannot be negative"))
        self._check_not_used(self.prefix, self.digits, self._target_counter("invoice"))
        if self.credit_note_prefix:
            self._check_not_used(self.credit_note_prefix, self.credit_note_digits,
                                 self._target_counter("credit_note"))

    def _clean_prefix(self, prefix, label):
        prefix = (prefix or "").strip()
        if not prefix:
            return prefix
        if "#" in prefix or "{" in prefix or not PREFIX_PATTERN.match(prefix):
            frappe.throw(_("{0} may only use letters, numbers, - / _ and dots around YYYY, YY, MM or DD").format(label))
        # every dotted part that is not a date part is kept as plain text; refuse parts that would
        # be replaced by a field value or a custom parser.
        for part in prefix.split("."):
            if part and part not in DATE_PARTS and (not re.match(r"^[A-Za-z0-9\-/_ ]+$", part)
                                                    or frappe.get_meta("Sales Invoice").has_field(part)
                                                    or frappe.get_hooks("naming_series_variables", {}).get(part)):
                frappe.throw(_("{0}: {1} is not allowed").format(label, part))
        return prefix

    def _target_counter(self, kind):
        if kind == "invoice":
            return self.new_last_number if self.change_last_number else _counter(self.invoice_rule)
        return (self.new_credit_note_last_number if self.change_credit_note_last_number
                else _counter(self.credit_note_rule))

    def _check_not_used(self, prefix, digits, last):
        name = _preview(prefix, digits, last)
        if frappe.db.exists("Sales Invoice", name):
            frappe.throw(_("The next number would be {0}, which already exists. Set Last Number Used higher.").format(
                frappe.bold(name)))

    def on_update(self):
        self.invoice_rule = self._sync_rule(self.invoice_rule, self.prefix, self.digits, INVOICE_PRIORITY,
                                            self.change_last_number, self.new_last_number, [])
        if self.credit_note_prefix:
            self.credit_note_rule = self._sync_rule(
                self.credit_note_rule, self.credit_note_prefix, self.credit_note_digits, CREDIT_NOTE_PRIORITY,
                self.change_credit_note_last_number, self.new_credit_note_last_number,
                [{"field": "is_return", "condition": "=", "value": "1"}])
        elif self.credit_note_rule:
            self._delete_rule(self.credit_note_rule)
            self.credit_note_rule = None
        self.db_set({"invoice_rule": self.invoice_rule, "credit_note_rule": self.credit_note_rule,
                     "change_last_number": 0, "new_last_number": 0,
                     "change_credit_note_last_number": 0, "new_credit_note_last_number": 0},
                    update_modified=False)

    def _sync_rule(self, name, prefix, digits, priority, change, new_counter, extra_conditions):
        rule = frappe.get_doc(RULE, name) if name and frappe.db.exists(RULE, name) else frappe.new_doc(RULE)
        rule.document_type = "Sales Invoice"
        rule.disabled = 0 if self.enabled else 1
        rule.prefix = prefix
        rule.prefix_digits = digits
        rule.priority = priority
        rule.set("conditions", [{"field": "company", "condition": "=", "value": self.company}, *extra_conditions])
        if rule.is_new():
            rule.counter = new_counter if change else 0
            rule.insert(ignore_permissions=True)
        else:
            if change:
                rule.counter = new_counter
            else:
                # invoices move the counter with db.set_value; don't write back a stale value
                rule.counter = frappe.db.get_value(RULE, rule.name, "counter") or 0
            rule.save(ignore_permissions=True)
        return rule.name

    def _delete_rule(self, name):
        if name and frappe.db.exists(RULE, name):
            frappe.delete_doc(RULE, name, ignore_permissions=True, force=True)

    def on_trash(self):
        self._delete_rule(self.invoice_rule)
        self._delete_rule(self.credit_note_rule)


@frappe.whitelist()
def get_for_company(company):
    """Used by the Sales Invoice form: the series that will name this company's next invoice."""
    if not frappe.has_permission("Sales Invoice Series", "read"):
        return None
    name = frappe.db.get_value("Sales Invoice Series", {"company": company, "enabled": 1}, "name")
    if not name or not frappe.has_permission("Sales Invoice Series", "read", name):
        return None
    doc = frappe.get_doc("Sales Invoice Series", name)
    return {"next_invoice_name": doc.next_invoice_name, "next_credit_note_name": doc.next_credit_note_name}
