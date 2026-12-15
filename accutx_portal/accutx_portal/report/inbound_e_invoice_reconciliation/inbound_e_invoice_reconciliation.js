frappe.query_reports["Inbound E-Invoice Reconciliation"] = {
  filters: [
    { fieldname: "company", label: __("Company"), fieldtype: "Link", options: "Company", default: frappe.defaults.get_user_default("Company") },
    { fieldname: "from_date", label: __("From Date"), fieldtype: "Date", default: frappe.datetime.add_months(frappe.datetime.get_today(), -1) },
    { fieldname: "to_date", label: __("To Date"), fieldtype: "Date", default: frappe.datetime.get_today() },
    { fieldname: "supplier", label: __("Supplier"), fieldtype: "Link", options: "Supplier" },
    { fieldname: "recon_status", label: __("Reconciliation Status"), fieldtype: "Select",
      options: "\nMatched\nDraft Purchase Invoice\nAmount Mismatch\nMissing in ERPNext\nNo E-Invoice Received" },
    { fieldname: "tolerance", label: __("Amount Tolerance"), fieldtype: "Float", default: 0.05 },
    { fieldname: "show_pi_without_einvoice", label: __("Show Purchase Invoices without E-Invoice"), fieldtype: "Check", default: 1 },
    { fieldname: "include_ignored", label: __("Include Ignored E-Invoices"), fieldtype: "Check", default: 0 }
  ],

  onload(report) {
    const R = frappe.query_reports["Inbound E-Invoice Reconciliation"];
    report.page.add_inner_button(__("Link all bill-no matches"), () => R.link_suggested(report));
    $(report.page.wrapper).off("click.einvmatch").on("click.einvmatch", ".einv-match-btn", function (e) {
      e.preventDefault();
      e.stopPropagation();
      const key = $(this).attr("data-key");
      const row = (report.data || []).find((r) => (r.inbound_einvoice || r.purchase_invoice) === key);
      if (!row) return;
      if (row.action === "Unmatch") R.unmatch(report, row);
      else if (row.inbound_einvoice) R.match_inbound(report, row);
      else R.match_pi(report, row);
    });
  },

  call_match(args, done) {
    frappe.call({ method: "accutx_portal.einvoice.inbound.match_purchase_invoice", args, freeze: true }).then((r) => done && done(r.message));
  },

  amounts_html(e, p) {
    const fmt = (v) => (v === undefined || v === null ? "-" : format_currency(v, "AED"));
    const d = (a, b) => (a === undefined || b === undefined ? "" : flt(a - b, 2));
    const cell = (v) => `<td style="text-align:right;${v && Math.abs(v) > 0.005 ? "color:#C8161E;font-weight:600" : ""}">${v === "" ? "" : fmt(v)}</td>`;
    const line = (l, a, b) => `<tr><td>${l}</td><td style="text-align:right">${fmt(a)}</td><td style="text-align:right">${fmt(b)}</td>${cell(d(a, b))}</tr>`;
    return `<table class="table table-bordered table-sm" style="margin-top:8px"><thead><tr><th></th><th style="text-align:right">E-Invoice</th><th style="text-align:right">Purchase Invoice</th><th style="text-align:right">Difference</th></tr></thead><tbody>
      ${line("Net", e.net, p.net)}${line("VAT", e.vat, p.vat)}${line("Total", e.total, p.total)}</tbody></table>`;
  },

  async pi_amounts(name) {
    if (!name) return {};
    const r = await frappe.db.get_value("Purchase Invoice", name, ["net_total", "total_taxes_and_charges", "grand_total", "is_return", "bill_no", "supplier", "docstatus"]);
    const v = r.message || {};
    const s = v.is_return ? -1 : 1;
    return { net: flt(v.net_total) * s, vat: flt(v.total_taxes_and_charges) * s, total: flt(v.grand_total) * s, bill_no: v.bill_no, supplier: v.supplier, docstatus: v.docstatus };
  },

  match_inbound(report, row) {
    const R = this;
    const company = report.get_filter_value("company");
    const e = { net: row.einv_net, vat: row.einv_vat, total: row.einv_total };
    const d = new frappe.ui.Dialog({
      title: __("Match {0} to a Purchase Invoice", [row.inbound_einvoice]),
      fields: [
        { fieldtype: "HTML", fieldname: "info", options: `<p>Supplier invoice <b>${frappe.utils.escape_html(row.invoice_number || "")}</b> from <b>${frappe.utils.escape_html(row.supplier || "")}</b> (TRN ${frappe.utils.escape_html(row.seller_trn || "-")})</p>` },
        { fieldtype: "Link", fieldname: "purchase_invoice", label: __("Purchase Invoice"), options: "Purchase Invoice", reqd: 1,
          default: row.purchase_invoice || "",
          get_query: () => ({ filters: [["company", "=", company], ["docstatus", "<", 2], ["custom_inbound_einvoice", "is", "not set"],
                                        ["is_return", "=", row.invoice_type === "Credit Note" ? 1 : 0]] }),
          onchange: async () => {
            const p = await R.pi_amounts(d.get_value("purchase_invoice"));
            d.fields_dict.compare.$wrapper.html(p.total === undefined ? "" :
              `<p>Supplier ${frappe.utils.escape_html(p.supplier || "")}, bill no ${frappe.utils.escape_html(p.bill_no || "-")}, ${p.docstatus ? "submitted" : "draft"}</p>` + R.amounts_html(e, p));
          } },
        { fieldtype: "HTML", fieldname: "compare" }
      ],
      primary_action_label: __("Match"),
      primary_action(v) {
        R.call_match({ name: row.inbound_einvoice, purchase_invoice: v.purchase_invoice, action: "match" }, () => {
          d.hide();
          frappe.show_alert({ message: __("Matched {0} to {1}", [row.inbound_einvoice, v.purchase_invoice]), indicator: "green" });
          report.refresh();
        });
      }
    });
    d.show();
    if (row.purchase_invoice) d.fields_dict.purchase_invoice.df.onchange();
  },

  match_pi(report, row) {
    const R = this;
    const company = report.get_filter_value("company");
    const p = { net: row.pi_net, vat: row.pi_vat, total: row.pi_total };
    const d = new frappe.ui.Dialog({
      title: __("Match {0} to an inbound e-invoice", [row.purchase_invoice]),
      fields: [
        { fieldtype: "HTML", fieldname: "info", options: `<p>Supplier <b>${frappe.utils.escape_html(row.supplier || "")}</b>, bill no <b>${frappe.utils.escape_html(row.bill_no || "-")}</b></p>` },
        { fieldtype: "Link", fieldname: "inbound", label: __("Inbound E-Invoice"), options: "Inbound E-Invoice", reqd: 1,
          get_query: () => ({ filters: [["company", "=", company], ["purchase_invoice", "is", "not set"], ["status", "!=", "Ignored"]] }),
          onchange: async () => {
            const n = d.get_value("inbound");
            if (!n) return d.fields_dict.compare.$wrapper.html("");
            const r = await frappe.db.get_value("Inbound E-Invoice", n, ["invoice_number", "seller_name", "net_total", "tax_total", "grand_total"]);
            const v = r.message || {};
            d.fields_dict.compare.$wrapper.html(`<p>Supplier invoice ${frappe.utils.escape_html(v.invoice_number || "")} from ${frappe.utils.escape_html(v.seller_name || "")}</p>` +
              R.amounts_html({ net: flt(v.net_total), vat: flt(v.tax_total), total: flt(v.grand_total) }, p));
          } },
        { fieldtype: "HTML", fieldname: "compare" }
      ],
      primary_action_label: __("Match"),
      primary_action(v) {
        R.call_match({ name: v.inbound, purchase_invoice: row.purchase_invoice, action: "match" }, () => {
          d.hide();
          frappe.show_alert({ message: __("Matched {0} to {1}", [v.inbound, row.purchase_invoice]), indicator: "green" });
          report.refresh();
        });
      }
    });
    d.show();
  },

  unmatch(report, row) {
    frappe.confirm(__("Remove the match between {0} and {1}? Neither document is deleted.", [row.inbound_einvoice, row.purchase_invoice]), () => {
      this.call_match({ name: row.inbound_einvoice, action: "unmatch" }, () => {
        frappe.show_alert({ message: __("Unmatched {0}", [row.inbound_einvoice]), indicator: "orange" });
        report.refresh();
      });
    });
  },

  link_suggested(report) {
    const rows = (report.data || []).filter((r) => r.inbound_einvoice && r.purchase_invoice && !r.is_linked
      && !/purchase invoices found/.test(r.issues || ""));
    if (!rows.length) {
      frappe.msgprint(__("No unlinked bill-number matches in this view."));
      return;
    }
    frappe.confirm(__("Link {0} e-invoice(s) to the Purchase Invoice with the same supplier and bill number?", [rows.length]), async () => {
      let ok = 0, failed = [];
      for (const r of rows) {
        try {
          await frappe.call({ method: "accutx_portal.einvoice.inbound.match_purchase_invoice", args: { name: r.inbound_einvoice, purchase_invoice: r.purchase_invoice, action: "match" } });
          ok++;
        } catch (e) {
          failed.push(r.inbound_einvoice);
        }
      }
      frappe.msgprint(__("Linked {0}.", [ok]) + (failed.length ? " " + __("Failed: {0}", [failed.join(", ")]) : ""));
      report.refresh();
    });
  },

  formatter(value, row, column, data, default_formatter) {
    if (column.fieldname === "action" && data && data.action) {
      const cls = data.action === "Unmatch" ? "btn-default" : "btn-primary";
      return `<button class="btn btn-xs ${cls} einv-match-btn" data-key="${frappe.utils.escape_html(data.inbound_einvoice || data.purchase_invoice || "")}">${__(data.action)}</button>`;
    }
    value = default_formatter(value, row, column, data);
    if (!data) return value;
    if (column.fieldname === "recon_status") {
      const c = { "Matched": "#15803D", "Draft Purchase Invoice": "#1D4ED8", "Amount Mismatch": "#C8161E",
                  "Missing in ERPNext": "#C2410C", "No E-Invoice Received": "#6B7280" }[data.recon_status] || "inherit";
      value = `<span style="color:${c};font-weight:600">${value}</span>`;
    }
    if (/_diff$/.test(column.fieldname) && Math.abs(data[column.fieldname] || 0) > 0.005) {
      value = `<span style="color:#C8161E;font-weight:600">${value}</span>`;
    }
    return value;
  }
};
