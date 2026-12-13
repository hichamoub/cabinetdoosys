"""Garde-fou multi-bases de la plateforme IA du cabinet (copie adaptée de hermesdoosys/odoo-mcp/odoo_multidb.py, aucune dépendance).

Règles (identiques pour les trois serveurs) :
- les lectures portent sur la base par défaut (ODOO_DB) sauf paramètre `db` ;
- toute écriture exige `db` = base de destination VALIDÉE PAR L'UTILISATEUR (sans `db` : rien n'est écrit, réponse
  `db_required` avec la liste des bases) ;
- si la base est de production (nom dans ODOO_PROD_DB, séparateur virgule, ou correspondant à ODOO_PROD_PATTERN,
  défaut « prod »), il faut en plus la confirmation « VALID FIN » tapée par l'utilisateur (sinon `confirmation_required`,
  rien n'est écrit) ;
- clé API par base : ODOO_API_KEY_<NOM_EN_MAJUSCULES> (repli : ODOO_API_KEY) ; ODOO_DATABASES = liste blanche.

Le serveur ne peut pas vérifier que « VALID FIN » vient bien de l'utilisateur : il s'en remet au client MCP
(instructions du serveur, cf. `db_instructions`).
"""
from __future__ import annotations

import json
import logging
import os
import re
import time
import urllib.error
import urllib.request
from contextvars import ContextVar
from typing import Any, Callable

log = logging.getLogger("doo6-guard")

DEFAULT_DB = os.environ.get("ODOO_DB", "")
PROD_CONFIRMATION = "VALID FIN"


class OdooError(RuntimeError):
    pass


_current_db: ContextVar[str | None] = ContextVar("odoo_db", default=None)
_db_cache: tuple[float, list[str]] = (0.0, [])


def _env_list(name: str) -> set[str]:
    return {d.strip() for d in os.environ.get(name, "").split(",") if d.strip()}


def _key_suffix(db: str) -> str:
    return re.sub(r"[^A-Za-z0-9]", "_", db).upper()


def api_key_for(db: str) -> str:
    """Clé API de la base : ODOO_API_KEY_<BASE> (majuscules, caractères non alphanumériques → _), sinon ODOO_API_KEY."""
    return os.environ.get(f"ODOO_API_KEY_{_key_suffix(db)}") or os.environ.get("ODOO_API_KEY", "")


def has_dedicated_key(db: str) -> bool:
    """Vrai si la base a sa propre clé (ODOO_API_KEY_<BASE>) ou est la base par défaut (ODOO_API_KEY)."""
    return db == DEFAULT_DB or bool(os.environ.get(f"ODOO_API_KEY_{_key_suffix(db)}"))


def is_production(db: str) -> bool:
    """Production si le nom figure dans ODOO_PROD_DB (séparateur virgule) ou correspond à ODOO_PROD_PATTERN (défaut « prod »)."""
    if db in _env_list("ODOO_PROD_DB"):
        return True
    pattern = os.environ.get("ODOO_PROD_PATTERN", "prod")
    return bool(pattern) and re.search(pattern, db, re.IGNORECASE) is not None


def list_databases(refresh: bool = False) -> list[str]:
    """Bases disponibles sur le serveur Odoo (/web/database/list), filtrées par ODOO_DATABASES si défini. Cache 60 s."""
    global _db_cache
    ts, names = _db_cache
    if names and not refresh and time.time() - ts < 60:
        return names
    allow = _env_list("ODOO_DATABASES")
    url = os.environ.get("ODOO_URL", "").rstrip("/")
    try:
        req = urllib.request.Request(
            f"{url}/web/database/list",
            data=json.dumps({"jsonrpc": "2.0", "method": "call", "params": {}}).encode(),
            headers={"Content-Type": "application/json", "User-Agent": "doo6-cab-mcp"}, method="POST")
        with urllib.request.urlopen(req, timeout=15) as resp:
            names = sorted(json.loads(resp.read()).get("result") or [])
        # La base PostgreSQL de Nextcloud partage le serveur : ce n'est pas une base Odoo.
        exclude = set(_env_list("ODOO_DATABASES_EXCLUDE")) | {os.environ.get("NEXTCLOUD_DB", "nextcloud")}
        names = [n for n in names if n not in exclude]
    except (urllib.error.URLError, ValueError, AttributeError) as e:
        log.warning("liste des bases Odoo indisponible (%s) : repli sur ODOO_DATABASES/ODOO_DB", e)
        names = sorted(allow | ({DEFAULT_DB} if DEFAULT_DB else set()))
    if allow:
        names = [n for n in names if n in allow]
    if not names:
        raise OdooError("Aucune base Odoo disponible (vérifier list_db dans odoo.conf ou ODOO_DATABASES)")
    _db_cache = (time.time(), names)
    return names


def describe_databases() -> list[dict]:
    return [{"nom": n, "production": is_production(n), "par_defaut": n == DEFAULT_DB,
             "cle_api": has_dedicated_key(n)} for n in list_databases()]


def current_db() -> str:
    return _current_db.get() or DEFAULT_DB


def set_default_db(db: str | None) -> None:
    """CLI : fixe la base courante pour la suite du processus."""
    _current_db.set(check_db(db))


def client_for(factory: Callable[[str], Any], cache: dict[str, Any]) -> Any:
    """Client Odoo de la base courante, construit par `factory(db)` et mémorisé dans `cache`."""
    db = current_db()
    client = cache.get(db)
    if client is None:
        client = cache[db] = factory(db)
    return client


def check_db(db: str | None) -> str:
    name = (db or "").strip() or DEFAULT_DB
    if name not in list_databases():
        raise OdooError(f"Base « {name} » inconnue. Bases disponibles : " + ", ".join(list_databases()))
    return name


def with_db(db: str | None, fn: Callable[..., Any], *args: Any, **kw: Any) -> Any:
    """Exécute fn sur la base `db` (ou la base par défaut)."""
    token = _current_db.set(check_db(db))
    try:
        return fn(*args, **kw)
    finally:
        _current_db.reset(token)


def guarded_write(tool: str, db: str | None, confirmation: str | None, fn: Callable[..., Any], *args: Any,
                  confirm_param: str = "confirm", **kw: Any) -> Any:
    """Garde-fou de toute écriture : base de destination validée par l'utilisateur, « VALID FIN » si production.

    Sans `db` : rien n'est écrit, la liste des bases est renvoyée pour que l'utilisateur choisisse.
    Base de production sans confirm == 'VALID FIN' : rien n'est écrit, demande de confirmation.
    `confirm_param` : nom du paramètre de l'outil qui porte « VALID FIN » (confirm, validation…), pour le message.
    """
    if not (db or "").strip():
        return {
            "status": "db_required",
            "outil": tool,
            "message": ("Aucune écriture effectuée : la base de destination doit être validée par l'utilisateur. "
                        "Présentez-lui les bases disponibles, demandez-lui laquelle utiliser, puis rappelez cet outil "
                        "avec db=<nom>. Pour une base de production, il devra en plus taper « VALID FIN »."),
            "bases": describe_databases(),
        }
    name = check_db(db)
    prod = is_production(name)
    if prod and (confirmation or "").strip() != PROD_CONFIRMATION:
        log.warning("écriture %s sur la base de PRODUCTION %s refusée : confirmation absente", tool, name)
        return {
            "status": "confirmation_required",
            "outil": tool,
            "base": name,
            "production": True,
            "message": (f"« {name} » est la base de PRODUCTION : aucune écriture effectuée. Demandez à l'utilisateur de taper "
                        f"exactement « {PROD_CONFIRMATION} » pour confirmer, puis rappelez cet outil avec db='{name}' et "
                        f"{confirm_param}='{PROD_CONFIRMATION}'. Ne fournissez jamais cette confirmation sans que "
                        "l'utilisateur l'ait tapée."),
        }
    log.info("écriture %s sur la base %s%s", tool, name, " (PRODUCTION, VALID FIN reçu)" if prod else "")
    result = with_db(name, fn, *args, **kw)
    if isinstance(result, dict):
        result = {"status": "ok", "base": name, "production": prod, **result}
    return result


def db_instructions(list_tool: str, write_tools: str, confirm_param: str = "confirm") -> str:
    """Paragraphe BASES DE DONNÉES des instructions MCP, commun aux trois serveurs."""
    return (
        "BASES DE DONNÉES : les lectures portent sur la base par défaut sauf paramètre db. Avant CHAQUE écriture "
        f"({write_tools}), même si une base a déjà été choisie plus tôt dans la conversation : lister les bases "
        f"({list_tool}, ou appel de l'outil sans db → status db_required), demander à l'utilisateur de valider la base "
        "de destination, puis rappeler l'outil avec db=<choix>. Si la base est marquée production, l'outil répond "
        f"confirmation_required : demander à l'utilisateur de taper exactement « {PROD_CONFIRMATION} » et rappeler "
        f"l'outil avec {confirm_param}='{PROD_CONFIRMATION}'. Ne jamais choisir la base ni fournir "
        f"{PROD_CONFIRMATION} à la place de l'utilisateur."
    )


def db_param_doc(confirm_param: str = "confirm") -> str:
    """Fin de docstring commune aux outils d'écriture."""
    return (" `db` : base de destination VALIDÉE PAR L'UTILISATEUR (obligatoire ; sans db, rien n'est écrit et les bases "
            f"disponibles sont renvoyées). `{confirm_param}` : « {PROD_CONFIRMATION} » tapé par l'utilisateur, exigé si "
            "la base est en production.")


def describe_tool() -> dict:
    """Corps de l'outil *_list_databases."""
    return {"bases": describe_databases(), "confirmation_production": PROD_CONFIRMATION,
            "message": "Faire choisir la base de destination par l'utilisateur avant chaque écriture."}
