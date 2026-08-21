# Referencia de la API

## Datos generales

- Base local: http://localhost/api
- Base en VPS: https://<dominio>/api cuando se configure TLS
- Formato: JSON
- Documentación interactiva: GET /api/docs
- Límite global actual: 120 solicitudes por minuto por identidad de rate limiting de Express
- CORS: controlado por FRONTEND_ORIGIN

Los endpoints de lectura actuales no exigen JWT en el código del MVP. El endpoint de login emite un JWT, pero todavía no existe middleware de autorización aplicado a las rutas de lectura o administración.

## Respuestas y errores

| Código | Uso |
|---|---|
| 200 | Consulta exitosa. |
| 400 | Parámetros o cuerpo inválido. |
| 401 | Credenciales inválidas en login. |
| 429 | Se excedió el límite de solicitudes. |
| 500 | Error interno no controlado. |
| 503 | API sin conexión a la base en /health. |

El manejador general devuelve { "error": "Error interno del servidor" } para errores no controlados. Los mensajes de validación específicos dependen de la ruta.

## Endpoints

### GET /api/health

Comprueba conexión API-PostgreSQL.

    curl http://localhost/api/health

Respuesta:

    {
      "status": "ok",
      "service": "api",
      "timestamp": "2026-08-20T19:50:51.838Z"
    }

### GET /api/overview

Devuelve el resumen por las cinco zonas: observación priorizada, predicciones recientes y alerta vigente.

    curl http://localhost/api/overview

La respuesta contiene generatedAt y zones[]. Cada zona incluye id, name, department, coordenadas, current, predictions y alert.

### GET /api/zones

Lista las zonas con centro y geometría GeoJSON.

    curl http://localhost/api/zones

### GET /api/zones/:department/predictions

Devuelve predicciones recientes de un departamento.

    curl 'http://localhost/api/zones/Guatemala/predictions'

Campos principales: issuedAt, validAt, horizonHours, las siete variables climáticas, confidenceLow, confidenceHigh y modelVersion.

### GET /api/alerts?limit=50

Lista alertas ordenadas de más reciente a más antigua.

    curl 'http://localhost/api/alerts?limit=20'

limit se limita internamente a 100. Cada elemento incluye zona, nivel, score, título, mensaje y vigencia.

### GET /api/metrics

Devuelve conteo de predicciones, última emisión y versión de modelo por departamento.

    curl http://localhost/api/metrics

### GET /api/data-quality

Devuelve estado de cada fuente y conteo de observaciones por estado de calidad.

    curl http://localhost/api/data-quality

Respuesta mínima observada:

    {
      "sources": [
        {
          "source": "open-meteo",
          "lastSuccessAt": "2026-08-20T19:50:08.942Z",
          "lastError": null,
          "recordsTotal": "355",
          "updatedAt": "2026-08-20T19:50:08.942Z"
        }
      ],
      "observations": [
        { "source": "open-meteo", "qualityStatus": "valid", "count": 349 }
      ]
    }

### GET /api/zones/:department/interpolated

Calcula IDW sobre las estaciones de una zona.

Parámetros query:

| Parámetro | Requerido | Valores |
|---|---:|---|
| variable | No | temperature_c, precipitation_mm, humidity_pct, wind_kmh, pressure_hpa, cloud_pct, uv_index. Default: temperature_c. |
| lat | Sí | Latitud entre -90 y 90. |
| lon | Sí | Longitud entre -180 y 180. |
| power | No | Mayor que 0 y hasta 10. Default: 2. |

Ejemplo:

    curl 'http://localhost/api/zones/Guatemala/interpolated?variable=temperature_c&lat=14.6349&lon=-90.5069&power=2'

Respuesta:

    {
      "department": "Guatemala",
      "variable": "temperature_c",
      "latitude": 14.6349,
      "longitude": -90.5069,
      "power": 2,
      "value": 28.1,
      "stationCount": 2,
      "nearestDistanceKm": 0
    }

Si no existen puntos válidos, value, stationCount y nearestDistanceKm reflejan la ausencia de datos según el cálculo IDW.

### POST /api/auth/login

Valida el usuario bootstrap contra la tabla users y devuelve un JWT.

Solicitud:

    curl -X POST http://localhost/api/auth/login \
      -H 'Content-Type: application/json' \
      -d '{"email":"admin@example.invalid","password":"use-a-local-secret"}'

El usuario real se configura mediante ADMIN_EMAIL y ADMIN_PASSWORD; nunca documente ni comparta su valor real.

Respuestas de error:

- 400: correo inválido o contraseña de menos de ocho caracteres.
- 401: usuario inexistente, inactivo o contraseña incorrecta.

## Servicio ML

El servicio ML no se expone por edge en el Compose actual. Dentro de la red Docker:

    curl http://ml:8000/health

Contrato de predicción:

    {
      "latest": {
        "temperature_c": 24,
        "precipitation_mm": 0,
        "humidity_pct": 70,
        "wind_kmh": 10,
        "pressure_hpa": 850,
        "cloud_pct": 30,
        "uv_index": 5
      },
      "sequence": []
    }

La respuesta incluye generated_at, model_version y seis elementos en forecasts. El worker actual envía sequence: []; cuando se usa un modelo entrenado, el predictor rellena la ventana con el último vector disponible. Esto es una limitación conocida para validar antes de producción.

## Referencia de mantenimiento

La fuente de verdad de las rutas es services/api/src/index.ts. Si se agrega una ruta, actualizar esta referencia, el objeto OpenAPI de la API y las pruebas de smoke o integración correspondientes.

