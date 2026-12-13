"""cab-mcp — serveur MCP (streamable-http) de la plateforme IA du cabinet. Outils cab_*.

Lot 0 : outils de base (bases, santé, lecture générique). Les outils métier (dossiers, obligations, pièces,
situation client, propositions) arrivent avec les modules doosys_cabinet_* (lots 2 à 7).
Garde-fou : toute écriture passe par common.odoo_guard.guarded_write (base validée par l'utilisateur, VALID FIN en prod).
Env : ODOO_URL, ODOO_DB, ODOO_LOGIN, ODOO_API_KEY[_<BASE>], ODOO_PROD_DB, MCP_HOST, MCP_PORT.
"""
from __future__ import annotations

import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.server.fastmcp import FastMCP  # noqa: E402
from starlette.requests import Request  # noqa: E402
from starlette.responses import JSONResponse  # noqa: E402

from common import odoo_guard as guard  # noqa: E402
from common.odoo_rpc import OdooClient, OdooRPCError  # noqa: E402

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"))
log = logging.getLogger("cab-mcp")

_clients: dict[str, OdooClient] = {}


def client() -> OdooClient:
    return guard.client_for(lambda db: OdooClient(db=db, api_key=guard.api_key_for(db)), _clients)


mcp = FastMCP(
    "doo6-cabinet",
    instructions=("Plateforme IA du cabinet d'expertise comptable (Odoo 20). Outils cab_* : lecture des dossiers, "
                  "obligations, pièces et situations ; les écritures sont des propositions à valider par un humain. "
                  + guard.db_instructions("cab_list_databases", "tous les outils cab_* d'écriture")),
    host=os.environ.get("MCP_HOST", "0.0.0.0"), port=int(os.environ.get("MCP_PORT", "8021")),
    stateless_http=True, json_response=True,
)


@mcp.custom_route("/health", methods=["GET"])
async def health(_: Request) -> JSONResponse:
    try:
        v = OdooClient().version()
        return JSONResponse({"status": "ok", "service": "cab-mcp", "odoo": v.get("server_version"),
                             "bases": guard.describe_databases()})
    except (OdooRPCError, guard.OdooError) as e:
        return JSONResponse({"status": "degraded", "service": "cab-mcp", "error": str(e)}, status_code=503)


@mcp.tool()
def cab_list_databases() -> dict:
    """Bases Odoo de la pile cabinet (nom, production, par_defaut). À appeler avant toute écriture pour faire valider la base par l'utilisateur."""
    return guard.describe_tool()


@mcp.tool()
def cab_health(db: str | None = None) -> dict:
    """État de la base : version Odoo, modules doo6 installés, nombre de sociétés (lecture)."""
    def run() -> dict:
        c = client()
        mods = c.search_read("ir.module.module", [("name", "like", "doosys_cabinet%"), ("state", "=", "installed")], ["name"])
        companies = c.search_read("res.company", [], ["name"])
        return {"base": c.db, "odoo": c.version().get("server_version"), "modules_doo6": [m["name"] for m in mods],
                "societes": [x["name"] for x in companies]}
    return guard.with_db(db, run)


@mcp.tool()
def cab_read(model: str, domain: list | None = None, fields: list[str] | None = None, limit: int = 20,
             db: str | None = None) -> dict:
    """Lecture générique (search_read) limitée à 200 enregistrements ; outil de secours avant les outils métier."""
    def run() -> dict:
        rows = client().search_read(model, domain or [], fields or ["display_name"], limit=min(limit, 200))
        return {"base": client().db, "model": model, "count": len(rows), "rows": rows}
    return guard.with_db(db, run)


if __name__ == "__main__":
    log.info("cab-mcp démarre sur %s:%s (base par défaut %s)", mcp.settings.host, mcp.settings.port, guard.DEFAULT_DB)
    mcp.run(transport="streamable-http")
