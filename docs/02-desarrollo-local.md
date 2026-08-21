# Desarrollo local

## Objetivo

Esta guía permite a una persona desarrolladora levantar el MVP, modificar un servicio y verificar que el cambio no rompa el flujo principal.

## Requisitos

- Docker Engine.
- Docker Compose Plugin (docker compose).
- make y un shell compatible con scripts POSIX.
- curl, python3 y pdftotext son útiles para verificaciones locales.
- Node.js y npm solo son necesarios para ejecutar frontend/API fuera de Docker.

TensorFlow, PostgreSQL, TimescaleDB, PostGIS, Redis y las dependencias Python se ejecutan dentro de imágenes Docker en el flujo recomendado.

## Preparar el entorno

    cd /ruta/al/proyecto
    cp .env.example .env

Edite .env y reemplace todos los valores change-this-*. Como mínimo deben estar configurados POSTGRES_PASSWORD, DATABASE_URL, JWT_SECRET y ADMIN_PASSWORD. No versionar .env.

Valide antes de iniciar:

    make check-env
    docker compose config --quiet

## Levantar el stack

    make up
    make smoke

make up ejecuta docker compose up -d --build. El primer arranque puede tardar mientras se construyen imágenes y se inicializa PostgreSQL.

Comandos útiles:

    docker compose ps
    docker compose logs --tail=100 api ingestion worker ml
    docker compose logs -f --tail=100

## Estructura del repositorio

    db/init/                 Esquema inicial y datos semilla
    db/migrations/           Migraciones posteriores al esquema inicial
    services/api/            API REST Express + TypeScript
    services/frontend/       PWA React + Leaflet
    services/ingestion/      Proveedores, ingesta, calidad y worker
    services/ml/             Inferencia FastAPI
    services/ml-training/    Entrenamiento, STL, calibración y evaluación
    ops/                     Backups, migraciones, smoke test y Nginx
    models/                  Artefactos ML opcionales; no se versionan
    data/                    CSV histórico o de entrenamiento; revisar sensibilidad
    docs/                    Documentación del proyecto

## Flujo de cambio recomendado

1. Identifique el servicio y la fuente de verdad correspondiente.
2. Modifique el código y agregue o ajuste una prueba.
3. Ejecute verificaciones locales del lenguaje.
4. Construya la imagen afectada.
5. Recree solo el servicio afectado y reinicie edge si cambió la IP del API.
6. Ejecute las pruebas Docker y make smoke.
7. Actualice la documentación si cambió un endpoint, variable, comando o flujo.

## Migraciones

Las tablas y extensiones iniciales se crean al inicializar el volumen de PostgreSQL. Las migraciones posteriores están en db/migrations/ y se aplican con:

    make migrate

El script ejecuta cada archivo SQL con ON_ERROR_STOP=1. Las migraciones actuales están diseñadas para poder repetirse; aun así, realice un backup antes de aplicar cambios en una VPS.

## Pruebas dentro de Docker

Pruebas de ingesta, proveedores, worker, riesgo, calidad e histórico:

    docker compose run --rm --no-deps \
      -v "$PWD/services/ingestion/tests:/app/tests:ro" \
      ingestion python -m unittest discover -s /app/tests -p 'test_*.py'

Pruebas del predictor:

    docker compose run --rm --no-deps \
      -v "$PWD/services/ml/tests:/app/tests:ro" \
      ml python -m unittest discover -s /app/tests -p 'test_*.py'

Pruebas de regularización, STL y ventanas:

    docker compose --profile training run --rm --no-deps \
      --entrypoint python \
      -v "$PWD/services/ml-training/tests:/app/tests:ro" \
      training -m unittest discover -s /app/tests -p 'test_*.py'

El target make test compila Python y construye frontend/API; las pruebas unitarias Python anteriores se ejecutan explícitamente dentro de sus imágenes.

## Desarrollo sin Docker

API:

    cd services/api
    npm install
    npm run dev

Frontend:

    cd services/frontend
    npm install
    npm run dev

Para Python se requieren las dependencias descritas en services/ingestion/requirements.txt, services/ml/requirements.txt y services/ml-training/requirements.txt. El flujo integral recomendado sigue siendo Docker Compose.

## Cambios de contrato

Cuando se cambie una respuesta API, una columna, una variable de entorno o el orden de FEATURES, actualizar simultáneamente:

- código consumidor y productor;
- pruebas;
- Referencia API, Configuración o Modelo de datos;
- IMPLEMENTATION_STATUS.md si cambia el estado del MVP.

