#!/usr/bin/env bash
# Sauvegarde d'une pile doo6 : backup-stack.sh <nom> [dossier] [jours de rétention]
# Produit <dossier>/<pile>/<AAAAMMJJ-HHMM>/ : un dump -Fc par base, les rôles (globals.sql), une archive par volume,
# SHA256SUMS. Les sauvegardes plus anciennes que la rétention sont supprimées. Appelé par Cetmix Tower (Jet « doo6 - Pile cabinet »).
# Restauration : créer la base, CREATE EXTENSION unaccent/pg_trgm + ALTER FUNCTION public.unaccent(text) IMMUTABLE,
# puis pg_restore SANS --no-owner (la base nextcloud appartient au rôle oc_admin).
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd)
NAME=${1:?nom de pile}; DEST=${2:-/root/backups/doo6}; KEEP=${3:-7}
ENV=$ROOT/deploy/stacks/$NAME/.env; [ -f "$ENV" ] || { echo "pile inconnue : $ENV absent" >&2; exit 1; }
STACK=$(grep -E '^STACK_NAME=' "$ENV" | cut -d= -f2); DBU=$(grep -E '^DB_USER=' "$ENV" | cut -d= -f2); DBU=${DBU:-odoo}
OUT=$DEST/$STACK/$(date -u +%Y%m%d-%H%M); mkdir -p "$OUT"; chmod 700 "$DEST"
DB=$STACK-db
docker exec "$DB" pg_dumpall -U "$DBU" --globals-only > "$OUT/globals.sql"
for b in $(docker exec "$DB" psql -U "$DBU" -d postgres -tAc "select datname from pg_database where not datistemplate and datname<>'postgres'"); do
  docker exec "$DB" pg_dump -U "$DBU" -Fc "$b" > "$OUT/$b.dump"
done
for v in $(docker volume ls -q --filter "name=^${STACK}_" | grep -v "_db-data$"); do
  docker run --rm -v "$v":/v:ro -v "$OUT":/out alpine tar czf "/out/${v#${STACK}_}.tgz" -C /v .
done
(cd "$OUT" && sha256sum -- * > SHA256SUMS)
find "$DEST/$STACK" -mindepth 1 -maxdepth 1 -type d -mtime +"$KEEP" -exec rm -rf {} +
echo "sauvegarde OK : $OUT ($(du -sh "$OUT" | cut -f1))"
