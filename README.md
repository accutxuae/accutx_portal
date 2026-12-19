# Accutx Portal

Self-service customer portal for UAE e-invoicing on ERPNext v15. Many customers share one site, and each customer is restricted to its own Company.

## Flow
1. **Signup** at `/customer-signup`: Email, Mobile, Contact Person and E-Invoice option (Sales Invoice Only, or Sales and Purchase). This creates a *Portal Signup* record and a Website User, who gets a welcome email to set a password.
2. **Company setup** at `/setup_company` after the first login: Company Name, Legal Address, TRN, Peppol ID and TIN. This creates the Company (UAE, AED, standard chart of accounts) and its address.
3. **Access**: the user becomes a System User with role profile
   - *Portal - Sales Invoice Only*: Sales Invoice, Customer, Item, Micro Vista Settings
   - *Portal - Sales and Purchase*: the above plus Purchase Invoice and Supplier

   A default User Permission limits the user to their own Company.
4. **Micro Vista Settings**: one record per Company. The API fields are placeholders until Microvista's API docs arrive.
5. **Sales Invoice Series**: each customer sets their own invoice number prefix (e.g. `INV-.YYYY.-`), number of digits and last number used, plus an optional separate credit note series. Behind it is one Frappe *Document Naming Rule* per company (condition `company = <their company>`), created and updated by the app. Portal users never get Document Naming Settings, because that screen is shared by every company on the site and its counter is reserved to System Manager. The running number does not restart each year; set Last Number Used to 0 in January if you want that.
6. **E-invoice credits**: each company has Total Credits on Micro Vista Settings (default 300, only System Manager can change it). Credits Used = Sales Invoices + Inbound Invoices, and the portal banner shows both numbers.
   - *Sales Invoices*: every sales invoice or credit note generated in Micro Vista (validate-only checks are free).
   - *Inbound Invoices*: counted from Micro Vista itself (its purchase invoice list), not from the Inbound E-Invoices saved on the site. It counts every invoice Micro Vista received for the company's TRN since *Count Credits From* (defaults to when the settings were created). The count is refreshed by the inbound job every 10 minutes, or straight away with *Recount Credits Used* on the settings form.
   - When no credits are left, sending and inbound fetching pause and resume on their own after a top-up.
7. **Workspace** "Accutx Portal" has shortcuts to the doctypes above. A shortcut is only shown when the user has access to that doctype.

## Isolation
- Custom `company` Link fields are added to Customer, Supplier, Item, Address and Contact, and filled automatically from the user's default Company. An Item's defaults are tied to the same Company.
- `apply_strict_user_permissions` is switched on, so records with an empty Company are hidden from restricted users. This setting applies to the whole site.
- Portal users can only see their own User record.
- The "Accutx Portal Only" module profile hides every other workspace from portal users.
- When the user is upgraded to a System User in step 2, Frappe logs them out of all sessions. The setup API logs them straight back in.

## Tested
Tested end to end on a local Frappe v15.131 / ERPNext v15 bench with UAE setup: guest signup, duplicate email/mobile errors, TRN check, company setup, a submitted Sales Invoice, a Purchase Invoice for the "Sales and Purchase" option, the block on Purchase Invoice for "Sales Invoice Only", cross-customer isolation and running migrate twice.

## Not built yet
- Inbound Invoices and Purchase Reconciliation (these depend on the Microvista API)
- Captcha or rate limiting on the public signup form
- Mobile number OTP verification

## Install (Frappe Cloud, private bench)
Add this repo to the bench, deploy, then install the app on the site. Turn on signup only if needed: the web form works with signup disabled because it creates the user itself.
