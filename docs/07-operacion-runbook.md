# Runbook operativo

## Objetivo

Proporcionar pasos seguros para comprobar salud, diagnosticar fallos y recuperar el servicio sin borrar datos persistentes.

## Comprobación inicial

    docker compose ps
    make smoke

Estado esperado:

- postgres y redis en estado healthy;
- api, ingestion, worker, ml, frontend y edge en ejecución;
- health API con status ok;
- overview con cinco zonas y seis predicciones por zona;
- conteos positivos de observaciones, predicciones y alertas.

## Salud por componente

### API y edge

    curl -fsS http://localhost/api/health
    curl -fsS http://localhost/api/overview

Si API fue recreado y Nginx conserva la IP anterior:

    docker compose restart edge
    make smoke

### PostgreSQL

    docker compose exec postgres pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"
    make db-shell

Para conteos rápidos dentro de la base:

    SELECT count(*) FROM observations;
    SELECT count(*) FROM predictions;
    SELECT count(*) FROM alerts;

### Redis

    docker compose exec redis redis-cli ping
    docker compose exec redis redis-cli XLEN climasense:alerts

La ausencia de elementos en el stream no implica fallo: solo se publican alertas no verdes y el stream puede estar vacío si todas las clasificaciones son green.

### Ingesta y fuentes

    docker compose logs --tail=100 ingestion
    curl -fsS http://localhost/api/data-quality

Revisar lastSuccessAt, lastError, recordsTotal y qualityStatus. Un error aislado del proveedor debe diferenciarse de una secuencia de ciclos fallidos.

### Worker y ML

    docker compose logs --tail=100 worker ml

El worker imprime prediction cycle completed cuando termina un ciclo. ML debe responder en /health. Si no existe models/climasense.keras, el estado esperado es baseline-persistence.

## Síntoma: no hay datos actuales

1. Revisar docker compose ps.
2. Revisar logs de ingestion.
3. Consultar /api/data-quality.
4. Confirmar conectividad saliente de la VPS.
5. Verificar la URL del proveedor y sus límites.
6. No cambiar los valores a cero manualmente para ocultar el problema.
7. Si el proveedor no responde, conservar el error y esperar/reintentar según el intervalo configurado.

## Síntoma: no hay predicciones

1. Confirmar que existan observaciones con is_training_eligible = true.
2. Revisar logs de worker y ml.
3. Consultar ml /health dentro de la red Docker.
4. Confirmar que DATABASE_URL y ML_URL sean correctos.
5. Ejecutar make smoke después de corregir.
6. Si la causa es un modelo inválido, retirar el artefacto defectuoso y volver al baseline documentado.

## Síntoma: API responde 502

1. Confirmar que api esté en ejecución.
2. Revisar logs de edge y api.
3. Si api fue recreado, ejecutar docker compose restart edge.
4. Repetir curl /api/health y make smoke.
5. Si persiste, revisar resolución DNS interna de Compose y estado de la red.

## Síntoma: base de datos no saludable

1. Revisar docker compose logs --tail=150 postgres.
2. Confirmar espacio libre y memoria de la VPS.
3. No eliminar postgres_data.
4. Si el contenedor se recupera, ejecutar make smoke.
5. Si existe corrupción o pérdida, detener acciones destructivas y usar el backup/restauración temporal para diagnosticar.

## Backup programado

Procedimiento mínimo:

    make backup
    make restore-test BACKUP=backups/climasense-YYYYMMDDTHHMMSSZ.dump

Copiar el dump fuera de la VPS. La frecuencia debe definirse según la tolerancia de pérdida de datos; el repositorio no instala un scheduler externo.

## Migraciones

1. Crear backup.
2. Revisar el SQL de db/migrations/.
3. Ejecutar make migrate.
4. Revisar la salida y confirmar COMMIT.
5. Ejecutar make smoke.
6. Registrar fecha, versión y resultado en el sistema de cambios operativo de la organización.

## Escalamiento

Escalar al responsable técnico cuando:

- hay tres o más ciclos fallidos consecutivos;
- PostgreSQL no alcanza healthy;
- el proveedor devuelve errores de autenticación o cuota;
- los conteos dejan de crecer durante más de un intervalo;
- un modelo produce valores físicamente imposibles;
- una alerta contradice sistemáticamente observaciones o protocolos oficiales.

No escalar una alerta solo por su color; el nivel se debe revisar junto con la fuente oficial y el contexto local.


