#!/usr/bin/env sh
set -eu

output_file="${1:-data/observations.csv}"
mkdir -p "$(dirname "$output_file")"

docker compose exec -T postgres sh -c 'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB"' > "$output_file" <<'SQL'
COPY (
  SELECT date_trunc('hour', o.observed_at) AS timestamp,
    round(avg(o.temperature_c)::numeric, 3) AS temperature_c,
    round(avg(o.precipitation_mm)::numeric, 3) AS precipitation_mm,
    round(avg(o.humidity_pct)::numeric, 3) AS humidity_pct,
    round(avg(o.wind_kmh)::numeric, 3) AS wind_kmh,
    round(avg(o.pressure_hpa)::numeric, 3) AS pressure_hpa,
    round(avg(o.cloud_pct)::numeric, 3) AS cloud_pct,
    round(avg(o.uv_index)::numeric, 3) AS uv_index
  FROM observations o
  JOIN stations s ON s.id = o.station_id
  WHERE s.source IN ('open-meteo', 'open-meteo-archive', 'nasa-power', 'openweather')
  GROUP BY 1
  ORDER BY 1
) TO STDOUT WITH CSV HEADER;
SQL

echo "Datos de entrenamiento exportados: $output_file"
