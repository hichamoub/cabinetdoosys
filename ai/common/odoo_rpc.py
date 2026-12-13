"""Client JSON-RPC Odoo minimal (authentification par clé API ou mot de passe), commun aux services IA du cabinet."""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any


class OdooRPCError(RuntimeError):
    pass


class OdooClient:
    def __init__(self, url: str | None = None, db: str | None = None, login: str | None = None,
                 api_key: str | None = None, timeout: int = 60):
        self.url = (url or os.environ.get("ODOO_URL", "http://odoo:8069")).rstrip("/")
        self.db = db or os.environ.get("ODOO_DB", "")
        self.login = login or os.environ.get("ODOO_LOGIN", "cab-ai")
        self.api_key = api_key or os.environ.get("ODOO_API_KEY", "")
        self.timeout = timeout
        self._uid: int | None = None

    def _call(self, service: str, method: str, *args: Any) -> Any:
        payload = {"jsonrpc": "2.0", "method": "call", "id": 1,
                   "params": {"service": service, "method": method, "args": list(args)}}
        # Odoo 20 : avec plusieurs bases, l'en-tête X-Odoo-Database désigne la base (sinon /jsonrpc répond 404).
        headers = {"Content-Type": "application/json", "User-Agent": "doo6-cab-ai"}
        if self.db:
            headers["X-Odoo-Database"] = self.db
        req = urllib.request.Request(f"{self.url}/jsonrpc", data=json.dumps(payload).encode(), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read())
        except urllib.error.URLError as e:
            raise OdooRPCError(f"Odoo injoignable ({self.url}) : {e}") from e
        if data.get("error"):
            err = data["error"].get("data", {})
            raise OdooRPCError(err.get("message") or data["error"].get("message") or str(data["error"]))
        return data.get("result")

    def version(self) -> dict:
        return self._call("common", "version")

    def databases(self) -> list[str]:
        return sorted(self._call("db", "list") or [])

    @property
    def uid(self) -> int:
        if self._uid is None:
            if not self.db or not self.api_key:
                raise OdooRPCError("ODOO_DB et ODOO_API_KEY requis")
            uid = self._call("common", "authenticate", self.db, self.login, self.api_key, {})
            if not uid:
                raise OdooRPCError(f"Authentification refusée pour {self.login} sur {self.db}")
            self._uid = uid
        return self._uid

    def execute(self, model: str, method: str, *args: Any, **kwargs: Any) -> Any:
        return self._call("object", "execute_kw", self.db, self.uid, self.api_key, model, method, list(args), kwargs)

    def search_read(self, model: str, domain: list, fields: list[str], **kw: Any) -> list[dict]:
        return self.execute(model, "search_read", domain, fields=fields, **kw)

    def module_installed(self, name: str) -> bool:
        return bool(self.search_read("ir.module.module", [("name", "=", name), ("state", "=", "installed")], ["id"], limit=1))
