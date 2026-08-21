# Entrenamiento offline

El servicio de producción no instala TensorFlow para mantener bajo el consumo de la VPS.
El entrenamiento debe ejecutarse en una computadora de desarrollo o runner temporal.

El artefacto esperado es:

- `models/climasense.keras`
- `models/metadata.json`
- `models/metrics.json`

`metadata.json` debe incluir como mínimo `model_version`, `lookback` y `features`.
El script genera además `horizons`, `scaler_min` y `scaler_max`; estos límites son
necesarios para que el servicio ML convierta las unidades climáticas a la escala
del entrenamiento y vuelva a unidades físicas después de inferir.
El servicio ML detecta automáticamente el artefacto y, si no existe, usa el baseline de persistencia.
Las métricas se calculan sobre el bloque temporal de validación y se expresan en unidades físicas; MAPE omite valores reales iguales a cero.

Desde la raíz del proyecto también puede ejecutarse el entrenamiento aislado con `make train EPOCHS=30`. Después de generar el artefacto, reinicia el servicio `ml` para cargarlo.
