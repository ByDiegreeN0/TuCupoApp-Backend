# Estado y decisiones

Última actualización: 26 de diciembre de 2026.

## Hecho

- [x] **Fase 1.** Base, Docker y errores con una sola forma.
- [x] **Fase 2.** Sesiones con token opaco, roles y permisos en la base, límite de intentos.
- [x] **Fase 3.** Servicios, imágenes y preguntas frecuentes.
- [x] **Fase 4.** Citas, disponibilidad y control de concurrencia.
- [x] **Fase 5.** Clientes, dashboard y cuenta.
- [x] **Fase 6.** Datos de ejemplo, Django Admin, seguridad y documentación.
- [x] **Conexión con la app.** Clases HTTP creadas en `MobileIA` y reglas nuevas de su contrato aplicadas aquí.
- [x] **Fallas de QA.** Corregidas la crítica y las cinco medias de [QA_REPORT.md](QA_REPORT.md).
- [x] **Varios negocios.** Cada uno con sus clientes, servicios, citas, horario, preguntas y colores. Diseño: [2026-12-26-multi-business-design.md](superpowers/specs/2026-12-26-multi-business-design.md).

## Comprobado

- Pruebas automáticas, lint y `makemigrations --check` sin errores, dentro de Docker.
- Se rompieron 14 reglas a propósito y las pruebas detectaron 13. La restante (quitar el turno de la agenda) la cubría la restricción de PostgreSQL, así que se le escribió una prueba propia.
- Recorrido con peticiones reales contra el contenedor: sesión con ambos usuarios, agendar, 12 reservas simultáneas de la misma hora (gana una), editar, completar, cancelar, subir una imagen y abrirla.
- Modo producción con HTTPS mediante Caddy y un certificado local, con la receta actual de [DEPLOY.md](DEPLOY.md).
- Los arreglos de QA contra los contenedores reales: 40 conexiones lentas de cinco tipos, en desarrollo, y de tres tipos por HTTPS; base de datos congelada con 16 peticiones a la vez. Se rompieron 12 arreglos a propósito y las pruebas detectan los 12.
- La app real en el emulador de Android: los dos usuarios, reserva, choque de horario, cancelación, edición, y fotos de cuenta y de servicio. Con las reglas nuevas: el límite de 90 días, los turnos, la duración propia de la cita al editarla y el aviso de demasiados intentos.
- Las clases HTTP actuales de la app contra este backend: cada respuesta tiene la misma forma que la del servidor simulado, y los mismos códigos de error.
- Copia de seguridad y restauración. Caída y regreso de la base de datos.

- **Varios negocios.** Se rompieron 19 reglas a propósito y las pruebas detectan las 19. La migración se ensayó con una copia de los datos: 2400 citas, 4694 cambios, 25 cuentas, 6 servicios y 8 preguntas quedaron iguales. Recorrido con peticiones reales con dos negocios a la vez.

**Sin comprobar:** crear una cuenta desde la app con varios negocios, un negocio con logo en la app, un teléfono físico, y un servidor y dominio reales.

## Fallas de QA

`QA_REPORT.md` queda como se escribió. Este es el estado actual:

| Falla | Estado |
| --- | --- |
| QA-01 · Conexiones lentas (crítica) | Corregida: Nginx recibe y entrega todo completo. También cubre un caso que el reporte no tenía: pedir imágenes y no leerlas |
| QA-02 · Conexión cortada tras un rechazo | Corregida: el cuerpo sobrante se termina de leer |
| QA-03 · Base congelada | Corregida: error antes de 15 segundos y recuperación sola |
| QA-04 · Código del rol en Django Admin | Corregida: `ADMIN` y `CLIENT` no cambian de código ni se borran. Su nombre y sus permisos sí se editan |
| QA-05 · Peticiones mal formadas con 500 | Corregida: `VALIDATION` |
| QA-06 · Producción sin `ALLOWED_HOSTS` | Corregida: no arranca |
| QA-08 · Errores en HTML | Resuelta de paso: Nginx responde con la forma del contrato. Por HTTPS, una foto de más de 25 MB todavía ve la conexión cortada |
| QA-10 · Cuerpo enviado por partes | Resuelta de paso: Nginx lo entrega completo |
| QA-09 · Valores que Django Admin no debía aceptar | Corregida: el horario no acepta segundos, y la imagen de un servicio, la foto de una cuenta y el logo deben ser una imagen guardada o una dirección `http(s)` |
| QA-11 · `OPTIONS` en las rutas públicas | Corregida: `NOT_FOUND` |
| QA-07 · Líneas falsas en el registro | Corregida: la ruta se escribe codificada, así que cada petición ocupa una sola línea. También en los errores inesperados |
| QA-12 (baja) | Pendiente: la versión instalada de Pillow, 13.0.0, es la más nueva |

## Cambios en el contrato de la app

El 26 de diciembre de 2026 la app cambió `API_CONTRACT.md`. Como ese documento manda, el backend lo sigue, aunque se aparta de la especificación original:

| Regla nueva | Respuesta |
| --- | --- |
| Límite de días para agendar: `maxBookingDays`, 90 por defecto. Se edita en Django Admin, en el negocio | `TOO_FAR_AHEAD` (422) |
| La cita debe empezar en un turno, cada `slotMinutes` desde la apertura. Antes se aceptaba cualquier minuto | `VALIDATION` (422) |
| Repetir una reserva propia pendiente devuelve la que ya existe | `200`, no `201` |
| Al editar, las horas libres usan la duración guardada en la cita, salvo que cambie de servicio | — |
| Las horas de un servicio inactivo solo se dan para mover una cita que ya lo usa (F-06 del QA de la app) | `SERVICE_INACTIVE` (409) |
| `totalVisits` y `lastVisit` cuentan las citas completadas cuya hora ya llegó. Una completada antes de tiempo se suma al llegar su hora (F-05 del QA de la app) | — |
| Al editar, el historial dice `Nuevo comentario` y no lleva doble punto después de la hora. Lo ya guardado no cambia | — |

### Varios negocios

Aprobado por Diego el 26 de diciembre de 2026. Ya está en el `API_CONTRACT.md` de la app:

| Regla nueva | Respuesta |
| --- | --- |
| `GET /businesses/:code`, pública: nombre, lema, logo y colores | `NOT_FOUND` o `RATE_LIMITED` |
| `businessCode` obligatorio al registrarse. Se revisa antes que el correo | `VALIDATION` si falta, `NOT_FOUND` si no existe |
| `business` en la respuesta de iniciar sesión, registrarse y `/auth/permissions` | — |
| Cada sesión ve solo su negocio, y hay una agenda por negocio | `NOT_FOUND` para lo ajeno |

## Diferencias con el contrato de la app

No se encontraron contradicciones con `API_CONTRACT.md`. Solo hay un código que ese documento no menciona: `UNKNOWN` (500), que la app ya usa por su cuenta.

## Decisiones

### Técnicas

| Decisión | Motivo |
| --- | --- |
| Django 5.2 LTS, no 6.1 | Tiene soporte hasta abril de 2028; el de 6.1 termina en diciembre de 2027 |
| Python 3.14 y PostgreSQL 18 | Versiones estables con correcciones activas y un año o más de uso |
| `compose.yaml` arranca en modo desarrollo; la imagen, en producción | Funciona sin configurar nada, y olvidar una variable en un servidor nunca es inseguro |
| Límite de intentos en una tabla propia, no en la caché de Django | La caché lee y luego escribe: con varios procesos se escapan intentos. La tabla cuenta de forma atómica |
| Un negocio agrupa a clientes y administradores, en vez de atar los clientes a un administrador | Si cambia la persona que administra, los clientes y las citas se quedan |
| El horario está en el negocio, no en una tabla aparte | Ningún negocio puede quedar sin horario, y su fila sirve de turno para la agenda |
| La migración a varios negocios no se deshace sola | El horario ya no tendría a dónde volver. Para regresar, se restaura la copia de seguridad |
| Bloqueo de la agenda, además de la restricción | La restricción sola puede terminar en interbloqueos. Ver [ARCHITECTURE.md](ARCHITECTURE.md#la-agenda-y-la-concurrencia) |
| En la base se guarda el nombre de la imagen, no su URL | Las imágenes siguen funcionando al cambiar de IP o pasar a S3 |
| Django sirve las imágenes | Funciona igual en desarrollo y en producción, y pasar a S3 no cambia nada más |
| En Docker el proyecto se llama `tucupoapp-backend`, pero la base y su usuario siguen siendo `mobileia` | Es el nombre de la app. Cambiar `POSTGRES_DB` o `POSTGRES_USER` no renombra una base ya creada: la API dejaría de encontrarla |
| Si cambia el `name` de `compose.yaml`, hay que copiar los volúmenes | Docker crea unos nuevos y vacíos. Los de `mobileia-backend` se copiaron el 26 de diciembre de 2026 y siguen guardados |
| `requirements.txt` solo apunta a `requirements/base.txt` | Una sola lista de versiones. Docker exige las verificaciones, así que una lista hecha con `pip freeze` no entra sin que se note |
| `tzdata` entre las dependencias | Django la pide en Windows, que no trae las zonas horarias. En Docker no cambia nada |
| El usuario del contenedor tiene carpeta propia | Gunicorn guarda ahí su canal de control; sin ella anotaba un error en cada arranque |
| Nginx delante de Gunicorn, un tercer contenedor que la especificación no pedía | Es lo que recomienda Gunicorn contra clientes lentos. También en desarrollo, para probar lo mismo que se publica |

### Donde el contrato no decía qué hacer

| Situación | Qué hace |
| --- | --- |
| Método no previsto en una ruta existente | `NOT_FOUND`, porque la tabla de errores no tiene un 405 |
| Falta cualquier campo del cuerpo en POST o PUT | `VALIDATION`. Para vaciar un campo se envía `null` o `""` |
| Tipos distintos, como el precio en texto | `VALIDATION`. No se convierten |
| Instante sin zona horaria | `VALIDATION`: podría ser cualquier hora |
| `clientId` con formato inválido | `NOT_FOUND`. Con formato válido pero inexistente, lista vacía |
| `excludeAppointmentId` ajeno o inexistente | `NOT_FOUND`, para no revelar a qué hora es una cita de otra persona |
| Disponibilidad de un servicio inactivo en un día cerrado o lleno | `SERVICE_INACTIVE`, no `[]`: una lista vacía haría pensar que otro día sí hay horas |
| Editar una cita cerrada con otros datos inválidos | Gana `APPOINTMENT_NOT_PENDING` |
| Orden de los servicios | El más nuevo primero, como el servidor simulado |
| Largo de la descripción y del motivo | 300 y 200 caracteres, como los formularios de la app |
| Duración máxima de un servicio | Un día (1440 minutos) |
| `image` y `photo` de otro servidor | Se aceptan si son `http` o `https`, como en los ejemplos del contrato. Ver el pendiente de abajo |

### Del negocio

- Una cuenta pertenece a un solo negocio y el correo es único en todo el sistema. Quien vaya a dos negocios necesita dos correos.
- Un cliente llega a su negocio con un código, que escribe una sola vez. No hay una lista pública de negocios.
- `createsuperuser` crea a quien administra la plataforma. Para que también entre a la app, se le elige un negocio en Django Admin.
- Administración no puede agendar citas: el contrato solo da ese permiso a los clientes.
- En Django Admin las citas son de solo lectura, y no se puede borrar una cuenta o un servicio con citas.
- Cambiar la contraseña de alguien en Django Admin cierra todas sus sesiones.
- El administrador de ejemplo también entra a Django Admin. En los datos reales, el rol de administración **no** da ese acceso.

## Pendiente

Fuera de este alcance, sin empezar:

- Pagos, notificaciones y recuperación de contraseña. Mientras tanto, la contraseña se cambia en Django Admin.
- Eliminar la cuenta desde la app. Las tiendas de Apple y Google lo exigen a las apps con registro.

- Vender productos con carrito e inventario. Una tienda hoy solo puede ofrecer servicios que se reservan por hora.
- Una misma cuenta en varios negocios.
- Que cada administrador cambie sus colores, su horario y sus preguntas desde la app. Hoy se hace en Django Admin, que ve todos los negocios.
- Suspender un negocio sin borrar sus datos.

Mejoras recomendadas antes de crecer:

- Borrar las imágenes que ya nadie usa: las reemplazadas y las que se suben sin guardar.
- Limitar cuántas imágenes puede subir una cuenta.
- Aceptar en `photo` solo imágenes propias. Hoy un cliente podría poner una de otro servidor, que vería la IP de quien la abra.
- Ejecutar las pruebas de forma automática en cada cambio (CI).
