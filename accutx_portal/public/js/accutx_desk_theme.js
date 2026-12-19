/* Accutx desk theme, Odoo-style.
   Loaded on every desk page through app_include_js (hooks.py), so it applies on direct links too.
   - one AccuTx red app bar: apps button (opens AccuTx Hub), current app name and its menus
   - Odoo-like control panel, forms and lists
   - window.AX_APPS: the app list used by this bar and by the AccuTx Hub home screen
   - portal users (Portal Sales / Purchase User without System Manager) only ever see the
     "Accutx Portal" app; their apps button opens the Accutx Portal workspace. */
$(document).on("app_ready", function () {
  if (window.__axThemeLoaded) return;
  window.__axThemeLoaded = true;
  var BRAND = "#C8161E", BRAND_DARK = "#A3111A";
  var HUB = "AccuTx Hub", PORTAL_WS = "Accutx Portal";
  var PORTAL_ROLES = ["Portal Sales User", "Portal Purchase User"];
  var ROLES = frappe.user_roles || (frappe.boot && frappe.boot.user && frappe.boot.user.roles) || [];
  function hasAny(list) { for (var i = 0; i < list.length; i++) if (ROLES.indexOf(list[i]) !== -1) return true; return false; }
  var IS_ADMIN = frappe.session.user === "Administrator" || hasAny(["System Manager"]);
  var PORTAL_MODE = !IS_ADMIN && hasAny(PORTAL_ROLES);

  // ---------- app registry ----------
  // ws: top-level workspace; roles: who sees the app on the Hub; mods: Frappe modules that belong to it;
  // menus: [label, route] or [label, [[label, route], "-", ...]]; route = "doctype-slug", "query-report/Name",
  // "doctype/view/tree", or {dt: "DocType", f: {filters}}.
  var I = {
    accounts: "M6 3h12v18l-3-2-3 2-3-2-3 2z M9 8h6 M9 12h6 M9 16h3",
    sales: "M3 17l6-6 4 4 8-8 M15 7h6v6",
    pos: "M4 10h16v10H4z M7 10V4h10v6 M8 14h2 M12 14h2 M8 17h8",
    crm: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18 M12 7.5a4.5 4.5 0 1 0 0 9a4.5 4.5 0 1 0 0-9 M12 11a1 1 0 1 0 0 2a1 1 0 1 0 0-2",
    buying: "M3 4h2.5l2.2 10.5h10.6L20.5 7H6.6 M8 19.5a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0 M15.5 19.5a1.5 1.5 0 1 0 3 0a1.5 1.5 0 1 0-3 0",
    stock: "M3 7.5l9-4.5 9 4.5-9 4.5z M3 7.5v9l9 4.5 9-4.5v-9 M12 12v9",
    mfg: "M12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6 M12 2.5v3 M12 18.5v3 M2.5 12h3 M18.5 12h3 M5.3 5.3l2.1 2.1 M16.6 16.6l2.1 2.1 M5.3 18.7l2.1-2.1 M16.6 7.4l2.1-2.1",
    hr: "M9 11a4 4 0 1 0 0-8a4 4 0 1 0 0 8 M2 21v-1a7 7 0 0 1 14 0v1 M16 3.5a4 4 0 0 1 0 7 M22 21v-1a6 6 0 0 0-4-5.7",
    payroll: "M3 6h18v12H3z M12 9a3 3 0 1 0 0 6a3 3 0 1 0 0-6 M6.5 9.5v.01 M17.5 14.5v.01",
    assets: "M5 16v-5l2-5h10l2 5v5 M3 16h18v3H3z M7.5 13.5h.01 M16.5 13.5h.01",
    quality: "M12 3l8 3v6c0 5-3.5 8-8 9-4.5-1-8-4-8-9V6z M8.5 12l2.5 2.5 4.5-5",
    projects: "M4 4h16v16H4z M9.3 4v16 M14.7 4v16 M5.8 7.5h2 M11 7.5h2 M16.3 7.5h2",
    support: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18 M12 8a4 4 0 1 0 0 8a4 4 0 1 0 0-8 M5.6 5.6l3.6 3.6 M14.8 14.8l3.6 3.6 M18.4 5.6l-3.6 3.6 M9.2 14.8l-3.6 3.6",
    website: "M12 3a9 9 0 1 0 0 18a9 9 0 1 0 0-18 M3 12h18 M12 3c3 3 3 15 0 18 M12 3c-3 3-3 15 0 18",
    users: "M12 11a4 4 0 1 0 0-8a4 4 0 1 0 0 8 M4 21v-1a8 8 0 0 1 16 0v1",
    settings: "M4 6h9 M17 6h3 M4 12h3 M11 12h9 M4 18h11 M19 18h1 M15 4v4 M9 10v4 M17 16v4",
    tools: "M3 9h18v10H3z M8 9V5h8v4 M3 13.5h18",
    print: "M6 9V3h12v6 M6 18H4v-7h16v7h-2 M6 14h12v7H6z",
    integ: "M4 8h13l-3.5-3.5 M20 16H7l3.5 3.5",
    build: "M8 7l-5 5 5 5 M16 7l5 5-5 5 M14 4l-4 16"
  };
  // Accutx Portal (e-invoicing customer portal from this app). Purchase menus only for Portal Purchase User.
  var canSell = IS_ADMIN || hasAny(["Portal Sales User"]);
  var canBuy = IS_ADMIN || hasAny(["Portal Purchase User"]);
  var portalMenus = [];
  if (canSell) portalMenus.push(["Sales", [["Sales Invoices", "sales-invoice"], ["Credit Notes", { dt: "Sales Invoice", f: { is_return: 1 } }], "-", ["Customers", "customer"], ["Items", "item"]]]);
  if (canBuy) portalMenus.push(["Purchases", [["Inbound E-Invoices", "inbound-e-invoice"], ["Needs Review", { dt: "Inbound E-Invoice", f: { status: "Needs Review" } }], ["Reconciliation", "query-report/Inbound E-Invoice Reconciliation"], "-", ["Purchase Invoices", "purchase-invoice"], ["Debit Notes", { dt: "Purchase Invoice", f: { is_return: 1 } }], "-", ["Suppliers", "supplier"]]]);
  if (canSell) portalMenus.push(["Configuration", [["Micro Vista Settings", "micro-vista-settings"], ["Sales Invoice Series", "sales-invoice-series"]]]);
  var PORTAL_APP = { id: "portal", title: "E-Invoicing Portal", ws: PORTAL_WS, c: "#C8161E",
    icon: "M6 3h9l4 4v14H6z M14 3v5h5 M9 12h7 M9 16h7",
    roles: PORTAL_ROLES, mods: ["Accutx Portal"], menus: portalMenus };

  var APPS = [
    PORTAL_APP,
    { id: "accounts", title: "Accounting", ws: "Accounting", c: "#1D4ED8", icon: I.accounts,
      roles: ["Accounts Manager", "Accounts User", "Auditor"], mods: ["Accounts"],
      menus: [
        ["Customers", [["Invoices", "sales-invoice"], ["Credit Notes", { dt: "Sales Invoice", f: { is_return: 1 } }], ["Payments Received", { dt: "Payment Entry", f: { payment_type: "Receive" } }], "-", ["Customers", "customer"]]],
        ["Vendors", [["Bills", "purchase-invoice"], ["Debit Notes", { dt: "Purchase Invoice", f: { is_return: 1 } }], ["Payments Made", { dt: "Payment Entry", f: { payment_type: "Pay" } }], "-", ["Vendors", "supplier"]]],
        ["Accounting", [["Journal Entries", "journal-entry"], ["Chart of Accounts", "account/view/tree"], ["Cost Centers", "cost-center/view/tree"], ["Bank Reconciliation", "bank-reconciliation-tool"]]],
        ["Reporting", [["General Ledger", "query-report/General Ledger"], ["Trial Balance", "query-report/Trial Balance"], ["Balance Sheet", "query-report/Balance Sheet"], ["Profit and Loss", "query-report/Profit and Loss Statement"], "-", ["Accounts Receivable", "query-report/Accounts Receivable"], ["Accounts Payable", "query-report/Accounts Payable"], ["VAT 201 Box 9 Detail", "query-report/VAT 201 Box 9 Detail"]]],
        ["Configuration", [["Accounts Settings", "accounts-settings"], ["Modes of Payment", "mode-of-payment"], ["Sales Tax Templates", "sales-taxes-and-charges-template"], ["Purchase Tax Templates", "purchase-taxes-and-charges-template"], ["Fiscal Years", "fiscal-year"], ["Payment Terms", "payment-terms-template"]]]
      ] },
    { id: "sales", title: "Sales", ws: "Selling", c: "#15803D", icon: I.sales,
      roles: ["Sales Manager", "Sales User", "Sales Master Manager"], mods: ["Selling"],
      menus: [
        ["Orders", [["Quotations", "quotation"], ["Orders", "sales-order"], ["Delivery Notes", "delivery-note"], "-", ["Customers", "customer"]]],
        ["To Invoice", [["Orders to Invoice", { dt: "Sales Order", f: { docstatus: 1, per_billed: ["<", 100] } }], ["Invoices", "sales-invoice"]]],
        ["Products", [["Products", "item"], ["Price Lists", "price-list"], ["Product Prices", "item-price"], ["Pricing Rules", "pricing-rule"]]],
        ["Reporting", [["Sales Analytics", "query-report/Sales Analytics"], ["Sales Order Analysis", "query-report/Sales Order Analysis"], ["Sales Register", "query-report/Sales Register"], ["Item-wise Sales History", "query-report/Item-wise Sales History"]]],
        ["Configuration", [["Selling Settings", "selling-settings"], ["Customer Groups", "customer-group/view/tree"], ["Territories", "territory/view/tree"], ["Sales Persons", "sales-person/view/tree"], ["Terms and Conditions", "terms-and-conditions"]]]
      ] },
    { id: "pos", title: "Point of Sale", ws: "AccuTx POS", c: "#0F766E", icon: I.pos,
      roles: ["POS User", "Sales Manager", "Sales User"], mods: [],
      menus: [
        ["Dashboard", "Workspaces/AccuTx POS"],
        ["Orders", [["Orders", "sales-order"], ["Orders Today", { dt: "Sales Order", f: { transaction_date: "@today" } }], ["Invoices", "sales-invoice"], ["Payments", { dt: "Payment Entry", f: { payment_type: "Receive" } }]]],
        ["Products", [["Products", "item"], ["Product Prices", "item-price"]]],
        ["Configuration", [["Modes of Payment", "mode-of-payment"], ["Customers", "customer"]]]
      ] },
    { id: "crm", title: "CRM", ws: "CRM", c: "#7E22CE", icon: I.crm,
      roles: ["Sales Manager", "Sales User"], mods: ["CRM", "Contacts"],
      menus: [
        ["Sales", [["Leads", "lead"], ["Opportunities", "opportunity"], ["Prospects", "prospect"], ["Appointments", "appointment"]]],
        ["Customers", [["Customers", "customer"], ["Contacts", "contact"], ["Addresses", "address"]]],
        ["Reporting", [["Sales Pipeline Analytics", "query-report/Sales Pipeline Analytics"], ["Lead Details", "query-report/Lead Details"], ["Opportunity Summary", "query-report/Opportunity Summary by Sales Stage"]]],
        ["Configuration", [["CRM Settings", "crm-settings"], ["Sales Stages", "sales-stage"], ["Lead Sources", "lead-source"], ["Campaigns", "campaign"]]]
      ] },
    { id: "buying", title: "Purchase", ws: "Buying", c: "#C2410C", icon: I.buying,
      roles: ["Purchase Manager", "Purchase User", "Purchase Master Manager"], mods: ["Buying"],
      menus: [
        ["Orders", [["Requests for Quotation", "request-for-quotation"], ["Supplier Quotations", "supplier-quotation"], ["Purchase Orders", "purchase-order"], ["Material Requests", "material-request"], "-", ["Vendors", "supplier"]]],
        ["Products", [["Products", "item"], ["Product Prices", "item-price"]]],
        ["Reporting", [["Purchase Analytics", "query-report/Purchase Analytics"], ["Purchase Order Analysis", "query-report/Purchase Order Analysis"], ["Purchase Register", "query-report/Purchase Register"]]],
        ["Configuration", [["Buying Settings", "buying-settings"], ["Vendor Groups", "supplier-group/view/tree"]]]
      ] },
    { id: "stock", title: "Inventory", ws: "Stock", c: "#0E7490", icon: I.stock,
      roles: ["Stock Manager", "Stock User", "Item Manager"], mods: ["Stock"],
      menus: [
        ["Operations", [["Stock Entries", "stock-entry"], ["Receipts", "purchase-receipt"], ["Deliveries", "delivery-note"], ["Material Requests", "material-request"], ["Stock Reconciliation", "stock-reconciliation"]]],
        ["Products", [["Products", "item"], ["Product Groups", "item-group/view/tree"], ["Warehouses", "warehouse/view/tree"], ["Batches", "batch"], ["Serial Numbers", "serial-no"]]],
        ["Reporting", [["Stock Balance", "query-report/Stock Balance"], ["Stock Ledger", "query-report/Stock Ledger"], ["Projected Qty", "query-report/Stock Projected Qty"], ["Stock Ageing", "query-report/Stock Ageing"]]],
        ["Configuration", [["Stock Settings", "stock-settings"], ["Units of Measure", "uom"], ["Item Attributes", "item-attribute"]]]
      ] },
    { id: "mfg", title: "Job Manufacturing", ws: "Manufacturing", c: "#334155", icon: I.mfg,
      roles: ["Manufacturing Manager", "Manufacturing User"], mods: ["Manufacturing", "Accutx Manufacturing"],
      menus: [
        ["Operations", [["Job Orders", "job-order"], ["Daily Work Plans", "daily-work-plan"], ["Daily Finished Goods", "daily-finished-goods-entry"]]],
        ["Products", [["Production Templates", "production-template"], ["Products", "item"]]],
        ["Reporting", [["Job Order Cost", "query-report/Job Order Cost Report"], ["Material Variance", "query-report/Job Order Material Variance"], ["Profit & Loss Summary", "query-report/Job Order Profit and Loss Summary"], ["Profit & Loss Detail", "query-report/Job Order Profit and Loss Detail"]]]
      ] },
    { id: "hr", title: "Employees", ws: "HR", c: "#BE185D", icon: I.hr,
      roles: ["HR Manager", "HR User"], mods: ["HR"],
      menus: [
        ["Employees", [["Employees", "employee"], ["Departments", "department/view/tree"], ["Designations", "designation"]]],
        ["Attendance", [["Attendance", "attendance"], ["Check-ins", "employee-checkin"], ["Shift Assignments", "shift-assignment"]]],
        ["Time Off", [["Leave Applications", "leave-application"], ["Leave Allocations", "leave-allocation"], ["Holiday Lists", "holiday-list"]]],
        ["Expenses", [["Expense Claims", "expense-claim"], ["Employee Advances", "employee-advance"]]],
        ["Reporting", [["Monthly Attendance", "query-report/Monthly Attendance Sheet"], ["Leave Balance", "query-report/Employee Leave Balance"]]]
      ] },
    { id: "payroll", title: "Payroll", ws: "Payroll", c: "#A16207", icon: I.payroll,
      roles: ["HR Manager", "HR User"], mods: ["Payroll"],
      menus: [
        ["Payroll", [["Payroll Entries", "payroll-entry"], ["Payslips", "salary-slip"], ["Additional Salary", "additional-salary"]]],
        ["Contracts", [["Salary Structures", "salary-structure"], ["Structure Assignments", "salary-structure-assignment"], ["Salary Components", "salary-component"]]],
        ["Reporting", [["Salary Register", "query-report/Salary Register"]]]
      ] },
    { id: "assets", title: "Assets", ws: "Assets", c: "#6D28D9", icon: I.assets,
      roles: ["Accounts Manager", "Accounts User", "Stock Manager"], mods: ["Assets"],
      menus: [
        ["Assets", [["Assets", "asset"], ["Movements", "asset-movement"], ["Value Adjustments", "asset-value-adjustment"], ["Maintenance", "asset-maintenance"]]],
        ["Reporting", [["Fixed Asset Register", "query-report/Fixed Asset Register"], ["Depreciation Ledger", "query-report/Asset Depreciation Ledger"], ["Depreciations and Balances", "query-report/Asset Depreciations and Balances"]]],
        ["Configuration", [["Asset Categories", "asset-category"], ["Locations", "location"]]]
      ] },
    { id: "quality", title: "Quality", ws: "Quality", c: "#0F766E", icon: I.quality,
      roles: ["Quality Manager"], mods: ["Quality Management"],
      menus: [["Quality Checks", "quality-inspection"], ["Non Conformances", "non-conformance"], ["Goals", "quality-goal"], ["Procedures", "quality-procedure"], ["Reviews", "quality-review"]] },
    { id: "projects", title: "Projects", ws: "Projects", c: "#4338CA", icon: I.projects,
      roles: ["Projects Manager", "Projects User"], mods: ["Projects"],
      menus: [["Projects", "project"], ["Tasks", "task"], ["Timesheets", "timesheet"],
        ["Reporting", [["Project Summary", "query-report/Project Summary"], ["Timesheet Billing", "query-report/Timesheet Billing Summary"]]],
        ["Configuration", [["Activity Types", "activity-type"], ["Project Templates", "project-template"]]]] },
    { id: "support", title: "Helpdesk", ws: "Support", c: "#BE123C", icon: I.support,
      roles: ["Support Team", "Maintenance Manager", "Maintenance User"], mods: ["Support", "Maintenance"],
      menus: [["Tickets", "issue"], ["Warranty Claims", "warranty-claim"],
        ["Maintenance", [["Maintenance Visits", "maintenance-visit"], ["Maintenance Schedules", "maintenance-schedule"]]],
        ["Configuration", [["Service Level Agreements", "service-level-agreement"], ["Ticket Types", "issue-type"]]]] },
    { id: "website", title: "Website", ws: "Website", c: "#0369A1", icon: I.website,
      roles: ["Website Manager"], mods: ["Website"],
      menus: [["Pages", "web-page"], ["Blog", "blog-post"], ["Forms", "web-form"],
        ["Configuration", [["Website Settings", "website-settings"], ["Website Theme", "website-theme"], ["Portal Settings", "portal-settings"]]]] },
    { id: "users", title: "Users & Roles", ws: "Users", c: "#475569", icon: I.users,
      roles: ["System Manager"], mods: ["Core"],
      menus: [["Users", "user"], ["Roles", "role"], ["Role Profiles", "role-profile"], ["User Permissions", "user-permission"],
        ["Logs", [["Activity Log", "activity-log"], ["Access Log", "access-log"], ["Error Log", "error-log"]]]] },
    { id: "settings", title: "Settings", ws: "ERPNext Settings", c: "#1F2937", icon: I.settings,
      roles: ["System Manager"], mods: ["Setup"],
      menus: [["Companies", "company"],
        ["Settings", [["Global Defaults", "global-defaults"], ["System Settings", "system-settings"], ["Accounts Settings", "accounts-settings"], ["Selling Settings", "selling-settings"], ["Buying Settings", "buying-settings"], ["Stock Settings", "stock-settings"]]]] },
    { id: "tools", title: "Tools", ws: "Tools", c: "#57534E", icon: I.tools,
      roles: ["System Manager"], mods: ["Desk", "Automation"],
      menus: [["To Do", "todo"], ["Notes", "note"], ["Files", "file"], ["Calendar", "event"], ["Data Import", "data-import"]] },
    { id: "print", title: "Print Pack", ws: "Print Pack", c: "#92400E", icon: I.print,
      roles: ["System Manager"], mods: ["Printing", "Print Pack"],
      menus: [["Print Formats", "print-format"], ["Letter Heads", "letter-head"], ["Print Settings", "print-settings"]] },
    { id: "integ", title: "Integrations", ws: "Integrations", c: "#115E59", icon: I.integ,
      roles: ["System Manager"], mods: ["Integrations", "ERPNext Integrations"],
      menus: [["Webhooks", "webhook"], ["Connected Apps", "connected-app"], ["OAuth Clients", "oauth-client"], ["Integration Requests", "integration-request"]] },
    { id: "build", title: "Build", ws: "Build", c: "#111827", icon: I.build,
      roles: ["System Manager"], mods: ["Custom"],
      menus: [["DocTypes", "doctype"], ["Customize Form", "customize-form"], ["Custom Fields", "custom-field"],
        ["Scripts", [["Client Scripts", "client-script"], ["Server Scripts", "server-script"]]], ["Reports", "report"]] }
  ];
  // doctypes whose Frappe module points to the wrong app
  var DT_APP = { "Employee": "hr", "Department": "hr", "Designation": "hr", "Holiday List": "hr", "Branch": "hr", "Employee Grade": "hr",
    "DocType": "build", "Customize Form": "build", "Custom Field": "build", "Client Script": "build", "Server Script": "build", "Report": "build",
    "File": "tools", "Workspace": "build", "Quality Inspection": "quality",
    "Micro Vista Settings": "portal", "Sales Invoice Series": "portal", "Portal Signup": "portal" };
  window.AX_APPS = APPS;
  window.AX_ICON = function (path, size) {
    return '<svg viewBox="0 0 24 24" width="' + (size || 24) + '" height="' + (size || 24) + '" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="' + path + '"/></svg>';
  };
  window.AX_GO = go;

  var byId = {}, byWs = {}, byMod = {}, byRoute = {};
  APPS.forEach(function (a) {
    byId[a.id] = a; byWs[a.ws] = a;
    if (a === PORTAL_APP) return; // portal app never claims routes or modules from the ERP apps
    a.mods.forEach(function (m) { if (!byMod[m]) byMod[m] = a; });
    (function walk(list) {
      list.forEach(function (m) {
        if (m === "-") return;
        if (Array.isArray(m[1])) return walk(m[1]);
        var r = typeof m[1] === "string" ? m[1] : (m[1] && m[1].dt ? slug(m[1].dt) : "");
        var key = r.indexOf("query-report/") === 0 ? r : r.split("/")[0];
        if (key && !byRoute[key]) byRoute[key] = a;
      });
    })(a.menus);
  });

  var WS = (frappe.boot && frappe.boot.allowed_workspaces) || [];
  function slug(x) { return String(x || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, ""); }
  function wsByName(n) {
    var sn = slug(n);
    for (var i = 0; i < WS.length; i++) if (WS[i].name === n || WS[i].title === n || slug(WS[i].title) === sn || slug(WS[i].name) === sn) return WS[i];
    return null;
  }
  function topOf(n) {
    var w = wsByName(n), guard = 0;
    while (w && w.parent_page && guard++ < 5) { n = w.parent_page; w = wsByName(n); }
    return w ? w.name : n;
  }

  function go(r) {
    if (!r) return;
    if (typeof r === "string") { frappe.set_route(r.split("/")); return; }
    var f = {};
    Object.keys(r.f || {}).forEach(function (k) { f[k] = r.f[k] === "@today" ? frappe.datetime.get_today() : r.f[k]; });
    frappe.set_route("List", r.dt, f);
  }
  function hrefOf(r) {
    if (typeof r === "string") return r.indexOf("Workspaces/") === 0 ? "/app/" + slug(r.slice(11)) : "/app/" + r;
    return "/app/" + slug(r.dt);
  }

  // ---------- styles ----------
  var css = [
    ':root,[data-theme="light"]{--ax-red:' + BRAND + ';--ax-red-dark:' + BRAND_DARK + ';--primary:var(--ax-red);--primary-color:var(--ax-red);--btn-primary:var(--ax-red);--border-primary:var(--ax-red)}',
    /* app bar */
    '.navbar{background:var(--ax-red)!important;border-bottom:0!important;box-shadow:0 1px 3px rgba(0,0,0,.18);--icon-stroke:#fff;min-height:46px}',
    '.navbar .nav-link,.navbar .navbar-brand,.navbar .dropdown-toggle{color:#fff!important}',
    'body.ax-odoo .navbar .navbar-brand{display:none!important}',
    'body.ax-odoo #navbar-breadcrumbs{display:none!important}',
    '#ax-appbar{display:flex;align-items:center;gap:2px;height:46px;min-width:0;flex:1 1 auto;margin-right:12px}',
    '#ax-appbar .ax-apps{display:inline-flex;align-items:center;justify-content:center;width:36px;height:36px;border-radius:6px;color:#fff;border:0;background:transparent;cursor:pointer;flex:0 0 36px}',
    '#ax-appbar .ax-apps:hover,#ax-appbar .ax-m>button:hover,#ax-appbar .ax-m.open>button,#ax-appbar a.ax-flat:hover{background:rgba(255,255,255,.16)}',
    '#ax-appbar .ax-name{color:#fff;font-weight:600;font-size:15px;padding:0 12px 0 6px;white-space:nowrap;text-decoration:none;letter-spacing:.01em}',
    '#ax-appbar .ax-name:hover{text-decoration:none;color:#fff}',
    '#ax-appbar .ax-menus{display:flex;align-items:center;gap:1px;min-width:0;overflow:visible}',
    '#ax-appbar .ax-m{position:relative}',
    '#ax-appbar .ax-m>button,#ax-appbar a.ax-flat{border:0;background:transparent;color:rgba(255,255,255,.93);font-size:13.5px;padding:7px 11px;border-radius:5px;cursor:pointer;white-space:nowrap;text-decoration:none;display:inline-block;line-height:1.3}',
    '#ax-appbar .ax-dd{display:none;position:absolute;top:calc(100% + 6px);left:0;min-width:210px;background:#fff;border:1px solid #e5e7eb;border-radius:6px;box-shadow:0 10px 30px rgba(16,24,40,.16);padding:6px 0;z-index:1060}',
    '#ax-appbar .ax-m.open .ax-dd{display:block}',
    '#ax-appbar .ax-dd a{display:block;padding:7px 18px;color:#374151!important;font-size:13px;text-decoration:none;white-space:nowrap}',
    '#ax-appbar .ax-dd a:hover{background:#f3f4f6;color:#111827!important}',
    '#ax-appbar .ax-dd .ax-sep{height:1px;background:#eceef1;margin:5px 0}',
    '@media (max-width:991px){#ax-appbar .ax-menus{display:none}}',
    '.navbar .search-bar .form-control,.navbar .awesomplete input{background:rgba(255,255,255,.16)!important;color:#fff!important;border:1px solid rgba(255,255,255,.22)!important}',
    '.navbar .search-bar .form-control::placeholder{color:rgba(255,255,255,.75)!important}',
    '.navbar .search-bar .search-icon svg{--icon-stroke:rgba(255,255,255,.8)}',
    /* control panel + breadcrumb */
    '.page-head{background:#fff!important;border-bottom:1px solid #e5e7eb}',
    '.ax-crumb{color:var(--ax-red)!important;font-weight:500;cursor:pointer;text-decoration:none!important;white-space:nowrap}',
    '.ax-crumb:hover{text-decoration:underline!important}',
    '.ax-crumb-sep{color:#9ca3af;margin:0 7px;font-weight:400}',
    /* buttons and inputs */
    '.btn{border-radius:4px!important}',
    '.btn-primary,.btn.btn-primary{background-color:var(--ax-red)!important;border-color:var(--ax-red)!important;color:#fff!important}',
    '.btn-primary:hover,.btn-primary:focus,.btn-primary:active{background-color:var(--ax-red-dark)!important;border-color:var(--ax-red-dark)!important}',
    '.btn-primary svg{--icon-stroke:#fff}',
    '.btn-default,.btn-secondary{background:#fff!important;border:1px solid #d8dadd!important;color:#374151!important}',
    '.btn-default:hover,.btn-secondary:hover{background:#f3f4f6!important}',
    '.form-control,.awesomplete input,.frappe-control select{border-radius:4px!important}',
    '.form-control:focus,.awesomplete input:focus{border-color:var(--ax-red)!important;box-shadow:0 0 0 2px rgba(200,22,30,.14)!important}',
    'input[type="checkbox"]:checked{background-color:var(--ax-red)!important;border-color:var(--ax-red)!important}',
    '.form-tabs .nav-link.active{color:var(--ax-red)!important;border-bottom-color:var(--ax-red)!important}',
    '.progress-bar{background-color:var(--ax-red)}',
    /* form sheet and list (Odoo look) */
    '[data-theme="light"]{--bg-color:#F3F4F6}',
    '[data-theme="light"] body,[data-theme="light"] .main-section,[data-theme="light"] .page-container{background-color:#F3F4F6!important}',
    '[data-theme="light"] .layout-main-section{border-radius:4px;box-shadow:0 1px 2px rgba(16,24,40,.06),0 2px 8px rgba(16,24,40,.05);border:1px solid #e8e9ec}',
    '[data-theme="light"] .form-layout{border-radius:4px}',
    '[data-theme="light"] .list-row-head{background:#f6f7f9!important;font-weight:600}',
    '[data-theme="light"] .list-row:hover,[data-theme="light"] .list-row-container:hover .list-row{background:#f8f9fb}',
    '.indicator-pill{border-radius:999px}',
    /* workspaces: modules are reached from the app bar / Hub */
    'body[data-route^="Workspaces"] .layout-side-section,body[data-route^="Workspaces"] .page-head .sidebar-toggle-btn{display:none!important}',
    /* Accutx Portal workspace: colourful home for portal customers */
    'body[data-route="Workspaces/Accutx Portal"],body[data-route="Workspaces/Accutx Portal"] .main-section,body[data-route="Workspaces/Accutx Portal"] .page-container{background:radial-gradient(circle at 90% 0%,rgba(200,22,30,.08),transparent 35%),radial-gradient(circle at 0% 100%,rgba(29,95,168,.10),transparent 40%),#f5f7fb!important}',
    'body[data-route="Workspaces/Accutx Portal"] .page-head{display:none!important}',
    'body[data-route="Workspaces/Accutx Portal"] .layout-main-section{background:transparent!important;border:0!important;box-shadow:none!important}',
    '#ax-portal-hero{position:relative;overflow:hidden;margin:18px 0 22px;padding:28px 32px;border-radius:18px;color:#fff;background:linear-gradient(120deg,#C8161E 0%,#8f1a3e 45%,#1d5fa8 100%);box-shadow:0 14px 34px rgba(143,26,62,.22)}',
    '#ax-portal-hero:after{content:"";position:absolute;width:260px;height:260px;right:-60px;top:-110px;border-radius:50%;background:rgba(255,255,255,.10);box-shadow:0 0 0 46px rgba(255,255,255,.05)}',
    '#ax-portal-hero h2{color:#fff;font-size:24px;font-weight:700;margin:0 0 6px;letter-spacing:-.01em;position:relative;z-index:1}',
    '#ax-portal-hero p{color:rgba(255,255,255,.86);margin:0 0 18px;font-size:14px;position:relative;z-index:1}',
    '#ax-portal-hero .ax-hero-btns{display:flex;flex-wrap:wrap;gap:10px;position:relative;z-index:1}',
    '#ax-portal-hero .ax-hero-btns a{display:inline-flex;align-items:center;gap:6px;padding:9px 16px;border-radius:10px;background:#fff;color:#8f1a3e!important;font-weight:600;font-size:13.5px;text-decoration:none!important;box-shadow:0 4px 12px rgba(0,0,0,.12)}',
    '#ax-portal-hero .ax-credits{position:absolute;right:32px;top:50%;transform:translateY(-50%);z-index:1;min-width:190px;padding:14px 18px;border-radius:14px;background:rgba(255,255,255,.14);border:1px solid rgba(255,255,255,.3);backdrop-filter:blur(4px);text-align:right}',
    '#ax-portal-hero .ax-credits .ax-cr-num{font-size:30px;font-weight:700;line-height:1.1;color:#fff}',
    '#ax-portal-hero .ax-credits .ax-cr-lbl{font-size:13px;font-weight:600;color:#fff;margin-top:2px}',
    '#ax-portal-hero .ax-credits .ax-cr-sub{font-size:12px;color:rgba(255,255,255,.8);margin-top:4px}',
    '#ax-portal-hero .ax-credits .ax-cr-split{display:flex;flex-direction:column;gap:2px;margin-top:8px;padding-top:8px;border-top:1px solid rgba(255,255,255,.3);font-size:12px;color:rgba(255,255,255,.9)}',
    '#ax-portal-hero .ax-credits.ax-low{background:#fff7e6;border-color:#f5c26b}',
    '#ax-portal-hero .ax-credits.ax-low .ax-cr-num,#ax-portal-hero .ax-credits.ax-low .ax-cr-lbl{color:#92400e}',
    '#ax-portal-hero .ax-credits.ax-low .ax-cr-sub,#ax-portal-hero .ax-credits.ax-low .ax-cr-split{color:#a16207;border-color:#f5c26b}',
    '#ax-portal-hero .ax-credits.ax-out{background:#fff;border-color:#fecaca}',
    '#ax-portal-hero .ax-credits.ax-out .ax-cr-num,#ax-portal-hero .ax-credits.ax-out .ax-cr-lbl{color:#b91c1c}',
    '#ax-portal-hero .ax-credits.ax-out .ax-cr-sub,#ax-portal-hero .ax-credits.ax-out .ax-cr-split{color:#991b1b;border-color:#fecaca}',
    '@media (min-width:768px){#ax-portal-hero{padding-right:260px!important}}',
    '@media (max-width:767px){#ax-portal-hero .ax-credits{position:static;transform:none;margin-top:16px;text-align:left}}',
    '#ax-portal-hero .ax-hero-btns a.ax-ghost{background:rgba(255,255,255,.16);color:#fff!important;box-shadow:none;border:1px solid rgba(255,255,255,.35)}',
    'body[data-route="Workspaces/Accutx Portal"] .ce-block .h4,body[data-route="Workspaces/Accutx Portal"] .ce-header{color:#0f172a}',
    'body[data-route="Workspaces/Accutx Portal"] .shortcut-widget-box{position:relative;min-height:92px;border-radius:14px!important;border:1px solid color-mix(in srgb,var(--axc,#C8161E) 22%,#fff)!important;background:linear-gradient(135deg,color-mix(in srgb,var(--axc,#C8161E) 10%,#fff) 0%,#fff 70%)!important;box-shadow:0 2px 6px rgba(16,24,40,.05)!important;padding:16px 16px 16px 76px!important;transition:transform .15s,box-shadow .15s}',
    'body[data-route="Workspaces/Accutx Portal"] .shortcut-widget-box:hover{transform:translateY(-2px);box-shadow:0 10px 24px color-mix(in srgb,var(--axc,#C8161E) 24%,transparent)!important}',
    'body[data-route="Workspaces/Accutx Portal"] .shortcut-widget-box .ax-sc-ico{position:absolute;left:16px;top:50%;transform:translateY(-50%);width:46px;height:46px;border-radius:12px;display:flex;align-items:center;justify-content:center;color:#fff;background:linear-gradient(145deg,color-mix(in srgb,var(--axc) 75%,#fff),var(--axc));box-shadow:0 6px 14px color-mix(in srgb,var(--axc) 32%,transparent)}',
    'body[data-route="Workspaces/Accutx Portal"] .shortcut-widget-box{display:flex!important;flex-direction:row!important;align-items:center!important}',
    'body[data-route="Workspaces/Accutx Portal"] .shortcut-widget-box .widget-head{width:100%;align-items:center}',
    'body[data-route="Workspaces/Accutx Portal"] .shortcut-widget-box .widget-title{font-size:15px;font-weight:600;color:#0f172a}',
    'body[data-route="Workspaces/Accutx Portal"] .shortcut-widget-box .indicator-pill{background:color-mix(in srgb,var(--axc) 14%,#fff)!important;color:var(--axc)!important;font-weight:600}',
    'body[data-route="Workspaces/Accutx Portal"] .shortcut-widget-box .widget-control svg{--icon-stroke:var(--axc)}',
    /* Hub = Odoo home screen */
    'body[data-route="Workspaces/AccuTx Hub"] .page-head{display:none!important}',
    'body[data-route="Workspaces/AccuTx Hub"],body[data-route="Workspaces/AccuTx Hub"] .main-section,body[data-route="Workspaces/AccuTx Hub"] .page-container{background:linear-gradient(160deg,#fbf3f3 0%,#f4f5f8 45%,#eef1f6 100%) fixed!important}',
    'body[data-route="Workspaces/AccuTx Hub"] .layout-main-section{background:transparent!important;border:0!important;box-shadow:none!important}'
  ];
  var s = document.getElementById("ax-desk-theme");
  if (!s) { s = document.createElement("style"); s.id = "ax-desk-theme"; document.head.appendChild(s); }
  s.textContent = css.join("\n");

  // ---------- current app ----------
  function appForRoute() {
    if (PORTAL_MODE) return { app: PORTAL_APP };
    var r = frappe.get_route ? frappe.get_route() : [];
    if (!r || !r.length) return { app: null };
    if (r[0] === "Workspaces") {
      var top = topOf(r[r.length - 1]);
      return { app: byWs[top] || null, home: !byWs[top] };
    }
    if (r[0] === "query-report") return { app: byRoute["query-report/" + r[1]] || undefined };
    var dt = r[1];
    if (dt && ["Form", "List", "Tree", "Report", "print", "Kanban", "Calendar", "Gantt", "dashboard-view", "Image"].indexOf(r[0]) !== -1) {
      if (DT_APP[dt]) return { app: byId[DT_APP[dt]] };
      if (byRoute[slug(dt)]) return { app: byRoute[slug(dt)] };
      var meta = window.locals && locals.DocType && locals.DocType[dt];
      if (meta && byMod[meta.module]) return { app: byMod[meta.module] };
    }
    return { app: undefined }; // unknown: keep the last app
  }

  // ---------- app bar ----------
  var bar = null;
  function closeAll() { if (bar) bar.querySelectorAll(".ax-m.open").forEach(function (m) { m.classList.remove("open"); }); }
  function mk(tag, cls, txt) { var e = document.createElement(tag); if (cls) e.className = cls; if (txt != null) e.textContent = txt; return e; }
  function linkTo(label, route, cls) {
    var a = mk("a", cls, __(label));
    a.href = hrefOf(route);
    a.addEventListener("click", function (e) {
      if (e.ctrlKey || e.metaKey || e.shiftKey) return;
      e.preventDefault(); closeAll(); go(route);
    });
    return a;
  }
  function ensureBar() {
    // the theme block runs again each time a workspace opens: reuse the bar that is already there
    var found = document.querySelectorAll("#ax-appbar");
    for (var i = 1; i < found.length; i++) found[i].parentNode.removeChild(found[i]);
    if (found.length) { bar = found[0]; return bar; }
    var brand = document.querySelector(".navbar .navbar-home") || document.querySelector(".navbar .navbar-brand");
    if (!brand) return null;
    bar = mk("div"); bar.id = "ax-appbar";
    var apps = mk("button", "ax-apps"); apps.title = __("Apps");
    apps.innerHTML = '<svg viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><circle cx="5" cy="5" r="2"/><circle cx="12" cy="5" r="2"/><circle cx="19" cy="5" r="2"/><circle cx="5" cy="12" r="2"/><circle cx="12" cy="12" r="2"/><circle cx="19" cy="12" r="2"/><circle cx="5" cy="19" r="2"/><circle cx="12" cy="19" r="2"/><circle cx="19" cy="19" r="2"/></svg>';
    apps.addEventListener("click", function (e) { e.preventDefault(); closeAll(); frappe.set_route("Workspaces", PORTAL_MODE ? PORTAL_WS : HUB); });
    bar.appendChild(apps);
    var name = mk("a", "ax-name"); bar.appendChild(name);
    var menus = mk("div", "ax-menus"); bar.appendChild(menus);
    brand.parentNode.insertBefore(bar, brand.nextSibling);
    document.body.classList.add("ax-odoo");
    if (!window.__axDocClose) {
      window.__axDocClose = true;
      document.addEventListener("click", function (e) { if (!e.target.closest || !e.target.closest("#ax-appbar .ax-m")) closeAll(); });
      document.addEventListener("keydown", function (e) { if (e.key === "Escape") closeAll(); });
    }
    return bar;
  }
  function renderBar(app) {
    var b = ensureBar(); if (!b) return;
    var name = b.querySelector(".ax-name"), menus = b.querySelector(".ax-menus");
    if (b.__app === (app ? app.id : "home")) return;
    b.__app = app ? app.id : "home";
    menus.innerHTML = "";
    if (!app) { name.textContent = "AccuTx"; name.href = "/app/accutx-hub"; name.onclick = function (e) { e.preventDefault(); frappe.set_route("Workspaces", HUB); }; return; }
    name.textContent = __(app.title);
    name.href = hrefOf("Workspaces/" + app.ws);
    name.onclick = function (e) { if (e.ctrlKey || e.metaKey) return; e.preventDefault(); closeAll(); frappe.set_route("Workspaces", app.ws); };
    app.menus.forEach(function (m) {
      if (!Array.isArray(m[1])) { menus.appendChild(linkTo(m[0], m[1], "ax-flat")); return; }
      var w = mk("div", "ax-m");
      var btn = mk("button", null, __(m[0]));
      btn.addEventListener("click", function (e) {
        e.preventDefault(); e.stopPropagation();
        var open = w.classList.contains("open"); closeAll(); if (!open) w.classList.add("open");
      });
      btn.addEventListener("mouseenter", function () { if (b.querySelector(".ax-m.open") && !w.classList.contains("open")) { closeAll(); w.classList.add("open"); } });
      var dd = mk("div", "ax-dd");
      m[1].forEach(function (x) { if (x === "-") dd.appendChild(mk("div", "ax-sep")); else dd.appendChild(linkTo(x[0], x[1])); });
      w.appendChild(btn); w.appendChild(dd); menus.appendChild(w);
    });
  }
  // Odoo-style breadcrumb in the control panel: "Sales Orders / SO-0001"
  function crumb() {
    var r = frappe.get_route ? frappe.get_route() : [];
    var page = frappe.container && frappe.container.page;
    if (!page || r[0] !== "Form" || !r[1]) return;
    var area = page.querySelector(".page-head .title-area") || page.querySelector(".page-head .page-title");
    if (!area || area.querySelector(".ax-crumb")) return;
    var dt = r[1], a = mk("a", "ax-crumb", __(dt));
    a.href = "/app/" + slug(dt);
    a.addEventListener("click", function (e) { if (e.ctrlKey || e.metaKey) return; e.preventDefault(); frappe.set_route("List", dt); });
    var sep = mk("span", "ax-crumb-sep", "/");
    var holder = mk("span"); holder.style.cssText = "display:inline-flex;align-items:center;margin-right:2px;font-size:var(--text-lg,16px)";
    holder.appendChild(a); holder.appendChild(sep);
    var title = area.querySelector(".title-text") || area.firstElementChild;
    if (title && title.parentNode) { title.parentNode.insertBefore(holder, title); var row = title.parentNode; if (getComputedStyle(row).display !== "flex") row.style.display = "flex"; row.style.alignItems = "center"; }
  }

  // ---------- Accutx Portal workspace: hero banner + coloured shortcut tiles ----------
  var SC = {
    "Sales Invoice": ["#1D4ED8", I.accounts], "Purchase Invoice": ["#C2410C", I.buying],
    "Item": ["#0E7490", I.stock], "Customer": ["#15803D", I.users], "Supplier": ["#7E22CE", I.users],
    "Micro Vista Settings": ["#334155", I.settings], "Sales Invoice Series": ["#475569", I.settings], "Inbound E-Invoice": ["#BE185D", I.integ],
    "Inbound E-Invoices": ["#BE185D", I.integ], "Needs Review": ["#A16207", I.integ], "Reconciliation": ["#0F766E", I.accounts]
  };
  var CYCLE = ["#1D4ED8", "#C2410C", "#0E7490", "#15803D", "#7E22CE", "#BE185D", "#A16207", "#0F766E"];
  function portalHome() {
    var r = (frappe.get_route && frappe.get_route()) || [];
    if (r[0] !== "Workspaces" || r[r.length - 1] !== PORTAL_WS) return;
    var page = frappe.container && frappe.container.page; if (!page) return;
    var main = page.querySelector(".layout-main-section"); if (!main) return;
    if (!main.querySelector("#ax-portal-hero")) {
      var u = (frappe.boot.user && (frappe.boot.user.first_name || frappe.boot.user.full_name)) || frappe.session.user_fullname || "";
      var co = frappe.defaults && frappe.defaults.get_user_default && frappe.defaults.get_user_default("Company");
      var h = mk("div"); h.id = "ax-portal-hero";
      var t = mk("h2", null, u ? __("Welcome, {0}", [u]) : __("Welcome")); h.appendChild(t);
      h.appendChild(mk("p", null, co ? __("E-invoicing for {0}", [co]) : __("Your e-invoicing workspace")));
      var btns = mk("div", "ax-hero-btns");
      if (canSell) btns.appendChild(linkTo("+ New Sales Invoice", "sales-invoice/new"));
      if (canBuy) btns.appendChild(linkTo("+ New Purchase Invoice", "purchase-invoice/new"));
      if (canSell) btns.appendChild(linkTo("Customers", "customer", "ax-ghost"));
      h.appendChild(btns);
      main.insertBefore(h, main.firstChild);
      portalHome.creditsAt = 0;
    }
    portalCredits(main.querySelector("#ax-portal-hero"));
    var tiles = main.querySelectorAll(".shortcut-widget-box");
    if (!tiles.length) { // shortcuts render after the workspace loads: try again shortly
      portalHome.tries = (portalHome.tries || 0) + 1;
      if (portalHome.tries < 20) setTimeout(portalHome, 250);
      return;
    }
    portalHome.tries = 0;
    tiles.forEach(function (w, i) {
      if (w.querySelector(".ax-sc-ico")) return;
      var lbl = w.getAttribute("aria-label") || (w.querySelector(".widget-title") || {}).textContent || "";
      var m = SC[String(lbl).trim()] || [CYCLE[i % CYCLE.length], I.tools];
      w.style.setProperty("--axc", m[0]);
      var ic = mk("span", "ax-sc-ico"); ic.innerHTML = window.AX_ICON(m[1], 22);
      w.insertBefore(ic, w.firstChild);
    });
  }

  // E-invoice credits card in the banner (refreshed at most every 30 s while the workspace is open)
  function portalCredits(h) {
    if (!h || Date.now() - (portalHome.creditsAt || 0) < 30000) return;
    portalHome.creditsAt = Date.now();
    var co = frappe.defaults && frappe.defaults.get_user_default && frappe.defaults.get_user_default("Company");
    frappe.call({ method: "accutx_portal.einvoice.credits.get_credits", type: "GET", freeze: false, args: co ? { company: co } : {},
      callback: function (r) {
        var c = r && r.message; var box = h.querySelector(".ax-credits");
        if (!c) { if (box) box.remove(); return; }
        if (!box) { box = mk("div", "ax-credits"); h.appendChild(box); }
        box.className = "ax-credits" + (c.remaining <= 0 ? " ax-out" : (c.remaining <= Math.max(30, c.total * 0.1) ? " ax-low" : ""));
        box.innerHTML = "";
        box.appendChild(mk("div", "ax-cr-num", String(c.remaining)));
        box.appendChild(mk("div", "ax-cr-lbl", __("E-invoice credits left")));
        box.appendChild(mk("div", "ax-cr-sub", c.remaining <= 0 ? __("Sending paused. Contact Accutx to top up.")
          : __("{0} used of {1}", [c.used, c.total])));
        // what the used credits went on; the inbound number is Micro Vista's own count
        var split = mk("div", "ax-cr-split");
        split.appendChild(mk("span", null, __("Sales Invoices: {0}", [c.sales || 0])));
        split.appendChild(mk("span", null, __("Inbound Invoices: {0}", [c.inbound_checked ? (c.inbound || 0) : "…"])));
        if (c.inbound_checked) split.title = __("Inbound count from Micro Vista, checked {0}", [frappe.datetime.str_to_user(c.inbound_checked)]);
        box.appendChild(split);
      },
      error: function () {} });
  }

  function apply() {
    var res = appForRoute();
    var app = res.app;
    if (app === undefined) app = window.__axApp !== undefined ? window.__axApp : null;
    window.__axApp = app;
    try { renderBar(app); } catch (e) { console.warn("[AccuTx] app bar", e); }
    try { crumb(); } catch (e) {}
    try { portalHome(); } catch (e) { console.warn("[AccuTx] portal home", e); }
  }
  apply();
  if (!window.__axHooked && frappe.router && frappe.router.on) {
    window.__axHooked = true;
    frappe.router.on("change", function () { closeAll(); apply(); setTimeout(apply, 400); setTimeout(apply, 1200); });
  }
});
