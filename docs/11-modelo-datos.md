# Modelo de datos

## Diagrama entidad-relación

```mermaid
erDiagram
    USERS {
        uuid id PK
        text email UK
        text password_hash
        user_role role
        boolean is_active
    }
    ZONES {
        uuid id PK
        text department UK
        double center_lat
        double center_lon
        geography boundary
    }
    STATIONS {
        uuid id PK
        text source
        text external_id
        uuid zone_id FK
        geography location
    }
    OBSERVATIONS {
        timestamptz observed_at PK
        uuid station_id PK,FK
        double temperature_c
        double precipitation_mm
        double humidity_pct
        double wind_kmh
        double pressure_hpa
        double cloud_pct
        double uv_index
        text quality_status
        boolean is_training_eligible
    }
    PREDICTIONS {
        timestamptz issued_at PK
        timestamptz valid_at
        uuid zone_id PK,FK
        int horizon_hours PK
        text model_version
    }
    ALERT_CONFIG {
        uuid zone_id PK,FK
        double alpha_p
        double alpha_v
        double alpha_h
        double alpha_t
    }
    ALERTS {
        uuid id PK
        uuid zone_id FK
        alert_level level
        double score
        text dedupe_key UK
    }
    SUBSCRIPTIONS {
        uuid id PK
        uuid user_id FK
        uuid zone_id FK
    }
    SOURCE_STATUS {
        text source PK
        timestamptz last_success_at
        text last_error
    }
    RISK_EVENTS {
        uuid id PK
        uuid zone_id FK
        timestamptz occurred_at
        boolean confirmed
    }
    ALERT_EVALUATIONS {
        uuid id PK
        uuid alert_id FK
        uuid event_id FK
        boolean matched
    }

    ZONES ||--o{ STATIONS : contains
    STATIONS ||--o{ OBSERVATIONS : records
    ZONES ||--o{ PREDICTIONS : receives
    ZONES ||--|| ALERT_CONFIG : configures
    ZONES ||--o{ ALERTS : produces
    USERS ||--o{ SUBSCRIPTIONS : owns
    ZONES ||--o{ SUBSCRIPTIONS : targets
    ZONES ||--o{ RISK_EVENTS : records
    ALERTS ||--o{ ALERT_EVALUATIONS : evaluated
    RISK_EVENTS ||--o{ ALERT_EVALUATIONS : matches
```

Texto alternativo: una zona contiene estaciones, cada estación registra observaciones; la zona recibe predicciones, genera alertas y tiene configuración IRC. Usuarios pueden suscribirse a zonas. Los eventos confirmados se relacionan con evaluaciones de alertas.

El bloque es Mermaid editable y refleja las tablas de db/init/001_schema.sql y db/migrations/003_data_quality_science.sql.

## Tablas principales

### users

Usuarios de la aplicación con roles citizen, farmer, institutional_admin y system_admin. El arranque crea un usuario system_admin desde ADMIN_EMAIL y ADMIN_PASSWORD si aún no existe.

### zones

Cinco departamentos iniciales, con centro geográfico y polígono PostGIS. department es único y se utiliza en las rutas API.

### stations

Identifica fuente, id externo, zona y posición. La combinación source + external_id es única.

### observations

Serie temporal por estación. La clave primaria combina observed_at y station_id. Contiene variables climáticas, payload original y metadatos de calidad.

### predictions

Serie temporal de inferencia por zona. La clave primaria combina issued_at, zone_id y horizon_hours. Los horizontes permitidos son 1, 6, 12, 24, 48 y 72 horas.

### alert_config

Pesos IRC por zona. El esquema exige valores no negativos y suma exacta de 1.0. La migración agrega metadatos de calibración.

### alerts

Alerta calculada por predicción. level usa el enum green, yellow, orange o red. dedupe_key impide duplicación exacta.

### subscriptions

Base para suscripciones por usuario y zona. Web Push y correo no están conectados en el flujo actual.

### source_status

Estado operativo de cada proveedor: último éxito, último error, total de registros y actualización.

### risk_events

Eventos externos o institucionales confirmados. Alimentan calibración del IRC y evaluación de alertas.

### alert_evaluations

Relación entre una alerta y un evento para medir coincidencia, lead_hours y notas de evaluación.

## Extensiones

El esquema inicial habilita:

- pgcrypto para UUID;
- PostGIS para geometrías;
- TimescaleDB para hypertables de series temporales.

## Migraciones

El esquema inicial está en db/init/001_schema.sql. Los datos iniciales están en db/init/002_seed.sql. La calidad, los eventos y las evaluaciones se agregaron en db/migrations/003_data_quality_science.sql.

Aplicar:

    make migrate

Antes de migrar una instalación con datos, ejecutar backup.
