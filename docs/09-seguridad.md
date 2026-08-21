# Seguridad

## Alcance

Este documento describe los controles visibles en el MVP y las medidas necesarias antes de publicar en una VPS. No sustituye una auditoría de seguridad ni una política institucional.

## Controles implementados

- secretos fuera del repositorio mediante .env y .gitignore;
- validación de configuración con ops/validate-env.sh;
- hash de contraseñas con bcryptjs;
- JWT para el login bootstrap;
- Helmet en Express;
- CORS configurado mediante FRONTEND_ORIGIN;
- rate limiting global de 120 solicitudes por minuto;
- límite de cuerpo JSON de 1 MB;
- PostgreSQL y Redis sin puertos publicados por Compose;
- conexión SQL parametrizada en las consultas principales;
- validación Zod del cuerpo de login;
- clasificación y auditoría de observaciones rechazadas;
- backups y prueba de restauración temporal.

## Riesgos y límites actuales

### Autorización incompleta

El API emite JWT, pero las rutas de lectura y las rutas operativas no aplican actualmente un middleware de autorización. No utilizar el endpoint como API institucional protegida sin incorporar autenticación y autorización por rol.

### HTTP inicial

El Compose publica HTTP por defecto. Antes de una exposición pública:

- configurar dominio y TLS;
- forzar HTTPS;
- revisar cookies, headers y origen permitido;
- no transmitir credenciales por HTTP.

### Secretos

- generar secretos aleatorios fuera del repositorio;
- restringir permisos de .env;
- no imprimir DATABASE_URL, JWT_SECRET, contraseñas ni API keys en logs;
- rotar credenciales si se exponen;
- evitar copiar dumps a ubicaciones públicas.

### Red

- publicar solo Nginx;
- mantener PostgreSQL y Redis en la red interna;
- restringir SSH por clave y firewall;
- revisar puertos escuchando en la VPS;
- usar una red privada o túnel para tareas administrativas.

### Dependencias e imágenes

- fijar y revisar versiones de imágenes;
- actualizar imágenes en una ventana controlada;
- revisar cambios de Node, Python, TensorFlow y PostgreSQL;
- conservar backup antes de actualizar;
- repetir smoke y pruebas después de reconstruir.

### Datos y privacidad

Las observaciones meteorológicas son datos ambientales, pero usuarios, correos, suscripciones y eventos pueden tener sensibilidad institucional. Minimizar datos personales, restringir acceso a dumps y documentar retención antes de integrar usuarios reales.

## Checklist antes de producción

- [ ] DNS y TLS verificados.
- [ ] Firewall aplicado.
- [ ] SSH por llave y sin contraseña.
- [ ] PostgreSQL y Redis no publicados.
- [ ] Secretos reemplazados y permisos restringidos.
- [ ] ADMIN_PASSWORD rotado.
- [ ] Backup externo probado.
- [ ] Restore-test ejecutado.
- [ ] API authorization implementada si habrá rutas privadas.
- [ ] Cuotas y credenciales de proveedores verificadas.
- [ ] Monitoreo y alertas operativas definidos.
- [ ] Mensaje de complementariedad con INSIVUMEH/CONRED visible.

