#!/usr/bin/env sh
set -eu

if [ "$#" -ne 1 ] || [ ! -s "$1" ]; then
  echo "Uso: $0 backups/climasense-YYYYMMDDTHHMMSSZ.dump" >&2
  exit 1
fi

backup_file="$1"
test_db="climasense_restore_test_$(date -u +%s)"
restore_prepared=0

cleanup() {
  if [ "$restore_prepared" -eq 1 ]; then
    docker compose exec -T postgres sh -c "psql -X -v ON_ERROR_STOP=1 -U \"\$POSTGRES_USER\" -d \"$test_db\" -c 'SELECT timescaledb_post_restore();'" >/dev/null 2>&1 || true
  fi
  docker compose exec -T postgres sh -c "dropdb -U \"\$POSTGRES_USER\" \"$test_db\"" >/dev/null 2>&1 || true
}
trap cleanup EXIT INT TERM

docker compose exec -T postgres sh -c "createdb -U \"\$POSTGRES_USER\" \"$test_db\""
docker compose exec -T postgres sh -c "psql -X -v ON_ERROR_STOP=1 -U \"\$POSTGRES_USER\" -d \"$test_db\" -c 'CREATE EXTENSION IF NOT EXISTS timescaledb;'"
docker compose exec -T postgres sh -c "psql -X -v ON_ERROR_STOP=1 -U \"\$POSTGRES_USER\" -d \"$test_db\" -c 'SELECT timescaledb_pre_restore();'"
restore_prepared=1
docker compose exec -T postgres sh -c "pg_restore --exit-on-error --no-owner -U \"\$POSTGRES_USER\" -d \"$test_db\"" < "$backup_file"
docker compose exec -T postgres sh -c "psql -X -v ON_ERROR_STOP=1 -U \"\$POSTGRES_USER\" -d \"$test_db\" -c 'SELECT timescaledb_post_restore();'"
restore_prepared=0

counts="$(docker compose exec -T postgres sh -c "psql -U \"\$POSTGRES_USER\" -d \"$test_db\" -tA -c \"SELECT (SELECT count(*) FROM observations) || chr(124) || (SELECT count(*) FROM predictions) || chr(124) || (SELECT count(*) FROM alerts);\"")"
old_ifs="$IFS"
IFS='|'
set -- $counts
IFS="$old_ifs"
if [ "$#" -ne 3 ] || [ "${1:-0}" -lt 1 ] || [ "${2:-0}" -lt 1 ] || [ "${3:-0}" -lt 1 ]; then
  echo "El backup se restauró, pero no contiene los datos esperados" >&2
  exit 1
fi
echo "Restauración verificada: ${1} observaciones, ${2} predicciones, ${3} alertas"
