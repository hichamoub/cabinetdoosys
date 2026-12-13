"""cab-agent — exécuteur des sous-agents du cabinet (employés « Agent IA » et leurs compétences dans Odoo).

Lot 0 : boucle de service (santé, connexion Odoo, inventaire des fournisseurs LLM). Au lot 7 : lecture des hr.skill
agentiques actives (planification, prompt, outils, LLM), exécution via litellm + outils cab-mcp, traces et propositions.
Env : ODOO_URL, ODOO_DB, ODOO_LOGIN, ODOO_API_KEY, MCP_URL, LLM_*_KEY / OLLAMA_URL, AGENT_INTERVAL (s), AGENT_PORT.
"""
from __future__ import annotations

import logging
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from common.health import serve_health  # noqa: E402
from common.odoo_rpc import OdooClient, OdooRPCError  # noqa: E402

logging.basicConfig(level=os.environ.get("LOG_LEVEL", "INFO"), format="%(asctime)s %(levelname)s %(name)s %(message)s")
log = logging.getLogger("cab-agent")
PROVIDERS = {"anthropic": "LLM_ANTHROPIC_KEY", "openai": "LLM_OPENAI_KEY", "google": "LLM_GOOGLE_KEY",
             "mistral": "LLM_MISTRAL_KEY", "ollama": "OLLAMA_URL"}
STATE = {"status": "starting", "service": "cab-agent", "odoo": None, "skills_module": False, "last_cycle": None,
         "llm_providers": [p for p, v in PROVIDERS.items() if os.environ.get(v)]}


def cycle() -> None:
    c = OdooClient()
    try:
        STATE["odoo"] = c.version().get("server_version")
        if c.db and c.api_key:
            STATE["skills_module"] = c.module_installed("doosys_cabinet_ai")
            if STATE["skills_module"]:
                skills = c.search_read("hr.skill", [("is_agentic", "=", True)], ["name", "schedule", "last_status"])
                STATE["skills"] = len(skills)
                log.info("%d compétence(s) agentique(s) : exécution planifiée au lot 7", len(skills))
        STATE["status"] = "ok"
    except OdooRPCError as e:
        STATE["status"] = "degraded"
        STATE["error"] = str(e)
        log.warning("Odoo : %s", e)
    STATE["last_cycle"] = time.strftime("%Y-%m-%dT%H:%M:%S")


def main() -> None:
    serve_health(int(os.environ.get("AGENT_PORT", "8022")), lambda: STATE)
    interval = int(os.environ.get("AGENT_INTERVAL", "300"))
    log.info("cab-agent démarre (intervalle %ss, LLM : %s)", interval, ", ".join(STATE["llm_providers"]) or "aucun")
    once = "--once" in sys.argv
    while True:
        cycle()
        if once:
            break
        time.sleep(interval)


if __name__ == "__main__":
    main()
