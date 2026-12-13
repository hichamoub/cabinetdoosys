#!/usr/bin/env bash
# Enveloppe docker compose pour une pile doo6 : stack.sh <nom> <commande compose…>   (ex. up -d, ps, logs -f odoo, down)
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd)
NAME=${1:?nom de pile}; shift
ENV=$ROOT/deploy/stacks/$NAME/.env; [ -f "$ENV" ] || { echo "pile inconnue : $ENV absent (new-stack.sh)" >&2; exit 1; }
KIND=$(grep -E '^STACK_KIND=' "$ENV" | cut -d= -f2); STACK=$(grep -E '^STACK_NAME=' "$ENV" | cut -d= -f2)
case "$KIND" in cabinet|extension|traefik) FILE=$ROOT/deploy/compose/$KIND.yml;; nextcloud) FILE=$ROOT/deploy/compose/nextcloud-client.yml;; *) echo "STACK_KIND invalide : $KIND" >&2; exit 1;; esac
cd "$ROOT/deploy/compose" && exec docker compose -p "${STACK:-doo6-$NAME}" --env-file "$ENV" -f "$FILE" "$@"
