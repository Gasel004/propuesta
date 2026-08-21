#!/usr/bin/env sh
set -eu

for migration in db/migrations/*.sql; do
  echo "Aplicando $migration"
  docker compose exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < "$migration"
done

echo "Migraciones aplicadas"
