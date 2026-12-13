#!/usr/bin/env bash
# Crée une base Odoo dans une pile doo6 (plan comptable marocain l10n_ma, sans données de démo) et nomme la société.
# Usage : init-db.sh <pile> <base> "<Nom de la société>" [--modules a,b,c] [--demo] [--lang fr_FR] [--country MA]
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
NAME=${1:?pile}; DB=${2:?base}; COMPANY=${3:?nom de société}; shift 3
MODULES="base,web,l10n_ma" DEMO="--without-demo" LANG_=fr_FR COUNTRY=MA
while [ $# -gt 0 ]; do case "$1" in --modules) MODULES="$MODULES,$2"; shift 2;; --demo) DEMO=""; shift;; --lang) LANG_=$2; shift 2;; --country) COUNTRY=$2; shift 2;; *) echo "option inconnue $1" >&2; exit 2;; esac; done
ENV=$(cd "$HERE/../.." && pwd)/deploy/stacks/$NAME/.env; ADMIN=$(grep -E '^ODOO_ADMIN_PASSWD=' "$ENV" | cut -d= -f2)
if "$HERE/stack.sh" "$NAME" exec -T db psql -U "$(grep -E '^DB_USER=' "$ENV" | cut -d= -f2)" -d postgres -tAc "select 1 from pg_database where datname='$DB'" | grep -q 1; then
  echo "la base $DB existe déjà" >&2; exit 1; fi
echo "Création de $DB (modules : $MODULES, langue $LANG_, pays $COUNTRY)…"
"$HERE/stack.sh" "$NAME" exec -T odoo odoo -d "$DB" -i "$MODULES" $DEMO --load-language="$LANG_" --stop-after-init --log-level=warn
"$HERE/stack.sh" "$NAME" exec -T -e COMPANY="$COMPANY" -e ADMIN="$ADMIN" -e COUNTRY="$COUNTRY" -e LANG_="$LANG_" odoo odoo shell -d "$DB" --no-http --log-level=error <<'PY'
import os
env = globals()["env"]
company = env.ref("base.main_company")
country = env["res.country"].search([("code", "=", os.environ["COUNTRY"])], limit=1)
company.write({"name": os.environ["COMPANY"], "country_id": country.id, "currency_id": country.currency_id.id})
company.partner_id.write({"name": os.environ["COMPANY"], "lang": os.environ["LANG_"]})
admin = env.ref("base.user_admin")
admin.write({"password": os.environ["ADMIN"], "lang": os.environ["LANG_"], "tz": "Africa/Casablanca"})
env["res.lang"]._activate_lang(os.environ["LANG_"])
env.cr.commit()
print(f"Société « {company.name} » ({country.code}, {country.currency_id.name}) ; admin / mot de passe = ODOO_ADMIN_PASSWD de la pile.")
PY
echo "Base $DB prête."
