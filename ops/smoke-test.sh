#!/usr/bin/env sh
set -eu

base_url="${CLIMASENSE_URL:-http://localhost}"
health="$(curl -fsS "$base_url/api/health")"
printf '%s' "$health" | python3 -c 'import json, sys; data = json.load(sys.stdin); assert data.get("status") == "ok", data; print("API health: OK")'

overview="$(curl -fsS "$base_url/api/overview")"
printf '%s' "$overview" | python3 -c 'import json, sys; data = json.load(sys.stdin); zones = data.get("zones", []); assert len(zones) == 5, f"se esperaban 5 zonas, llegaron {len(zones)}"; assert all(len(zone.get("predictions", [])) == 6 for zone in zones), "faltan predicciones"; print("API overview: 5 zonas y 6 predicciones por zona")'

counts="$(docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -tA -c "SELECT (SELECT count(*) FROM observations) || chr(124) || (SELECT count(*) FROM predictions) || chr(124) || (SELECT count(*) FROM alerts);"')"
old_ifs="$IFS"
IFS='|'
set -- $counts
IFS="$old_ifs"
if [ "$#" -ne 3 ] || [ "${1:-0}" -lt 1 ] || [ "${2:-0}" -lt 1 ] || [ "${3:-0}" -lt 1 ]; then
  echo "La base de datos no contiene observaciones, predicciones y alertas" >&2
  exit 1
fi
echo "PostgreSQL: ${1} observaciones, ${2} predicciones, ${3} alertas"
