# Configuración

## Reglas generales

- La plantilla es .env.example.
- El archivo real es .env y está excluido por .gitignore.
- No colocar secretos en README, logs, capturas, commits o tickets.
- Los valores que contienen ejemplos deben cambiarse antes de make up.
- Compose aplica valores por defecto solo cuando la variable está marcada como opcional.

## Variables de entorno

| Variable | Requerida | Sensible | Descripción |
|---|---:|---:|---|
| COMPOSE_PROJECT_NAME | No | No | Nombre del proyecto Compose. |
| POSTGRES_DB | No | No | Base PostgreSQL; default climasense. |
| POSTGRES_USER | No | No | Usuario PostgreSQL; default climasense. |
| POSTGRES_PASSWORD | Sí | Sí | Contraseña PostgreSQL. |
| DATABASE_URL | Sí | Sí | Cadena usada por API, ingesta y training. |
| REDIS_URL | No | No | Conexión Redis; default redis://redis:6379/0. |
| JWT_SECRET | Sí | Sí | Clave de firma JWT; debe tener al menos 32 caracteres. |
| JWT_EXPIRES_IN | No | No | Duración del JWT; default 8h. |
| ADMIN_EMAIL | No | No | Correo del usuario bootstrap. |
| ADMIN_PASSWORD | Sí | Sí | Contraseña del usuario bootstrap. |
| API_PORT | No | No | Puerto interno de Express; default 4000. |
| ML_URL | No | No | URL interna de ML; default http://ml:8000 en worker. |
| FRONTEND_ORIGIN | No | No | Origen permitido por CORS. |
| HTTP_PORT | No | No | Puerto publicado por edge; default 80. Se interpreta desde Compose. |
| OPEN_METEO_URL | No | No | URL de observación actual. |
| OPEN_METEO_ARCHIVE_URL | No | No | URL de histórico. |
| NASA_POWER_URL | No | No | URL del endpoint NASA POWER. |
| NASA_POWER_ENABLED | No | No | Activa NASA POWER con true, 1, yes u on. |
| OPENWEATHER_URL | No | No | URL del endpoint OpenWeatherMap. |
| OPENWEATHER_API_KEY | Condicional | Sí | API key de OpenWeatherMap. |
| OPENWEATHER_ENABLED | No | No | Activa OpenWeatherMap, pero requiere API key no vacía. |
| INGEST_INTERVAL_SECONDS | No | No | Intervalo de ingesta; default 900. |
| PREDICTION_INTERVAL_SECONDS | No | No | Intervalo del worker; default 900. |
| SMTP_HOST | No | Sí | Reservada; SMTP real todavía no está conectado. |
| SMTP_PORT | No | No | Reservada; default esperado 587 en plantilla. |
| SMTP_USER | No | Sí | Reservada; no usada por el MVP actual. |
| SMTP_PASSWORD | No | Sí | Reservada; no usada por el MVP actual. |
| SMTP_FROM | No | No | Reservada; no usada por el MVP actual. |
| VAPID_PUBLIC_KEY | No | Sí | Reservada; Web Push todavía no está conectado. |
| VAPID_PRIVATE_KEY | No | Sí | Reservada; Web Push todavía no está conectado. |

## Configurar fuentes opcionales

NASA POWER:

    NASA_POWER_ENABLED=true

OpenWeatherMap:

    OPENWEATHER_ENABLED=true
    OPENWEATHER_API_KEY=<api-key-real>

No activar una fuente en producción sin validar cuota, términos de uso, latencia y política de errores.

## Configuración del modelo

El servicio ml consume:

- MODEL_PATH=/models/climasense.keras;
- MODEL_METADATA_PATH=/models/metadata.json.

Estas variables están definidas directamente en docker-compose.yml y el volumen models se monta en modo solo lectura para ml. El contenedor training monta models con escritura para producir artefactos.

## Validación

    make check-env
    docker compose config --quiet

check-env valida la existencia de POSTGRES_PASSWORD, DATABASE_URL, JWT_SECRET y ADMIN_PASSWORD, rechaza valores de ejemplo y exige JWT_SECRET de al menos 32 caracteres.


