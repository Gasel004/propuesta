# Estado de implementación de ClimaSense

Última actualización: 2026-08-20

## Resumen

Se creó una implementación ejecutable del MVP definido en el plan, partiendo de una carpeta que únicamente contenía el PDF de la propuesta. El proyecto quedó organizado como un monorepo Dockerizado y ahora incluye el pipeline de calidad de datos, preprocesamiento científico, interpolación IDW y calibración reproducible del IRC.

## Lo que ya está implementado

### Infraestructura y persistencia

- `docker-compose.yml` con PostgreSQL/TimescaleDB/PostGIS, Redis, API, ML, ingesta, worker, PWA y Nginx.
- Volúmenes persistentes para PostgreSQL y Redis.
- Health checks para PostgreSQL y Redis.
- Esquema temporal y geoespacial en `db/init/001_schema.sql`.
- Datos iniciales de Guatemala, Sacatepéquez, Escuintla, Quetzaltenango y Alta Verapaz en `db/init/002_seed.sql`.
- Tablas para usuarios, zonas, estaciones, observaciones, predicciones, alertas, suscripciones y estado de fuentes.
- Extensiones `pgcrypto`, `postgis` y `timescaledb` habilitadas.

### API

Ubicación: `services/api/`

- API REST en Node.js, Express y TypeScript.
- Endpoints: `/api/health`, `/api/overview`, `/api/zones`, `/api/zones/:department/predictions`, `/api/alerts`, `/api/metrics` y `/api/auth/login`.
- Swagger/OpenAPI en `/api/docs`.
- `/api/data-quality` para el estado de fuentes y calidad de observaciones.
- `/api/zones/:department/interpolated` para estimación IDW sobre las estaciones disponibles.
- JWT, bcrypt, rate limiting, Helmet y CORS.
- Usuario administrativo bootstrap mediante `ADMIN_EMAIL` y `ADMIN_PASSWORD`.
- Configuración de `trust proxy` para funcionar detrás de Nginx.

### Ingesta y procesamiento

Ubicación: `services/ingestion/`

- Ingesta periódica desde Open-Meteo para el centro de cada departamento.
- Ciclo configurable, por defecto cada 900 segundos.
- Persistencia de temperatura, precipitación, humedad, viento, presión, nubosidad y UV.
- Estado y errores de la fuente en PostgreSQL.
- Adaptadores opcionales para NASA POWER y OpenWeatherMap, con estaciones separadas y payload original auditable.
- Carga histórica por bloques desde Open-Meteo Archive.
- Validación de rangos físicos, timestamps y valores no numéricos; las observaciones rechazadas quedan auditadas y fuera del entrenamiento.
- Serialización JSON corregida para conservar el payload original.
- Reintentos con backoff para fallos temporales.
- Worker de predicción separado del colector.
- Cálculo del IRC con pesos configurables por zona.
- Clasificación verde, amarilla, naranja y roja.
- Deduplificación mediante `dedupe_key`.
- Publicación de alertas no verdes en Redis Streams.

### Servicio ML y entrenamiento

Ubicaciones: `services/ml/` y `services/ml-training/`

- FastAPI con `GET /health` y `POST /predict`.
- Horizontes: 1, 6, 12, 24, 48 y 72 horas.
- Siete variables climáticas: temperatura, precipitación, humedad, viento, presión, nubosidad y UV.
- Adaptador para cargar `models/climasense.keras` y `models/metadata.json`.
- Fallback funcional `baseline-persistence` cuando no existe modelo entrenado.
- Script offline inicial para LSTM multi-horizonte con ventana de 168 horas, Min-Max, Adam y MSE.
- Contrato de escalado corregido: el servicio ML usa `scaler_min`/`scaler_max` del artefacto para inferencia y devuelve valores en unidades físicas.
- Validaciones de CSV de entrenamiento para columnas, timestamps, datos numéricos y cantidad mínima de muestras.
- Regularización horaria, deduplicación, interpolación temporal y filtrado STL robusto antes de formar las ventanas.
- Ventanas de 168 horas para predicción a 1, 6, 12, 24, 48 y 72 horas.
- Registro de anomalías STL en `models/metadata.json`.
- TensorFlow se mantiene fuera de la imagen de producción para no sobrecargar la VPS.

### Frontend PWA

Ubicación: `services/frontend/`

- React, TypeScript, Vite y Leaflet.
- Dashboard responsive para escritorio y móvil.
- Mapa de Guatemala con las cinco zonas.
- Temperatura, humedad, viento, presión, UV, IRC y nivel de alerta.
- Pronóstico multi-horizonte.
- Actualización automática cada 60 segundos.
- Manifest PWA y service worker básico.
- Nginx edge con proxy hacia API y frontend.

### Operación y documentación

- `.env.example` con variables configurables.
- `README.md` con arranque, estructura y entrenamiento.
- `ops/README.md` con despliegue en VPS.
- `ops/backup.sh` para dumps de PostgreSQL.
- `ops/validate-env.sh` para rechazar secretos ausentes o de ejemplo.
- `ops/smoke-test.sh` para validar API, PostgreSQL y el flujo principal.
- `ops/migrate.sh` para aplicar las migraciones SQL de forma reproducible.
- `docs/` con documentación de usuario, desarrollo, arquitectura, API, datos/ML, despliegue, operación, configuración, seguridad, pruebas, modelo de datos, trazabilidad y glosario.
- `Makefile` con comandos de build, logs, pruebas, backup, validación de entorno y smoke test.
- `.gitignore` para secretos, dependencias, modelos y datos locales.

## Validaciones realizadas

- `docker compose config --quiet`: correcto.
- `python3 -m compileall services/ml services/ingestion services/ml-training`: correcto.
- Build local del frontend: correcto.
- Build local de la API: correcto después de corregir el tipado de JWT.
- `docker compose build`: correcto para API, frontend, ML, ingesta y worker.
- Stack Docker levantado correctamente.
- PostgreSQL arrancó saludable.
- TimescaleDB y PostGIS se inicializaron correctamente.
- `GET /api/health`: respondió correctamente.
- Servicio ML respondió con `baseline-persistence`.
- Nginx edge respondió y enroutó la API.
- API overview respondió con las cinco zonas.
- `GET /api/data-quality` respondió con estado de fuentes y conteos por calidad.
- `GET /api/zones/Guatemala/interpolated` respondió una estimación IDW con dos estaciones.
- Flujo completo revalidado el 2026-08-16: 15 observaciones, 30 predicciones, 30 alertas y seis predicciones por cada una de las cinco zonas.
- Flujo seguro revalidado: 20 observaciones, 60 predicciones, 60 alertas y login administrativo correcto.
- Pruebas unitarias de ML (3), riesgo (3), ingesta simulada (2) y deduplicación de alertas (1) pasaron dentro de sus imágenes Docker.
- Pruebas Docker actualizadas: 15 pruebas de ingesta/ciencia, 3 de ML y 3 de preprocesamiento temporal pasaron.
- `make smoke` pasó con cinco zonas y seis predicciones por zona.
- `make migrate` pasó de forma idempotente y dejó la migración científica aplicada.
- La base contiene 219.120 observaciones históricas de `open-meteo-archive` entre 2021-01-01 y 2025-12-31, más observaciones actuales de `open-meteo`.
- Backup lógico generado y restaurado correctamente en una base temporal usando `timescaledb_pre_restore()`/`timescaledb_post_restore()`.
- Build actualizado de API y frontend pasó después de la corrección del contrato ML.
- Migración `003_data_quality_science.sql` aplicada correctamente al PostgreSQL local.

## Correcciones aplicadas durante la integración

1. Se cambió el arranque Python a módulos: `python -m app.ingest` y `python -m app.worker`.
2. Se agregó `app.set('trust proxy', 1)` en Express para el rate limiter detrás de Nginx.
3. Se serializó el payload de Open-Meteo con `json.dumps` antes de guardarlo en PostgreSQL.
4. Se agregaron tres intentos con backoff a las solicitudes de Open-Meteo.
5. Se eliminaron los secretos por defecto del arranque Compose y se agregó validación de `.env`.
6. Se agregaron pruebas de persistencia de observaciones, serialización del payload y registro de errores de fuente.
7. Se agregó restauración temporal de backups con el ciclo requerido por TimescaleDB.

## Estado actual

- El stack queda levantado en el entorno local con API, ingesta, worker, ML, frontend, Nginx, PostgreSQL y Redis activos; no se ejecutó `docker compose down -v`.
- Los volúmenes de PostgreSQL y Redis permanecen intactos.
- `.env` local contiene secretos generados y está excluido por `.gitignore`.
- La ingesta y el worker guardan datos correctamente; Open-Meteo respondió para las cinco zonas durante la revalidación.
- NASA POWER y OpenWeatherMap tienen adaptadores y configuración, pero permanecen desactivados hasta configurar credenciales/cuotas de producción.
- El modelo activo sigue siendo `baseline-persistence` porque todavía no existe un artefacto LSTM entrenado con datos históricos reales.
- El host no tiene dependencias Python instaladas; las pruebas Python se ejecutan dentro de las imágenes Docker.

## Trabajo pendiente prioritario

### 1. Seguridad antes de publicar

- Configurar dominio y HTTPS con Certbot/Let’s Encrypt.
- Restringir SSH por clave y firewall.
- No publicar PostgreSQL ni Redis.
- Programar backups externos y probar restauración.

### 2. Pruebas

- Ejecutar periódicamente `make restore-test BACKUP=...` con un backup reciente.

### 3. Funcionalidades pendientes del PDF

- Activar NASA POWER/OpenWeatherMap en el `.env` de la VPS, configurar sus credenciales cuando corresponda y monitorear sus límites/cuotas.
- Cargar datos históricos de al menos cinco años y revisar su cobertura/calidad real.
- Reemplazar baseline por LSTM validado con datos reales.
- Ejecutar calibración del IRC con eventos confirmados y revisar métricas de precisión/recall.
- Añadir exportación GeoJSON y visualización frontend de la interpolación si el alcance final la requiere.
- Añadir Web Push y correo SMTP reales.
- Completar panel administrativo institucional.
- Completar API keys, planes, webhooks y rate limits diferenciados.
- Generar reportes PDF y auditoría administrativa.
- Añadir métricas y monitoreo de producción.

## Decisiones técnicas vigentes

- Redis Streams reemplaza Kafka en la primera versión para mantener el consumo compatible con una VPS económica.
- El entrenamiento ocurre offline; la VPS ejecuta inferencia.
- El baseline es intencional y visible; no debe presentarse como LSTM entrenado.
- Se usan siete variables para resolver la inconsistencia del PDF entre variables descritas y dimensión de entrada propuesta.
- El sistema es complementario a INSIVUMEH y CONRED.
- La arquitectura actual está pensada para MVP y tráfico bajo, no para alta disponibilidad real.

## Cómo continuar

1. Probar visualmente el dashboard en `http://localhost`.
2. Validar restauración de backup.
3. Activar las fuentes adicionales y cargar históricos de al menos cinco años.
4. Entrenar y evaluar el LSTM con datos reales y revisar MAE, RMSE, R² y MAPE por variable/horizonte.
5. Importar eventos confirmados, calibrar/evaluar el IRC y revisar las alertas con el equipo institucional.
6. Preparar HTTPS, firewall, backups externos y monitoreo de la VPS siguiendo `ops/README.md`.
