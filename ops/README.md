# Operación y despliegue en VPS

La documentación ampliada está en [`docs/06-despliegue-vps.md`](../docs/06-despliegue-vps.md), [`docs/07-operacion-runbook.md`](../docs/07-operacion-runbook.md), [`docs/08-configuracion.md`](../docs/08-configuracion.md) y [`docs/09-seguridad.md`](../docs/09-seguridad.md).

## Primera instalación

1. Instalar Docker Engine y Docker Compose plugin en Ubuntu Server LTS.
2. Copiar el proyecto a `/opt/climasense`.
3. Ejecutar `cp .env.example .env`, cambiar todas las contraseñas y secretos, y validar con `make check-env`.
4. Permitir solamente SSH, HTTP y HTTPS en el firewall de la VPS.
5. Ejecutar `make up` y comprobar el flujo con `make smoke`.
6. Verificar `http://IP_DE_LA_VPS/api/health` y `http://IP_DE_LA_VPS/api/docs`.

Para HTTPS, colocar un dominio detrás de la VPS y terminar TLS en Nginx con Certbot. El MVP expone HTTP para facilitar el primer arranque; las credenciales y Web Push no deben utilizarse en producción sin HTTPS.

## Actualización

```sh
docker compose pull
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 api ingestion worker
```

Las migraciones iniciales se ejecutan solamente cuando el volumen de PostgreSQL se crea por primera vez. Las migraciones futuras deben agregarse como archivos versionados y aplicarse explícitamente.
Para aplicar las migraciones versionadas: `make migrate`.

## Backups

`./ops/backup.sh` genera un dump comprimido en `backups/`. Debe copiarse a un almacenamiento externo y probarse la restauración antes de considerar el entorno recuperable.

Para verificar un dump en una base temporal: `make restore-test BACKUP=backups/climasense-<fecha>.dump`. La base temporal se elimina automáticamente al finalizar.

`./ops/validate-env.sh` valida que no se usen secretos de ejemplo. `./ops/smoke-test.sh` comprueba el API a través de Nginx y la presencia de datos en PostgreSQL.

Para preparar entrenamiento: `make historical START=2021-01-01 END=2025-12-31`, luego `make export-data` y ejecuta `make train EPOCHS=30 BATCH_SIZE=32` en un runner de entrenamiento. La carga histórica no se ejecuta automáticamente.

La calidad de datos se consulta en `/api/data-quality`. Para calibrar el IRC con eventos institucionales confirmados, importa el CSV con `make load-events EVENTS=data/risk_events.csv`, ejecuta `make calibrate-irc MIN_EVENTS=10` y revisa el resultado con `make evaluate-alerts`.

## Modelo

El contenedor `ml` funciona sin artefacto como `baseline-persistence`. Para activar LSTM, ejecutar el entrenamiento offline con `services/ml-training/train.py`, colocar `climasense.keras` y `metadata.json` en `models/`, y recrear el servicio `ml`.
