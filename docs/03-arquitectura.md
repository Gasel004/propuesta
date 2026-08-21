# Arquitectura del sistema

## Propósito y límites

ClimaSense es un MVP de baja escala para cinco departamentos de Guatemala. La arquitectura actual está optimizada para desplegarse en una VPS económica con Docker Compose. No debe describirse como alta disponibilidad multi-nodo: no hay balanceador, réplica de PostgreSQL, Kafka administrado ni despliegue multi-región en el repositorio actual.

## Componentes reales

| Componente | Tecnología | Responsabilidad |
|---|---|---|
| edge | Nginx 1.27 Alpine | Expone HTTP y enruta /api al API; entrega el frontend. |
| frontend | React, TypeScript, Vite, Leaflet | Dashboard PWA, mapa, selección de zona y predicciones. |
| api | Node.js, Express, TypeScript | Resumen, zonas, predicciones, alertas, calidad, IDW, métricas y login. |
| ingestion | Python | Consulta proveedores y persiste observaciones. |
| worker | Python | Solicita predicciones, calcula IRC, persiste alertas y publica en Redis. |
| ml | FastAPI, NumPy; TensorFlow solo si existe artefacto | Inferencia LSTM o fallback baseline-persistence. |
| training | TensorFlow, pandas, statsmodels, scikit-learn | Perfil offline para históricos, STL, entrenamiento y calibración. |
| postgres | PostgreSQL 16 con TimescaleDB/PostGIS | Persistencia temporal, relacional y geoespacial. |
| redis | Redis 7 | Redis Streams para alertas no verdes. |

## Diagrama de componentes

```mermaid
flowchart TB
    subgraph Cliente
        B[Navegador móvil o escritorio]
    end

    subgraph VPS[Docker Compose en VPS]
        E[edge Nginx]
        F[frontend React + Leaflet]
        A[api Express + TypeScript]
        I[ingestion Python]
        W[worker Python]
        M[ml FastAPI]
        P[(postgres TimescaleDB + PostGIS)]
        R[(redis Streams)]
    end

    subgraph Proveedores
        OM[Open-Meteo]
        OA[Open-Meteo Archive]
        NP[NASA POWER opcional]
        OW[OpenWeatherMap opcional]
    end

    B --> E
    E --> F
    E --> A
    I --> OM
    I --> NP
    I --> OW
    OA --> I
    I --> P
    W --> P
    W --> M
    W --> R
    A --> P
    A --> M
    A --> R
```

Texto alternativo: el navegador llega a Nginx; Nginx distribuye el dashboard o las llamadas API. La ingesta consulta fuentes y escribe PostgreSQL. El worker consulta PostgreSQL y ML, escribe predicciones/alertas y publica alertas no verdes en Redis. La API lee PostgreSQL y consulta ML cuando corresponde.

El bloque anterior es Mermaid editable. Para renderizarlo, debe colocarse dentro de un bloque de código Mermaid en un visor compatible.

## Ciclo operativo

```mermaid
sequenceDiagram
    participant S as Fuente meteorológica
    participant I as ingestion
    participant DB as PostgreSQL
    participant W as worker
    participant ML as ml
    participant R as Redis Streams
    participant API as API
    participant UI as Dashboard

    loop cada 900 segundos por defecto
        I->>S: Solicita observación actual
        S-->>I: Payload meteorológico
        I->>I: Normaliza y valida calidad
        I->>DB: Guarda observación y estado de fuente
        W->>DB: Lee observación elegible
        W->>ML: POST /predict
        ML-->>W: Seis horizontes
        W->>DB: Guarda predicciones y alertas
        W->>R: Publica alertas no verdes
    end

    UI->>API: GET /api/overview
    API->>DB: Lee observación, predicciones y alerta más recientes
    DB-->>API: Resumen por zona
    API-->>UI: JSON
```

Texto alternativo: el ciclo comienza en una fuente externa, pasa por validación y almacenamiento, continúa con inferencia y cálculo del IRC, y termina en persistencia, Redis y visualización mediante API.

## Selección de la observación actual

Para cada zona, el worker y el resumen API prefieren fuentes en este orden:

1. open-meteo;
2. openweather;
3. nasa-power;
4. open-meteo-archive;
5. cualquier otra fuente.

La prioridad evita que una fuente histórica reemplace una observación actual cuando ambas tienen datos.

## Persistencia

- observations y predictions se convierten en hypertables de TimescaleDB.
- Las geometrías de zones y stations usan PostGIS.
- alerts conserva una dedupe_key única para evitar alertas duplicadas.
- source_status registra último éxito, último error y total acumulado.
- risk_events y alert_evaluations soportan calibración y revisión posterior.

## Decisiones frente a la propuesta

| Tema | Propuesta PDF | Implementación actual |
|---|---|---|
| Mensajería | Apache Kafka | Redis Streams para mantener bajo el consumo de una VPS. |
| Infraestructura | AWS EC2/RDS/MSK/CloudFront | Docker Compose con PostgreSQL/TimescaleDB/PostGIS y Redis. |
| Frontend | PWA con varias visualizaciones | PWA React con mapa, tarjetas, IRC y seis horizontes. |
| Modelo | LSTM entrenado con histórico | Pipeline LSTM implementado; artefacto no generado actualmente, por lo que ML usa baseline. |
| Notificaciones | Web Push, correo y dashboard | Dashboard y Redis Streams implementados; Web Push y SMTP pendientes. |
| Administración | Panel institucional | Login bootstrap implementado; panel administrativo pendiente. |

## Escalabilidad y límites

La separación de API, ingesta, worker y ML permite escalar contenedores de forma independiente en el futuro. El despliegue actual no incluye replicación, failover automático, observabilidad centralizada ni retención automática documentada; esas capacidades deben añadirse antes de declarar alta disponibilidad.
