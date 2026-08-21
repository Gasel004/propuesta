# Pruebas y validación

## Objetivo

Las pruebas se dividen en sintaxis/build, unitarias, integración del stack y validaciones operativas. Todas deben ejecutarse con datos de prueba o datos ya disponibles sin exponer secretos.

## Matriz de verificaciones

| Área | Comando o evidencia | Estado documentado |
|---|---|---|
| Compose | docker compose config --quiet | Aprobado. |
| Python | python3 -m compileall services/ml services/ingestion services/ml-training | Aprobado. |
| API | cd services/api && npm run build | Aprobado. |
| Frontend | cd services/frontend && npm run build | Aprobado previamente. |
| Ingesta y ciencia | unittest discover en imagen ingestion | 15 pruebas aprobadas. |
| Predictor | unittest discover en imagen ml | 3 pruebas aprobadas. |
| Entrenamiento temporal | unittest discover en imagen training | 3 pruebas aprobadas. |
| Migraciones | make migrate | Aprobado e idempotente en el entorno local. |
| API pública | make smoke | Aprobado: cinco zonas y seis predicciones por zona. |
| IDW | GET /api/zones/Guatemala/interpolated | Respuesta comprobada con dos estaciones. |
| Calidad | GET /api/data-quality | Respuesta comprobada con estados y conteos. |
| Backup | make restore-test | Restauración temporal validada previamente. |

## Ejecutar las pruebas

### Compilación y builds

    make test

Este target compila Python y ejecuta builds de frontend y API. No reemplaza los comandos de pruebas unitarias de las imágenes.

### Unitarias de ingesta

    docker compose run --rm --no-deps \
      -v "$PWD/services/ingestion/tests:/app/tests:ro" \
      ingestion python -m unittest discover -s /app/tests -p 'test_*.py'

### Unitarias de ML

    docker compose run --rm --no-deps \
      -v "$PWD/services/ml/tests:/app/tests:ro" \
      ml python -m unittest discover -s /app/tests -p 'test_*.py'

### Preprocesamiento

    docker compose --profile training run --rm --no-deps \
      --entrypoint python \
      -v "$PWD/services/ml-training/tests:/app/tests:ro" \
      training -m unittest discover -s /app/tests -p 'test_*.py'

### Smoke test

    make smoke

El smoke test consulta health y overview por Nginx, comprueba cinco zonas y seis predicciones por zona, y verifica conteos positivos de observaciones, predicciones y alertas en PostgreSQL.

## Pruebas manuales de API

    curl -fsS http://localhost/api/health
    curl -fsS http://localhost/api/data-quality
    curl -fsS 'http://localhost/api/zones/Guatemala/interpolated?variable=temperature_c&lat=14.6349&lon=-90.5069&power=2'

## Criterios de aceptación del MVP

- los contenedores esenciales inician;
- PostgreSQL y Redis están healthy;
- la API responde por Nginx;
- las cinco zonas aparecen en overview;
- cada zona tiene seis predicciones;
- la ingesta registra observaciones;
- el worker persiste predicciones y alertas;
- la calidad de datos es consultable;
- las funciones científicas tienen pruebas unitarias;
- ningún secreto aparece en la documentación o salidas de prueba.

## Validaciones pendientes

No se consideran cerradas por las pruebas actuales:

- calidad estadística del LSTM con histórico real;
- cumplimiento de umbrales académicos de MAE, RMSE, R2 y MAPE;
- calibración del IRC con eventos confirmados institucionales;
- conectividad y cuotas reales de NASA POWER/OpenWeatherMap;
- comportamiento de Web Push, SMTP, WebSocket, reportes PDF y panel administrativo;
- carga, concurrencia, observabilidad y recuperación de una VPS pública;
- autorización por roles aplicada a endpoints privados.

