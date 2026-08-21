# Datos, calidad y aprendizaje automático

## Fuentes de datos

| Fuente | Uso | Estado |
|---|---|---|
| Open-Meteo Forecast | Observación actual por centro de departamento | Implementado y activo por defecto. |
| Open-Meteo Archive | Histórico horario | Implementado; el entorno validado tiene datos del 2021-01-01 al 2025-12-31. |
| NASA POWER | Observación complementaria | Adaptador implementado; desactivado por defecto. |
| OpenWeatherMap | Observación complementaria | Adaptador implementado; requiere API key y está desactivado por defecto. |
| INSIVUMEH | Fuente institucional prevista | No integrada en el código actual; requiere acceso y contrato de datos. |

Las fuentes opcionales se guardan como estaciones separadas. El payload original se conserva en source_payload para auditoría.

## Contrato de observación

Las siete variables climáticas usadas por el MVP son:

| Campo | Unidad |
|---|---|
| temperature_c | grados Celsius |
| precipitation_mm | milímetros |
| humidity_pct | porcentaje |
| wind_kmh | kilómetros por hora |
| pressure_hpa | hectopascales |
| cloud_pct | porcentaje |
| uv_index | índice UV |

Cada observación también conserva observed_at, station_id, source_payload, quality_status, quality_flags e is_training_eligible.

## Validación de calidad

Los rangos físicos implementados en services/ingestion/app/scientific.py son:

| Variable | Mínimo | Máximo |
|---|---:|---:|
| temperature_c | -50 | 60 |
| precipitation_mm | 0 | 500 |
| humidity_pct | 0 | 100 |
| wind_kmh | 0 | 250 |
| pressure_hpa | 500 | 1100 |
| cloud_pct | 0 | 100 |
| uv_index | 0 | 20 |

Reglas:

- timestamp inválido, valor no numérico o valor fuera de rango produce quality_status = rejected y is_training_eligible = false;
- valores ausentes producen quality_status = flagged, conservando elegibilidad para que el preprocesamiento pueda imputar;
- la observación no se borra por estar rechazada: queda disponible para auditoría;
- /api/data-quality expone los conteos por fuente y estado;
- el worker solo selecciona observaciones con is_training_eligible = true.

## Histórico

La tarea de carga se ejecuta por bloques de hasta 31 días para no enviar un rango excesivo al proveedor:

    make historical START=2021-01-01 END=2025-12-31

El cargador:

1. consulta las cinco zonas;
2. solicita temperatura, humedad, precipitación, viento, presión, nubosidad y radiación;
3. convierte radiación a una estimación UV acotada;
4. valida cada fila;
5. inserta o actualiza la observación con payload y metadatos de calidad.

La exportación para entrenamiento agrega las estaciones por hora:

    make export-data OUTPUT=data/observations.csv

El CSV resultante contiene timestamp y las siete columnas climáticas requeridas.

## Preprocesamiento temporal

services/ml-training/science.py ejecuta:

1. conversión de timestamp a UTC;
2. ordenamiento;
3. deduplicación mediante promedio por timestamp;
4. remuestreo a una grilla de una hora;
5. interpolación temporal y relleno posterior/anterior;
6. filtro STL robusto con periodo 24 para detectar residuales extremos;
7. reemplazo de anomalías por tendencia más estacionalidad más residuo central.

El entrenamiento registra el conteo de anomalías por variable en metadata.json.

## Ventanas y modelo

- Ventana de entrada: 168 horas.
- Horizontes: 1, 6, 12, 24, 48 y 72 horas.
- Variables de entrada y salida: las siete variables del contrato.
- Escalamiento: Min-Max aprendido exclusivamente en el conjunto usado por el entrenamiento.
- Arquitectura: entrada 168 x 7, LSTM de 128 unidades, Dropout 0.2, Dense y Reshape a seis horizontes.
- Optimización: Adam con learning rate 0.001.
- Pérdida: MSE.
- Validación: división temporal aproximada 80/20 y EarlyStopping con paciencia 5.
- Métricas: MAE, RMSE, R2 y MAPE por variable y horizonte en unidades físicas.

Ejecutar desde la raíz:

    make train EPOCHS=30 BATCH_SIZE=32

Artefactos esperados:

- models/climasense.keras
- models/metadata.json
- models/metrics.json

No se debe copiar un modelo parcial a producción. El servicio ML cambia desde baseline-persistence solo cuando puede cargar el modelo y metadata con límites del escalador válidos.

## Estado ML actual

Al documentar:

- el pipeline de entrenamiento está implementado;
- el directorio models no contiene un artefacto LSTM;
- la inferencia activa es baseline-persistence;
- el worker envía sequence vacía al servicio ML, por lo que una futura activación de LSTM debe incorporar una ventana histórica real para validar el comportamiento esperado;
- la evaluación formal con datos reales aún no está cerrada.

## Índice de Riesgo Climático

El IRC usa cuatro variables normalizadas:

- precipitación: rango de riesgo 0-50 mm;
- viento: 0-80 km/h;
- humedad: 40-100 %;
- temperatura: 10-40 grados Celsius.

Pesos iniciales por zona:

- alpha_p = 0.40;
- alpha_v = 0.25;
- alpha_h = 0.20;
- alpha_t = 0.15.

El score se recorta al rango 0-1. Clasificación:

| Score | Nivel |
|---:|---|
| menor que 0.25 | green |
| 0.25 a menor que 0.50 | yellow |
| 0.50 a menor que 0.75 | orange |
| 0.75 o superior | red |

El worker genera un alert por predicción, usa dedupe_key para evitar duplicados y publica en Redis Streams únicamente niveles distintos de green.

## Calibración del IRC

El flujo requiere eventos confirmados. CSV mínimo:

    department,occurred_at,event_type,severity,source

Columnas opcionales:

    confirmed,precipitation_mm,wind_kmh,temperature_c,notes

Comandos:

    make load-events EVENTS=data/risk_events.csv
    make calibrate-irc MIN_EVENTS=10
    make evaluate-alerts TOLERANCE_HOURS=6

La calibración:

- cruza eventos confirmados con observaciones cercanas;
- construye controles fuera de ventanas de eventos;
- ajusta una regresión logística balanceada;
- conserva coeficientes no negativos normalizados;
- actualiza alert_config y registra versión, muestras, fecha y métricas.

El entorno documentado no contiene eventos confirmados, por lo que la calibración todavía no se ha ejecutado.


