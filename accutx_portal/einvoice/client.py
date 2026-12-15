"""Thin Micro Vista API client, one per company's Micro Vista Settings.

Keys are only ever sent in request headers/body; they are never logged.
"""

import frappe
import requests

TIMEOUT = 60


class MicroVistaError(Exception):
    def __init__(self, status_code, text):
        self.status_code = status_code or 0
        self.text = (text or "")[:1500] or "No response (network error)"
        super().__init__(f"HTTP {self.status_code}: {self.text}")


def enabled_settings():
    return frappe.get_all(
        "Micro Vista Settings",
        filters={"enabled": 1},
        pluck="name",
    )


class MicroVistaClient:
    def __init__(self, settings):
        self.st = settings
        self.base = (settings.base_url or "").rstrip("/")
        self.ver = settings.api_version or "1"
        self.api_secret = settings.get_password("api_secret", raise_exception=False)
        self.secret_key = settings.get_password("secret_key", raise_exception=False)
        self._token = None

    @property
    def ready(self):
        return bool(self.st.enabled and self.base and self.st.tin and self.st.client_code
                    and self.api_secret and self.secret_key)

    def _post(self, path, json=None, params=None, headers=None):
        try:
            r = requests.post(self.base + path, json=json, params=params, headers=headers, timeout=TIMEOUT)
        except requests.RequestException:
            raise MicroVistaError(0, None)
        if r.status_code >= 400:
            raise MicroVistaError(r.status_code, r.text)
        try:
            return r.json()
        except ValueError:
            return r.text

    def token(self):
        # Response shape is not documented; this search is what worked on accutxerp.
        if self._token:
            return self._token
        tr = self._post(
            "/api/auth/generate-authtoken",
            json={"tin": self.st.tin, "secretKey": self.secret_key, "apiSecret": self.api_secret},
            headers={"Content-Type": "application/json", "Accept": "application/json"},
        )
        cands = [tr, tr.get("data"), tr.get("result"), tr.get("Data")] if isinstance(tr, dict) else [tr]
        for c in cands:
            if isinstance(c, dict):
                for k, v in c.items():
                    if "token" in k.lower() and isinstance(v, str) and len(v) > 20:
                        self._token = v
                        return v
            elif isinstance(c, str) and len(c) > 20:
                self._token = c
                return c
        return None

    def headers(self):
        h = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "x-apiSecret": self.api_secret,
            "x-secretKey": self.secret_key,
            "x-clientCode": self.st.client_code,
        }
        tok = self.token()
        if tok:
            h["Authorization"] = "Bearer " + tok
        return h

    def einvoice(self, endpoint, json=None, params=None):
        return self._post(f"/api/einvoice/v{self.ver}/{endpoint}", json=json, params=params, headers=self.headers())
