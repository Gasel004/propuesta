# Trazabilidad entre propuesta y MVP

## Criterio

La propuesta PDF es el origen de objetivos y alcance académico. El repositorio es la fuente de verdad del comportamiento ejecutable. La tabla siguiente evita confundir una funcionalidad descrita con una funcionalidad ya disponible.

## Objetivos específicos

| Objetivo de la propuesta | Estado | Evidencia o pendiente |
|---|---|---|
| Pipeline de ingesta en tiempo real y múltiples fuentes | Parcial | Open-Meteo está activo; adaptadores NASA/OpenWeather existen pero están desactivados; INSIVUMEH no está integrado. |
| LSTM hasta 72 horas | Parcial | Entrenamiento multi-horizonte está implementado; no hay artefacto LSTM activo y worker no envía secuencia histórica real. |
| IRC por zona | Implementado | scientific.py, worker, alert_config y niveles green/yellow/orange/red. |
| PWA con mapa e interpolación | Parcial | Dashboard y endpoint IDW funcionan; faltan capas avanzadas, exportación y visualizaciones históricas de la propuesta. |
| Panel administrativo institucional | Pendiente | Existe login bootstrap, pero no panel ni gestión de roles desde UI. |
| Retroalimentación con métricas | Parcial | train.py genera MAE, RMSE, R2 y MAPE; falta ejecutar con modelo real y agregar evaluación continua de predicción contra observación. |
| Microservicios escalables y alta disponibilidad | Parcial | Servicios separados y Compose funcionan; no hay HA, réplicas, monitoreo centralizado ni failover. |
| Documentar desarrollo y fundamento | Implementado | Este conjunto de documentos, README y estado de implementación. |

## Funcionalidades del documento de propuesta

| Funcionalidad | Estado real |
|---|---|
| Dashboard principal | Implementado: mapa, resumen por zona, IRC, condiciones actuales y seis horizontes. |
| Bandas de incertidumbre | Parcial: API/ML devuelven confidence_low y confidence_high; frontend no las grafica. |
| Predicción de probabilidad de lluvia | Pendiente: no existe campo separado; se maneja precipitation_mm. |
| Detección de tipos de evento | Pendiente: no hay clasificador de tormenta, niebla, ola de calor, etc. |
| Alertas en dashboard | Implementado. |
| Web Push y correo | Pendiente. |
| Suscripción granular | Parcial: tabla subscriptions existe; no hay endpoints/UI de gestión. |
| Histórico con filtros | Parcial: carga y exportación existen; no hay consulta UI de históricos. |
| Reportes PDF | Pendiente. |
| Panel institucional | Pendiente. |
| API REST y Swagger | Implementado, con documentación OpenAPI resumida. |
| API keys, planes y webhooks | Pendiente. |
| IDW | Implementado en función y endpoint; exportación GeoJSON adicional pendiente. |
| STL y ventanas | Implementado en pipeline offline. |
| Calibración IRC | Implementado en scripts; requiere eventos confirmados. |

## Diferencias técnicas relevantes

- La propuesta menciona Kafka; el MVP usa Redis Streams.
- La propuesta menciona AWS y servicios administrados; el MVP usa Docker Compose y volúmenes locales.
- La propuesta propone React 19/Tailwind/Recharts; el frontend actual usa React 18, CSS propio y Leaflet.
- La propuesta menciona ocho variables en una sección, pero el contrato actual utiliza siete: temperatura, precipitación, humedad, viento, presión, nubosidad y UV.
- La propuesta describe WebSocket; el frontend actual usa polling de 60 segundos.
- La propuesta considera API keys y autorización por roles; el código actual solo implementa login JWT bootstrap sin middleware aplicado a rutas.
- La propuesta describe retención automática; no existe una política automática de retención configurada en Compose o SQL.

## Pendientes priorizados

1. Obtener y validar eventos confirmados de INSIVUMEH/CONRED.
2. Completar una corrida LSTM fuera de la VPS y comprobar métricas contra umbrales académicos.
3. Incorporar una secuencia histórica real al worker antes de activar el LSTM.
4. Integrar autorización, panel institucional, Web Push/SMTP y auditoría.
5. Añadir monitoreo, alertas de infraestructura, TLS y backups externos.

