# Accutx Hub branding (accutxhub.frappe.cloud)

Adapted from the "Accutx Hub" package built for accutxerp.frappe.cloud (27 Nov 2026 version).

## What lives where

| Piece | Where | How it gets to the site |
|---|---|---|
| Desk theme: red app bar, apps button, Odoo-style menus, breadcrumb, buttons/forms, app list (`window.AX_APPS`) | `accutx_portal/public/js/accutx_desk_theme.js` | `app_include_js` in `hooks.py`; loads on every desk page after a Frappe Cloud deploy |
| AccuTx Hub home screen (app icons + search) | `branding/hub/accutx-hub-modules.{html,css,js}` | Custom HTML Block **AccuTx Hub Modules** on Workspace **AccuTx Hub** (module Setup, sequence 0.5) |
| Login page (brand panel, card, signup link) | `branding/login-head-html.html` | Website Settings → Head HTML |
| Customer signup page (`/customer-signup/new`: brand panel with 4 steps, gradient header, coloured fields) | `branding/signup-head-html.part.html` | Appended after the login part in the same Head HTML field |
| Logos | `branding/assets/*.png` | Files `/files/accutx-logo-full.png`, `/files/accutx-mark.png`; Website Settings App Logo + Favicon |

Changes from the original package:
- The theme is loaded by the app instead of a hidden Custom HTML Block, so it also applies on direct links (the package's main limit).
- A new **E-Invoicing Portal** app (workspace *Accutx Portal*) is first in the app list. Users with Portal Sales User or Portal Purchase User and without System Manager only ever see this app: the apps button opens *Accutx Portal*, and the Purchases menu shows only for Portal Purchase User.
- The AccuTx Hub workspace uses module *Setup*, which the "Accutx Portal Only" module profile blocks, so portal users never see it.
- Login wording is for the e-invoicing portal (app name "Accutx Hub") and adds a "New customer? Create your account" link to `/customer-signup/new`.

## Undo
- Theme: remove the `app_include_js` line from `hooks.py` and redeploy.
- Hub: delete Workspace **AccuTx Hub** and Custom HTML Block **AccuTx Hub Modules**.
- Login: clear Website Settings → Head HTML, App Logo and Favicon; set App Name back to "Frappe".
- Files: delete `/files/accutx-logo-full.png` and `/files/accutx-mark.png`.
