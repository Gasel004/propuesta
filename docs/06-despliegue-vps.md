# Despliegue en una VPS

## Perfil objetivo

El despliegue está pensado para una VPS Linux con Docker Engine, Docker Compose Plugin, almacenamiento persistente y acceso de administración por SSH. El Compose actual publica únicamente Nginx; PostgreSQL y Redis permanecen en la red interna de Compose.

La presente guía describe el MVP. HTTPS, firewall y backups externos son requisitos antes de uso institucional.

## Precondiciones

1. VPS con Ubuntu Server LTS o distribución equivalente.
2. Docker Engine y plugin Docker Compose instalados.
3. Dominio opcional para producción; se recomienda no operar credenciales ni notificaciones en HTTP.
4. Reglas de firewall que permitan solo SSH, HTTP y HTTPS.
5. Espacio suficiente para PostgreSQL y el histórico.
6. Un canal externo para almacenar backups.

## Instalación

    sudo mkdir -p /opt/climasense
    sudo chown "$USER":"$USER" /opt/climasense
    cd /opt/climasense
    # Copiar aquí el contenido del repositorio.
    cp .env.example .env
    chmod 600 .env

Edite .env con secretos reales. Valide:

    make check-env
    docker compose config --quiet

Levante el sistema:

    make up
    make smoke
    docker compose ps

Verifique:

- https://<dominio>/api/health, después de configurar TLS;
- https://<dominio>/api/docs;
- la pantalla del dashboard;
- logs de api, ingestion y worker.

## Variables mínimas de producción

Configure como mínimo:

- POSTGRES_PASSWORD;
- DATABASE_URL con el mismo usuario, contraseña, host y base del servicio;
- JWT_SECRET de al menos 32 caracteres;
- ADMIN_PASSWORD;
- FRONTEND_ORIGIN con el dominio permitido.

Las variables de NASA POWER y OpenWeatherMap solo deben activarse después de verificar sus credenciales, cuotas y términos de uso.

## Migraciones

Después del primer arranque, aplicar las migraciones versionadas:

    make migrate

Haga un backup antes de una migración y ejecute make smoke después.

## Actualización de la aplicación

    docker compose pull
    docker compose up -d --build
    docker compose ps
    docker compose logs --tail=100 api ingestion worker

Si se recrea api y Nginx devuelve 502 por conservar una IP anterior del contenedor, reinicie edge:

    docker compose restart edge

## Activación de un modelo entrenado

El entrenamiento debe ejecutarse fuera de la VPS o en un runner temporal:

    make historical START=2021-01-01 END=2025-12-31
    make export-data
    make train EPOCHS=30 BATCH_SIZE=32

Copie models/climasense.keras, models/metadata.json y models/metrics.json al directorio models de la VPS. Verifique que no estén incompletos y recree ML:

    docker compose up -d --force-recreate ml
    curl http://localhost/api/health
    make smoke

El endpoint de salud del API no informa la versión ML; revise el servicio ML dentro de la red Docker o la respuesta de predicción para confirmar model_version.

## Backups y restauración

Crear backup lógico:

    make backup

El archivo aparece en backups/ y debe copiarse a almacenamiento externo. Probar restauración:

    make restore-test BACKUP=backups/climasense-YYYYMMDDTHHMMSSZ.dump

El script crea una base temporal, ejecuta el ciclo requerido por TimescaleDB, verifica observaciones, predicciones y alertas, y elimina la base temporal.

No ejecutar docker compose down -v en una instalación con datos: la opción -v elimina volúmenes y puede destruir la persistencia local.

## TLS y firewall

La configuración actual de Nginx expone HTTP para facilitar el primer arranque. Para producción:

1. apuntar el dominio a la IP;
2. abrir 80/443 y restringir SSH;
3. emitir certificado con Certbot o integrar un terminador TLS;
4. mantener PostgreSQL y Redis sin puertos publicados;
5. cambiar FRONTEND_ORIGIN a los orígenes reales;
6. ejecutar smoke por HTTPS.

La configuración exacta de Certbot, proveedor DNS y firewall depende de la VPS y no está automatizada en este repositorio.

## Reversión segura

- Para una actualización de imagen, conservar el backup y la versión anterior de la imagen.
- Si falla un servicio, revisar logs y recrear solo ese servicio.
- No borrar volúmenes como acción de diagnóstico.
- Si una migración falla, conservar el error y restaurar en una base temporal antes de decidir una reversión.
- Las migraciones destructivas no están documentadas ni deben introducirse sin un procedimiento específico.

