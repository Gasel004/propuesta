# Manual de usuario

## Para quién es

Este manual está dirigido a ciudadanos, agricultores y personal institucional que necesiten consultar el estado climático de las cinco zonas iniciales sin conocer la implementación interna.

## Qué se puede hacer

Al finalizar el recorrido podrá:

- consultar el mapa climático de Guatemala;
- seleccionar Guatemala, Sacatepéquez, Escuintla, Quetzaltenango o Alta Verapaz;
- revisar las condiciones actuales de la zona;
- consultar seis horizontes de predicción;
- identificar el nivel del Índice de Riesgo Climático (IRC);
- actualizar los datos manualmente o esperar la actualización automática.

## Requisitos

1. Tener acceso a la URL publicada por el equipo, por ejemplo `http://localhost` en desarrollo.
2. Usar un navegador moderno con JavaScript y acceso a Internet para los mosaicos de OpenStreetMap.
3. Confirmar que el sistema esté operativo. El encabezado debe mostrar `Sistema operativo` y el dashboard debe cargar las zonas.

## Consultar el dashboard

1. Abra la URL del sistema.
2. Espere la carga del panel **Panorama regional**.
3. Revise los marcadores del mapa. El color representa el nivel actual de alerta.
4. Haga clic en un marcador o seleccione un departamento en **Cambiar zona**.
5. Consulte el panel **Zona seleccionada** para ver temperatura, humedad, viento, presión y UV.
6. Revise el bloque **Índice de Riesgo Climático**. El valor se presenta entre `0.00` y `1.00` cuando existe una alerta calculada.
7. Consulte **Pronóstico multi-horizonte** para revisar los horizontes `+1h`, `+6h`, `+12h`, `+24h`, `+48h` y `+72h`.
8. Para actualizar inmediatamente, pulse el botón `↻` con la etiqueta accesible `Actualizar datos`.

### Resultado esperado

El dashboard muestra cinco tarjetas de departamento, un mapa con marcadores, una zona seleccionada, las condiciones actuales y hasta seis predicciones. Si aún no existe un ciclo de procesamiento, aparecerá `Esperando el primer ciclo de predicción.`.

## Interpretar los niveles

| Nivel | Interpretación del MVP | Acción recomendada |
|---|---|---|
| Verde | Informativo | Consultar normalmente y contrastar con fuentes oficiales. |
| Amarillo | Precaución | Revisar la evolución y preparar medidas preventivas. |
| Naranja | Alerta | Consultar información oficial y aplicar los protocolos de la organización. |
| Rojo | Emergencia | Seguir instrucciones oficiales de INSIVUMEH, CONRED y autoridades locales. |

La clasificación se calcula con el IRC. No es una declaratoria oficial.

## Frecuencia de actualización

- El frontend vuelve a consultar el resumen cada 60 segundos.
- La ingesta y el worker se ejecutan por defecto cada 900 segundos, es decir, 15 minutos.
- La disponibilidad real depende de las fuentes externas y del estado de los contenedores.

## Solución de problemas

| Síntoma | Causa probable | Qué hacer |
|---|---|---|
| Aparece `Servicio no disponible` | API o Nginx no están activos | Solicitar al operador `docker compose ps` y `make smoke`. |
| El mapa carga, pero no hay predicciones | El worker aún no completó su ciclo o ML no responde | Esperar el primer ciclo y revisar `docker compose logs --tail=100 worker ml`. |
| Una métrica aparece como `—` | La fuente no entregó ese valor | Revisar `/api/data-quality`; no asumir que cero significa ausencia de riesgo. |
| La información está desactualizada | Proveedor externo lento, error de red o contenedor detenido | Consultar el estado de fuentes y escalar al operador. |
| Una alerta contradice un comunicado oficial | El sistema es complementario y puede tener incertidumbre | Seguir siempre el comunicado oficial y los protocolos institucionales. |

## Privacidad y seguridad para usuarios

El dashboard público actual no solicita credenciales. No introduzca contraseñas, tokens ni datos personales en parámetros de URL. Las decisiones de emergencia deben basarse en fuentes oficiales.

