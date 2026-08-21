# ClimaSense

Sistema de predicción y alerta climática para Guatemala. Esta primera implementación es un MVP Dockerizado basado en la propuesta de proyecto de graduación.

La documentación completa está en [`docs/README.md`](docs/README.md), con manual de usuario, arquitectura, API, datos/ML, despliegue en VPS, operación, configuración, seguridad, pruebas, modelo de datos y trazabilidad contra la propuesta.

## Qué incluye

- PWA React con mapa Leaflet y dashboard responsive.
- API REST en Node.js/TypeScript con Swagger.
- PostgreSQL con TimescaleDB y PostGIS.
- Ingesta periódica desde Open-Meteo para cinco departamentos.
- Servicio ML FastAPI con contrato multi-horizonte y fallback baseline.
- Worker que guarda predicciones, calcula IRC y publica alertas en Redis Streams.
- Autenticación JWT y usuario administrativo bootstrap.
- Backups y guía de despliegue para una VPS.

El sistema es complementario: no reemplaza comunicados de INSIVUMEH ni declaratorias de CONRED.

## Arranque local

```sh
cp .env.example .env
# Editar .env y cambiar todos los secretos de ejemplo
make check-env
make up
make smoke
# Si se agregan migraciones después del primer arranque:
make migrate
```

`make up` no arranca si faltan `POSTGRES_PASSWORD`, `DATABASE_URL`, `JWT_SECRET` o `ADMIN_PASSWORD`, o si todavía contienen valores de ejemplo. El archivo `.env` no se versiona.

Abrir `http://localhost`.

- API: `http://localhost/api/health`
- Swagger: `http://localhost/api/docs`
- Usuario inicial: el valor de `ADMIN_EMAIL` y `ADMIN_PASSWORD` del `.env`.

El primer ciclo de ingesta y predicción ocurre al arrancar los workers y después cada 15 minutos. Las APIs externas pueden tardar unos segundos en devolver datos.

El smoke test verifica salud del API, cinco zonas con seis predicciones por zona y conteos positivos de observaciones, predicciones y alertas en PostgreSQL.

## Desarrollo sin Docker

```sh
cd services/api && npm install && npm run dev
cd services/frontend && npm install && npm run dev
python3 -m compileall services/ml services/ingestion
```

Los servicios de Python requieren sus archivos `requirements.txt`; la forma recomendada para desarrollo integral sigue siendo Docker Compose.

## Entrenamiento LSTM

El entrenamiento se mantiene fuera de la VPS para respetar el presupuesto y evitar instalar TensorFlow en producción. El script espera un CSV con:

`timestamp,temperature_c,precipitation_mm,humidity_pct,wind_kmh,pressure_hpa,cloud_pct,uv_index`

```sh
cd services/ml-training
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements.txt
python train.py --input observations.csv --output ../../models
```

El servicio ML usará el artefacto `models/climasense.keras` automáticamente. Si no existe, el dashboard seguirá funcionando con un baseline claramente identificado como `baseline-persistence`.
El `metadata.json` generado por el entrenamiento conserva los límites `scaler_min` y `scaler_max`; el servicio los usa para escalar la ventana de entrada y desescalar las predicciones a unidades climáticas.
El entrenamiento también genera `metrics.json` con MAE, RMSE, R² y MAPE por variable y horizonte, calculados sobre el conjunto de validación en unidades físicas. Puede requerir varios minutos u horas según CPU/GPU y tamaño del histórico; no se debe activar un artefacto parcial.

## Datos históricos y fuentes adicionales

La carga histórica de Open-Meteo Archive es manual y no bloquea el arranque normal:

```sh
make historical START=2021-01-01 END=2025-12-31
make export-data
make train EPOCHS=30 BATCH_SIZE=32
docker compose up -d ml
```

NASA POWER se puede activar con `NASA_POWER_ENABLED=true`. OpenWeatherMap requiere configurar `OPENWEATHER_API_KEY` y `OPENWEATHER_ENABLED=true`. Ambas fuentes se guardan como estaciones separadas y Open-Meteo conserva prioridad para seleccionar el dato actual por zona. La estimación UV de NASA basada en radiación es aproximada y se conserva el payload original para auditoría.

Cada observación conserva `quality_status`, `quality_flags` e `is_training_eligible`. Los valores fuera de rangos físicos se rechazan para entrenamiento, pero permanecen almacenados para auditoría. El endpoint `/api/data-quality` expone el estado de las fuentes y el conteo de observaciones por calidad.

El entrenamiento regulariza los datos a una frecuencia horaria, elimina duplicados, interpola huecos cortos y aplica un filtro STL robusto antes de construir ventanas de 168 horas para los horizontes 1, 6, 12, 24, 48 y 72 horas. El artefacto incluye los límites del escalador, el conteo de anomalías y métricas por variable/horizonte.

La interpolación espacial IDW está disponible para estaciones con observaciones válidas:

```sh
curl 'http://localhost/api/zones/Guatemala/interpolated?variable=temperature_c&lat=14.6349&lon=-90.5069&power=2'
```

Para calibrar el IRC se necesita un CSV de eventos confirmados con las columnas `department,occurred_at,event_type,severity,source` y, opcionalmente, `precipitation_mm,wind_kmh,temperature_c,notes`. Se importa y calibra desde el perfil de entrenamiento:

```sh
make load-events EVENTS=data/risk_events.csv
make calibrate-irc MIN_EVENTS=10
make evaluate-alerts TOLERANCE_HOURS=6
```

## Estructura

```text
db/init/                 esquema y datos iniciales
services/api/            API REST y autenticación
services/frontend/       PWA y dashboard
services/ingestion/      ingesta y worker de predicciones/alertas
services/ml/              inferencia FastAPI
services/ml-training/    entrenamiento offline
ops/                     Nginx, backups y operación
```

## Estado de MVP

La integración de Web Push, correo SMTP real, informes PDF, datos de INSIVUMEH y el panel administrativo institucional queda preparada como siguiente iteración. El flujo principal ya está implementado y puede demostrarse con datos de Open-Meteo; la calibración estadística requiere un conjunto de eventos confirmados y el LSTM requiere históricos suficientes.
