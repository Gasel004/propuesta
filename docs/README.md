# Documentación de ClimaSense

Documentación técnica y de uso del sistema ClimaSense, una plataforma Dockerizada de monitoreo, predicción y alerta climática para Guatemala.

## Estado de este documento

- Versión documental: `0.1`
- Fecha: `2026-08-20`
- Idioma: español
- Fuente principal: código y configuración existentes en este repositorio
- Alcance: MVP ejecutable localmente y desplegable en una VPS mediante Docker Compose

La documentación no presenta como terminado aquello que la propuesta original describe, pero que todavía no está implementado. Las etiquetas utilizadas son:

- **Implementado:** comprobado en código, pruebas o ejecución del stack.
- **Parcial:** existe una base funcional, pero falta integración, cobertura o validación de producción.
- **Pendiente:** está descrito en la propuesta o preparado como extensión, pero no forma parte del flujo actual.

## Recorridos recomendados

| Necesidad | Documento |
|---|---|
| Usar el dashboard | [Manual de usuario](01-manual-usuario.md) |
| Levantar el proyecto localmente | [Desarrollo local](02-desarrollo-local.md) |
| Entender los servicios y flujos | [Arquitectura](03-arquitectura.md) |
| Integrar la API | [Referencia API](04-api.md) |
| Entender fuentes, calidad, IRC y ML | [Datos y aprendizaje automático](05-datos-calidad-ml.md) |
| Desplegar en una VPS | [Despliegue VPS](06-despliegue-vps.md) |
| Operar y diagnosticar | [Runbook operativo](07-operacion-runbook.md) |
| Configurar ambientes | [Configuración](08-configuracion.md) |
| Revisar controles de seguridad | [Seguridad](09-seguridad.md) |
| Ejecutar verificaciones | [Pruebas y validación](10-pruebas.md) |
| Consultar tablas y relaciones | [Modelo de datos](11-modelo-datos.md) |
| Comparar propuesta y MVP | [Trazabilidad](12-trazabilidad-propuesta.md) |
| Consultar términos | [Glosario](13-glosario.md) |

## Inicio rápido

Desde la raíz del proyecto:

```sh
cp .env.example .env
# Cambiar los valores de ejemplo, especialmente los secretos.
make check-env
make up
make smoke
```

Luego abrir `http://localhost` y consultar `http://localhost/api/docs`.

## Vista general

```mermaid
flowchart LR
    U[Usuario] --> W[Nginx edge]
    W --> F[Frontend React PWA]
    W --> A[API Express]
    A --> DB[(PostgreSQL + TimescaleDB + PostGIS)]
    A --> R[(Redis Streams)]
    A --> M[Servicio ML FastAPI]
    I[Ingesta] --> S[Open-Meteo y fuentes opcionales]
    S --> I
    I --> DB
    WK[Worker] --> DB
    WK --> M
    WK --> R
    T[Entrenamiento offline] --> ART[models y artefactos opcionales]
    ART --> M
```

**Texto alternativo:** el tráfico web entra por Nginx hacia el frontend o la API; la ingesta consulta proveedores y guarda observaciones; el worker usa ML, calcula alertas y publica eventos en Redis; el entrenamiento produce artefactos que el servicio ML puede cargar.

## Fuentes consultadas

- `ClimaSense - Propuesta de Proyecto de Graduacion.pdf`: objetivos, alcance, fundamentos matemáticos y funcionalidades propuestas.
- `docker-compose.yml`: servicios, dependencias, volúmenes y variables de despliegue.
- `db/init/001_schema.sql`, `db/init/002_seed.sql` y `db/migrations/003_data_quality_science.sql`: modelo de persistencia.
- `services/api/src/index.ts`, `services/api/src/science.ts`: API y cálculo IDW.
- `services/ingestion/app/*.py`: proveedores, ingesta, validación, histórico y worker.
- `services/ml/app/*.py` y `services/ml-training/*.py`: inferencia, entrenamiento, STL, ventanas y calibración.
- `services/frontend/src/*`: pantallas y comportamiento del dashboard.
- `ops/*.sh`, `Makefile`, `README.md` y `ops/README.md`: operación y despliegue.
- Pruebas automatizadas en `services/ingestion/tests`, `services/ml/tests` y `services/ml-training/tests`.

## Estado comprobado al documentar

- El stack Docker local está operativo.
- PostgreSQL contiene observaciones actuales e histórico `open-meteo-archive` entre 2021-01-01 y 2025-12-31.
- `make smoke` valida cinco zonas y seis predicciones por zona.
- El endpoint IDW y el endpoint de calidad de datos responden correctamente.
- No hay artefacto LSTM en `models/`; el servicio ML utiliza `baseline-persistence`.
- NASA POWER y OpenWeatherMap tienen adaptadores, pero están desactivados por configuración.
- No hay eventos confirmados cargados; la calibración estadística del IRC todavía no se ha ejecutado.

## Límites importantes

ClimaSense es una capa complementaria. No reemplaza comunicados oficiales de INSIVUMEH ni declaratorias de CONRED. Las alertas del MVP no deben utilizarse como único criterio para decisiones de emergencia.
