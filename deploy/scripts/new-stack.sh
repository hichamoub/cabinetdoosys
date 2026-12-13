#!/usr/bin/env bash
# Crée une pile doo6 : dossier deploy/stacks/<nom>/ avec un .env rempli (secrets générés) à partir du gabarit du type.
# Usage : new-stack.sh <cabinet|extension|nextcloud|traefik> <nom> [--domain d.doo6.ma] [--dev] [--port-base 8100]
#                      [--cabinet <pile cabinet>] [--profiles nextcloud,ai]
#   --dev : Odoo threadé (workers 0), limites mémoire réduites, dbfilter .*, montage des sources.
# Exemple : new-stack.sh cabinet demo --dev --profiles ai
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd)
KIND=${1:?type de pile}; NAME=${2:?nom}; shift 2
DOMAIN="" DEV=0 PORT_BASE="" CABINET="" PROFILES=""
while [ $# -gt 0 ]; do
  case "$1" in
    --domain) DOMAIN=$2; shift 2;; --dev) DEV=1; shift;; --port-base) PORT_BASE=$2; shift 2;;
    --cabinet) CABINET=$2; shift 2;; --profiles) PROFILES=$2; shift 2;; *) echo "option inconnue $1" >&2; exit 2;;
  esac
done
case "$KIND" in cabinet|extension|traefik) TPL=$ROOT/deploy/compose/$KIND.env.example;; nextcloud) TPL=$ROOT/deploy/compose/nextcloud-client.env.example;; *) echo "type inconnu : $KIND" >&2; exit 2;; esac
DIR=$ROOT/deploy/stacks/$NAME; ENV=$DIR/.env
[ -e "$ENV" ] && { echo "existe déjà : $ENV" >&2; exit 1; }
mkdir -p "$DIR"
gen() { openssl rand -hex 24; }
docker network inspect doo6-net >/dev/null 2>&1 || docker network create doo6-net >/dev/null
case "$KIND" in
  cabinet) STACK="doo6-$NAME";; extension) STACK="doo6-${CABINET#doo6-}-ext-$NAME";; nextcloud) STACK="doo6-nc-$NAME";; traefik) STACK="doo6-traefik";;
esac
sed -e "s|<nom>|$NAME|g; s|<client>|$NAME|g; s|<cabinet>|${CABINET#doo6-}|g; s|<n>|$NAME|g" \
    -e "s|^STACK_NAME=.*|STACK_NAME=$STACK|" \
    -e "s|^DB_PASSWORD=.*|DB_PASSWORD=$(gen)|" -e "s|^ODOO_ADMIN_PASSWD=.*|ODOO_ADMIN_PASSWD=$(gen)|" \
    -e "s|^NEXTCLOUD_ADMIN_PASSWORD=.*|NEXTCLOUD_ADMIN_PASSWORD=$(gen)|" "$TPL" | sed -e 's/[[:space:]]*#.*$//' -e '/^$/d' > "$ENV"
[ -n "$DOMAIN" ] && sed -i "s|^CABINET_DOMAIN=.*|CABINET_DOMAIN=$DOMAIN|; s|^TRAEFIK_RULE=.*|TRAEFIK_RULE=Host(\`$DOMAIN\`)|; s|^NEXTCLOUD_DOMAIN=.*|NEXTCLOUD_DOMAIN=nc.$DOMAIN|" "$ENV"
[ -n "$CABINET" ] && sed -i "s|^CABINET_STACK=.*|CABINET_STACK=$CABINET|" "$ENV"
[ -n "$PROFILES" ] && sed -i "s|^COMPOSE_PROFILES=.*|COMPOSE_PROFILES=$PROFILES|" "$ENV"
if [ -n "$PORT_BASE" ]; then
  sed -i "s|^ODOO_PORT=.*|ODOO_PORT=$((PORT_BASE+69))|; s|^ODOO_LONGPOLL_PORT=.*|ODOO_LONGPOLL_PORT=$((PORT_BASE+72))|; s|^NEXTCLOUD_PORT=.*|NEXTCLOUD_PORT=$((PORT_BASE+80))|; s|^OCR_PORT=.*|OCR_PORT=$((PORT_BASE+20))|; s|^MCP_PORT=.*|MCP_PORT=$((PORT_BASE+21))|; s|^AGENT_PORT=.*|AGENT_PORT=$((PORT_BASE+22))|; s|^GATEWAY_PORT=.*|GATEWAY_PORT=$((PORT_BASE+23))|" "$ENV"
fi
if [ "$DEV" = 1 ]; then
  sed -i "s|^ODOO_WORKERS=.*|ODOO_WORKERS=0|; s|^ODOO_MEM=.*|ODOO_MEM=1200m|; s|^DB_MEM=.*|DB_MEM=384m|; s|^NEXTCLOUD_MEM=.*|NEXTCLOUD_MEM=512m|; s|^OCR_MEM=.*|OCR_MEM=384m|; s|^ODOO_DBFILTER=.*|ODOO_DBFILTER=.*|" "$ENV"
fi
chmod 600 "$ENV"
echo "Pile $KIND « $NAME » créée : $ENV"
echo "Suite : $HERE/stack.sh $NAME build && $HERE/stack.sh $NAME up -d ; puis $HERE/init-db.sh $NAME <base> \"<Nom du cabinet>\""
