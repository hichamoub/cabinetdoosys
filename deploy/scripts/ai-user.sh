#!/usr/bin/env bash
# Crée (ou renouvelle) l'utilisateur technique de la plateforme IA du cabinet dans une base Odoo et sa clé API,
# écrit la clé dans le .env de la pile (AI_ODOO_API_KEY) puis redémarre les services IA.
# Usage : ai-user.sh <pile> <base> [login=cab-ai]
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd)
NAME=${1:?pile}; DB=${2:?base}; LOGIN=${3:-cab-ai}
ENV=$ROOT/deploy/stacks/$NAME/.env
KEY=$("$HERE/stack.sh" "$NAME" exec -T -e LOGIN="$LOGIN" odoo odoo shell -d "$DB" --no-http --log-level=error <<'PY' | tail -1
import os
env = globals()["env"]
login = os.environ["LOGIN"]
user = env["res.users"].with_context(active_test=False).search([("login", "=", login)], limit=1)
if not user:
    user = env["res.users"].create({
        "name": "Assistant IA du cabinet", "login": login, "email": f"{login}@localhost",
        "group_ids": [(6, 0, [env.ref("base.group_user").id])],
    })
user.write({"active": True})
# durée maximale des clés API = max(api_key_duration) des groupes de l'utilisateur (1 jour par défaut) : groupe dédié 10 ans
grp = env["res.groups"].search([("name", "=", "doo6 Assistant IA")], limit=1)
if not grp:
    grp = env["res.groups"].create({"name": "doo6 Assistant IA", "api_key_duration": 3650,
                                    "comment": "Groupe technique : autorise des clés API longues pour l'assistant IA du cabinet."})
grp.write({"api_key_duration": 3650})
user.write({"group_ids": [(4, grp.id)]})
# clé API valable 10 ans (Odoo 20 exige une date d'expiration bornée par api_key_duration des groupes)
from datetime import datetime, timedelta
env["res.users.apikeys"].search([("user_id", "=", user.id), ("name", "=", "doo6-cab-ai")]).unlink()
key = env["res.users.apikeys"].with_user(user)._generate("rpc", "doo6-cab-ai", datetime.now() + timedelta(days=3650))
env.cr.commit()
print(key)
PY
)
[ ${#KEY} -ge 20 ] || { echo "clé non générée : $KEY" >&2; exit 1; }
if grep -q '^AI_ODOO_API_KEY=' "$ENV"; then sed -i "s|^AI_ODOO_API_KEY=.*|AI_ODOO_API_KEY=$KEY|" "$ENV"; else echo "AI_ODOO_API_KEY=$KEY" >> "$ENV"; fi
sed -i "s|^AI_ODOO_LOGIN=.*|AI_ODOO_LOGIN=$LOGIN|" "$ENV"
echo "Utilisateur $LOGIN et clé API posés pour la base $DB (clé dans $ENV)."
"$HERE/stack.sh" "$NAME" up -d mcp agent gateway ocr >/dev/null 2>&1 && echo "Services IA redémarrés."
