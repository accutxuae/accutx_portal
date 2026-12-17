"""Customer record rules for UAE e-invoicing.

Follows "UAE E-Invoicing / Proposal - Customer records" (17 December 2026), page 1:

1. Company customers need a Buyer Category (B2B, B2G, B2C). B2B and B2G also need a
   primary address and two Yes/No answers with no default: UAE VAT Registered and
   Peppol Registered. B2C and Individual customers are outside the new checks.
   Partnership rules are still undecided, so Partnership customers are not checked.
2. UAE buyers (B2B/B2G): TRN if VAT registered; TIN if Peppol registered; Legal
   Registration ID unless the buyer is VAT registered only; Legal Registration Type
   with any legal ID; Licence Issuing Authority for a trade licence.
3. Buyers outside the UAE: TRN / TIN by the same answers (UAE registrations only);
   no legal ID required, but the type is required if an ID is entered.
Plus: the issuing country for a passport. Tax ID does not replace TRN.
"""

import re

import frappe
from frappe import _

CATEGORIES = ("B2B", "B2G", "B2C")
LICENCE = "Commercial/Trade license"
PASSPORT = "Passport"
# Same values as the seller's type in Micro Vista Settings
LEGAL_TYPES = (LICENCE, "Emirates ID", PASSPORT, "Cabinet decision")
UAE = "United Arab Emirates"

# allow_in_quick_entry: shown in the New Customer dialog too, so the record saves in one go.
_ef = {"depends_on": "eval:doc.customer_type=='Company'", "allow_in_quick_entry": 1}
_b2 = {"depends_on": "eval:doc.customer_type=='Company' && ['B2B','B2G'].includes(doc.custom_buyer_category)",
       "allow_in_quick_entry": 1}
CUSTOMER_FIELDS = [
    {"fieldname": "custom_einvoice_tab", "label": "E-Invoicing", "fieldtype": "Tab Break",
     "insert_after": "tax_withholding_category"},
    dict(_ef, fieldname="custom_buyer_category", label="Buyer Category", fieldtype="Select",
         options="\nB2B\nB2G\nB2C", insert_after="custom_einvoice_tab",
         mandatory_depends_on="eval:doc.customer_type=='Company'",
         description="B2B business, B2G government, B2C consumer. B2C is outside the e-invoice checks."),
    dict(_b2, fieldname="custom_uae_vat_registered", label="UAE VAT Registered", fieldtype="Select",
         options="\nYes\nNo", insert_after="custom_buyer_category", mandatory_depends_on=_b2["depends_on"]),
    dict(_b2, fieldname="custom_peppol_registered", label="Peppol Registered", fieldtype="Select",
         options="\nYes\nNo", insert_after="custom_uae_vat_registered", mandatory_depends_on=_b2["depends_on"],
         description="Has a UAE Peppol address"),
    {"fieldname": "custom_einvoice_col", "fieldtype": "Column Break", "insert_after": "custom_peppol_registered"},
    dict(_b2, fieldname="custom_trn", label="TRN", fieldtype="Data", length=15,
         insert_after="custom_einvoice_col",
         mandatory_depends_on="eval:doc.custom_uae_vat_registered=='Yes'",
         description="15-digit UAE Tax Registration Number. Tax ID does not replace TRN."),
    dict(_b2, fieldname="custom_peppol_tin", label="TIN (Peppol)", fieldtype="Data", length=20,
         insert_after="custom_trn", mandatory_depends_on="eval:doc.custom_peppol_registered=='Yes'"),
    dict(_b2, fieldname="custom_legal_registration_id", label="Legal Registration ID", fieldtype="Data",
         insert_after="custom_peppol_tin"),
    dict(_b2, fieldname="custom_legal_registration_type", label="Legal Registration Type", fieldtype="Select",
         options="\n" + "\n".join(LEGAL_TYPES), insert_after="custom_legal_registration_id",
         mandatory_depends_on="eval:doc.custom_legal_registration_id"),
    dict(_b2, fieldname="custom_licence_issuing_authority", label="Licence Issuing Authority", fieldtype="Data",
         insert_after="custom_legal_registration_type",
         mandatory_depends_on=f"eval:doc.custom_legal_registration_type=='{LICENCE}'"),
    dict(_b2, fieldname="custom_passport_issuing_country", label="Passport Issuing Country", fieldtype="Link",
         options="Country", insert_after="custom_licence_issuing_authority",
         mandatory_depends_on=f"eval:doc.custom_legal_registration_type=='{PASSPORT}'"),
]


def _country(doc):
    """Buyer's primary country: the primary address, or the quick-entry address on a new customer."""
    if doc.get("customer_primary_address"):
        return frappe.db.get_value("Address", doc.get("customer_primary_address"), "country")
    return doc.get("country")


def customer_missing(doc):
    """Return (label, reason) for each e-invoice field the customer record is missing."""
    if doc.get("customer_type") != "Company":
        return []  # Individual: outside the checks. Partnership: rules undecided.
    cat = doc.get("custom_buyer_category")
    if not cat:
        return [(_("Buyer Category"), _("required for every Company customer"))]
    if cat not in ("B2B", "B2G"):
        return []

    out = []
    # A new customer gets its address after the first save (Quick Entry creates it), so the
    # primary address is required from the next edit.
    if not doc.is_new() and not doc.get("customer_primary_address"):
        out.append((_("Customer Primary Address"), _("required for B2B and B2G")))
    vat, peppol = doc.get("custom_uae_vat_registered"), doc.get("custom_peppol_registered")
    if not vat:
        out.append((_("UAE VAT Registered"), _("answer Yes or No for B2B and B2G")))
    if not peppol:
        out.append((_("Peppol Registered"), _("answer Yes or No for B2B and B2G")))
    if not (vat and peppol):
        return out

    uae = _country(doc) == UAE
    trn = (doc.get("custom_trn") or "").strip()
    tin = (doc.get("custom_peppol_tin") or "").strip()
    legal_id = (doc.get("custom_legal_registration_id") or "").strip()
    legal_type = doc.get("custom_legal_registration_type")

    if vat == "Yes" and not trn:
        out.append((_("TRN"), _("the buyer is UAE VAT registered")))
    if peppol == "Yes" and not tin:
        out.append((_("TIN (Peppol)"), _("the buyer is Peppol registered")))
    if uae and not legal_id and not (vat == "Yes" and peppol == "No"):
        out.append((_("Legal Registration ID"), _("required for a UAE buyer unless VAT registered only")))
    if legal_id and not legal_type:
        out.append((_("Legal Registration Type"), _("required with a Legal Registration ID")))
    if legal_type == LICENCE and not (doc.get("custom_licence_issuing_authority") or "").strip():
        out.append((_("Licence Issuing Authority"), _("required for a trade licence")))
    if legal_type == PASSPORT and not doc.get("custom_passport_issuing_country"):
        out.append((_("Passport Issuing Country"), _("required for a passport")))
    return out


def validate_customer(doc, method=None):
    """Customer validate: block the save while a required e-invoice field is missing."""
    if doc.get("custom_trn"):
        doc.custom_trn = re.sub(r"\s", "", doc.custom_trn)
        if not re.fullmatch(r"\d{15}", doc.custom_trn):
            frappe.throw(_("TRN must be 15 digits"), title=_("E-Invoicing"))
    if doc.get("custom_peppol_tin"):
        doc.custom_peppol_tin = doc.custom_peppol_tin.strip()
    missing = customer_missing(doc)
    if missing:
        frappe.throw(
            _("This customer is missing fields required for UAE e-invoicing (E-Invoicing tab):")
            + "<br><br>" + "<br>".join(
                f"<b>{frappe.utils.escape_html(label)}</b>: {frappe.utils.escape_html(why)}" for label, why in missing),
            title=_("E-Invoicing fields missing"),
        )
