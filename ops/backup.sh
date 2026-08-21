#!/usr/bin/env sh
set -eu

mkdir -p backups
stamp=$(date -u +%Y%m%dT%H%M%SZ)
file="backups/climasense-${stamp}.dump"
docker compose exec -T postgres sh -c 'pg_dump -Fc -U "$POSTGRES_USER" "$POSTGRES_DB"' > "$file"
echo "Backup creado: $file"
