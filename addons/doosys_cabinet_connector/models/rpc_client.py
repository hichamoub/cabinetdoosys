"""Client JSON-RPC minimal vers un Odoo 16 → 20 (sans dépendance externe)."""
import json
import logging
import urllib.error
import urllib.request

_logger = logging.getLogger(__name__)


class RPCError(Exception):
    pass


class OdooClient:
    def __init__(self, url, db, login, password, timeout=180):
        self.url = url.rstrip('/')
        self.db = db
        self.login = login
        self.password = password
        self.timeout = timeout
        self._uid = None
        self._version = None
        self._fields_cache = {}

    # -- transport ---------------------------------------------------------------------------------------------------
    def _call(self, service, method, *args):
        payload = {"jsonrpc": "2.0", "method": "call", "id": 1,
                   "params": {"service": service, "method": method, "args": list(args)}}
        headers = {"Content-Type": "application/json", "User-Agent": "doo6-cabinet-connector"}
        if self.db:
            headers["X-Odoo-Database"] = self.db  # Odoo 20 multi-bases : sinon /jsonrpc répond 404
        req = urllib.request.Request(self.url + "/jsonrpc", data=json.dumps(payload).encode(), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                data = json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            raise RPCError("HTTP %s sur %s/jsonrpc" % (exc.code, self.url)) from exc
        except (urllib.error.URLError, OSError) as exc:
            raise RPCError("Connexion impossible à %s : %s" % (self.url, exc)) from exc
        if data.get("error"):
            err = data["error"].get("data") or {}
            raise RPCError(err.get("message") or data["error"].get("message") or "Erreur RPC")
        return data.get("result")

    # -- API ---------------------------------------------------------------------------------------------------------
    def version(self):
        if self._version is None:
            info = self._call("common", "version") or {}
            self._version = str(info.get("server_serie") or info.get("server_version") or "")
        return self._version

    @property
    def major(self):
        try:
            return int(self.version().split('.')[0])
        except ValueError:
            return 0

    @property
    def uid(self):
        if self._uid is None:
            uid = self._call("common", "authenticate", self.db, self.login, self.password, {})
            if not uid:
                raise RPCError("Authentification refusée pour %s sur la base %s" % (self.login, self.db))
            self._uid = uid
        return self._uid

    def execute(self, model, method, *args, **kwargs):
        return self._call("object", "execute_kw", self.db, self.uid, self.password, model, method, list(args), kwargs)

    def search_read(self, model, domain, fields, **kwargs):
        return self.execute(model, "search_read", domain, fields=fields, **kwargs)

    def fields(self, model):
        """Noms des champs du modèle distant (mis en cache) : permet d'ignorer les champs absents (16 vs 20)."""
        if model not in self._fields_cache:
            self._fields_cache[model] = set(self.execute(model, "fields_get", attributes=['type']).keys())
        return self._fields_cache[model]
