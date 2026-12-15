// AccuTx Hub: Odoo-style home screen with role-based app icons (added by Claude)
// The app list (names, colours, icons, roles, menus) lives in the "Accutx Desk Theme" block as window.AX_APPS.
// To change who sees an app, edit its "roles" there. System Manager / Administrator see every app.
(function () {
  var R = root_element;
  function $(s) { return R.querySelector(s); }
  var tries = 0;
  (function wait() {
    if (window.AX_APPS && window.AX_ICON && window.AX_GO) return start();
    if (tries++ < 100) return setTimeout(wait, 50);
    $(".empty").textContent = "The app list could not be loaded. Please reload the page.";
    $(".empty").hidden = false;
  })();

  function start() {
    var ADMIN = ["System Manager", "Administrator"];
    var myRoles = (frappe.user_roles || (frappe.boot && frappe.boot.user && frappe.boot.user.roles) || []);
    function hasRole(list) { for (var i = 0; i < list.length; i++) if (myRoles.indexOf(list[i]) !== -1) return true; return false; }
    var isAdmin = frappe.session.user === "Administrator" || hasRole(ADMIN);
    var WS = (frappe.boot && frappe.boot.allowed_workspaces) || [];
    var wsOk = {}; WS.forEach(function (w) { wsOk[w.name] = 1; wsOk[w.title] = 1; });
    var apps = window.AX_APPS.filter(function (a) {
      if (!(isAdmin || hasRole(a.roles))) return false;
      if (WS.length && !wsOk[a.ws]) return false; // module blocked for this user or not installed
      return true;
    });
    function esc(s) { var d = document.createElement("div"); d.textContent = s == null ? "" : String(s); return d.innerHTML; }
    function slug(x) { return String(x || "").toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, ""); }

    // app icons
    var box = $(".apps");
    apps.forEach(function (a) {
      var el = document.createElement("a");
      el.className = "app"; el.href = "/app/" + slug(a.ws); el.setAttribute("data-id", a.id);
      el.style.setProperty("--c", a.c);
      el.innerHTML = '<span class="ico">' + window.AX_ICON(a.icon, 32) + '</span><span class="lbl">' + esc(__(a.title)) + "</span>";
      el.addEventListener("click", function (e) {
        if (e.ctrlKey || e.metaKey || e.shiftKey) return;
        e.preventDefault(); frappe.set_route("Workspaces", a.ws);
      });
      box.appendChild(el);
    });
    if (!apps.length) $(".empty").hidden = false;

    // search: apps by name, plus every menu entry ("Sales / Orders / Quotations")
    var entries = [];
    apps.forEach(function (a) {
      a.menus.forEach(function (m) {
        if (Array.isArray(m[1])) m[1].forEach(function (x) { if (x !== "-") entries.push({ app: a, path: [a.title, m[0]], label: x[0], route: x[1] }); });
        else entries.push({ app: a, path: [a.title], label: m[0], route: m[1] });
      });
    });
    var hits = $(".hits"), q = $(".q"), sel = 0, cur = [];
    function render() {
      var t = q.value.trim().toLowerCase();
      R.querySelectorAll(".app").forEach(function (el) {
        var a = apps.filter(function (x) { return x.id === el.getAttribute("data-id"); })[0];
        el.style.display = !t || __(a.title).toLowerCase().indexOf(t) !== -1 ? "" : "none";
      });
      if (!t) { hits.hidden = true; cur = []; return; }
      cur = entries.filter(function (e) {
        return (__(e.label) + " " + e.path.join(" ")).toLowerCase().indexOf(t) !== -1;
      }).slice(0, 10);
      sel = 0;
      if (!cur.length) { hits.hidden = true; return; }
      hits.innerHTML = cur.map(function (e, i) {
        return '<a class="hit' + (i === 0 ? " on" : "") + '" data-i="' + i + '" style="--c:' + e.app.c + '"><span class="dot">' + window.AX_ICON(e.app.icon, 14) +
          '</span><span><span class="path">' + esc(e.path.map(function (p) { return __(p); }).join(" / ")) + " / </span>" + esc(__(e.label)) + "</span></a>";
      }).join("");
      hits.hidden = false;
    }
    function open(i) { var e = cur[i]; if (e) window.AX_GO(e.route); }
    q.addEventListener("input", render);
    q.addEventListener("keydown", function (e) {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        if (!cur.length) return;
        e.preventDefault();
        sel = (sel + (e.key === "ArrowDown" ? 1 : cur.length - 1)) % cur.length;
        R.querySelectorAll(".hit").forEach(function (h, i) { h.classList.toggle("on", i === sel); });
      } else if (e.key === "Enter") {
        e.preventDefault();
        if (cur.length) open(sel);
        else { var first = R.querySelector('.app:not([style*="none"])'); if (first) first.click(); }
      } else if (e.key === "Escape") { q.value = ""; render(); }
    });
    hits.addEventListener("click", function (e) {
      var h = e.target.closest(".hit"); if (!h) return;
      e.preventDefault(); open(+h.getAttribute("data-i"));
    });
  }
})();
