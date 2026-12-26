# Arquitectura

```text
Teléfono ──HTTP──▶ Nginx ──▶ Gunicorn ──▶ middleware ──▶ vista ──▶ services.py ──▶ PostgreSQL
                                                             └───▶ selectors.py ──▶
```

Son tres contenedores: `proxy` (Nginx), `api` (Gunicorn y Django) y `db` (PostgreSQL). Solo el primero tiene un puerto abierto.

## Módulos

Cada carpeta de `apps/` es una parte del negocio.

| App | Contiene |
| --- | --- |
| `businesses` | Los negocios: código, marca, colores y horario |
| `accounts` | Usuario, roles, permisos, sesiones, cuenta propia y clientes |
| `services` | Servicios de cada negocio |
| `appointments` | Agenda: disponibilidad, citas e historial |
| `dashboard` | Totales y serie de la gráfica |
| `faq` | Preguntas frecuentes |
| `images` | Subir, limpiar, guardar y servir imágenes |
| `common` | Errores, fechas, paginación, límites, campos y datos de ejemplo |

Dentro de cada una:

| Archivo | Responsabilidad |
| --- | --- |
| `views.py` | Lee la petición, llama a una función y arma la respuesta. Sin reglas |
| `serializers.py` | Formatos: valida lo que llega y da forma a lo que sale, en camelCase |
| `services.py` | Reglas de negocio y cambios en la base |
| `selectors.py` | Consultas |
| `admin.py` | Django Admin |

`appointments/schedule.py` tiene las reglas de horario como funciones puras, sin base de datos.

## Una petición

1. **Tamaño.** `RequestSizeLimitMiddleware` rechaza lo que pesa demasiado antes de procesarlo.
2. **Sesión.** `TokenAuthentication` busca el hash del token. Si no existe, venció, la cuenta está desactivada o no tiene negocio: `UNAUTHENTICATED`. Desde aquí, `request.user.business` siempre existe.
3. **Permiso.** `HasDeclaredPermission` aplica la tabla `access` de la vista. Lo que no está declarado se niega.
4. **Formato.** Un serializador valida los datos: `VALIDATION`.
5. **Regla y propiedad del dato.** El servicio o la consulta. Lo ajeno se trata como inexistente: `NOT_FOUND`.
6. **Errores.** Todos terminan en `ApiError` y salen con la misma forma, incluidas las rutas inexistentes y los fallos inesperados.

```python
class ServicesView(ApiView):
    access = {"GET": ("services.read",), "POST": ("services.write",)}
```

## Varios negocios

`Business ─▶ cuentas, servicios, citas y preguntas`. Todo dato pertenece a un negocio y cada cuenta a uno solo. Un negocio puede tener varios administradores.

- **El negocio sale de la sesión**, nunca de la petición. Las consultas de `selectors.py` lo reciben como primer dato, y lo de otro negocio responde `NOT_FOUND`, igual que lo inexistente.
- **`tests/businesses/test_isolation.py`** arma dos negocios y recorre todas las rutas desde uno hacia lo del otro. Falla si se agrega una ruta sin incluirla.
- **Registro.** La persona escribe el código del negocio. `GET /businesses/:code` es pública, para mostrar la marca antes de crear la cuenta, y tiene límite de intentos.
- **El correo es único en todo el sistema.** Así se inicia sesión sin pedir el código.
- **Django Admin ve todos los negocios.** Es para quien administra la plataforma. Esa cuenta puede no tener negocio, y entonces no entra a la app.
- Un servicio, o una cuenta con citas, no cambia de negocio: sus citas quedarían en la agenda del anterior.

### Colores

Cada negocio guarda un color principal y un fondo, claro u oscuro. La app calcula el resto, así que un negocio nuevo no exige otra versión. `businesses/colors.py` garantiza lo que el contrato promete:

| Qué | Contraste mínimo | Cómo |
| --- | --- | --- |
| Texto sobre el color principal (`onPrimary`) | 4,5 | Se calcula: blanco si se lee, y si no, negro |
| Color principal sobre el fondo | 3 | Django Admin rechaza el color. Se mide contra el fondo más difícil: `#f5f5f5` o `#1f1f1f` |

## Conexiones lentas y esperas

Gunicorn tiene 12 hilos (3 procesos de 4). Sin nada delante, cada teléfono con mala señal ocuparía uno mientras sube su foto o recibe una imagen, y con una docena la API dejaría de responder a todos.

**Nginx guarda completas la petición y la respuesta**, así que un hilo solo se ocupa mientras Django trabaja. Está en `docker/nginx/nginx.conf`. Un límite de tiempo en Gunicorn no bastaba: cortaría fotos legítimas, y quien quisiera molestar solo tendría que volver a conectarse.

Ninguna espera supera los 15 segundos de la app:

| Si se atasca | Límite |
| --- | --- |
| Una consulta lenta | PostgreSQL la detiene a los 12 s |
| La base, congelada o sin red | Django la abandona a los 13 s (`common/postgres`). Al revisar una conexión abierta, a los 3 s |
| Cualquier otra cosa | Nginx responde `UNKNOWN` a los 14 s |

`UnreadBodyMiddleware` termina de leer los cuerpos que nadie usó, como una foto rechazada. Si no, Gunicorn cortaría la conexión y el teléfono vería un fallo de red en lugar del motivo.

`tests/common/test_server.py` arranca Nginx y Gunicorn de verdad y los ataca con clientes lentos.

## Permisos

`User ─▶ Role ─▶ Permission`, en la base de datos. El código pregunta por permisos (`user.can("services.write")`), nunca por el nombre de un rol. Se consultan en cada petición, así que un cambio se aplica al instante, también en las sesiones abiertas.

`tests/accounts/test_permission_matrix.py` prueba cada ruta con cada tipo de sesión y falla si se agrega una ruta sin incluirla.

## La agenda y la concurrencia

Cada negocio tiene una sola agenda. Las de dos negocios no se estorban. Tres defensas evitan que dos citas se crucen:

1. **Turno.** Quien agenda o mueve una cita bloquea la fila de su negocio, que tiene el horario. El segundo espera y ya ve la cita del primero. Es un bloqueo que no detiene a quien solo se registra.
2. **Comprobación** dentro de la misma transacción, para responder con el motivo correcto.
3. **`ExclusionConstraint`** de PostgreSQL sobre el negocio y `[inicio, fin)`, salvo las canceladas. Aunque el código fallara, la base no guarda dos citas cruzadas. Su violación se convierte en `SCHEDULE_CONFLICT`.

La restricción sola no basta. En una prueba con 8 inserciones simultáneas repetidas, un 2,4 % terminó en un interbloqueo que PostgreSQL cancela, y la app habría recibido un error 500. El turno lo evita.

Al editar, completar o cancelar se bloquea la fila de la cita. Al reservar se bloquea también el servicio, para que nadie lo borre o cambie su precio a mitad de camino. El orden es siempre el mismo: cita, servicio, negocio.

**Reserva repetida.** Si la misma persona vuelve a pedir la misma cita (servicio y hora) y sigue pendiente, recibe la que ya existe con `200`. Así, la app puede reintentar cuando se pierde una respuesta. El bloqueo del servicio hace que, si las dos llegan a la vez, la segunda espere a la primera.

`end` es una columna propia porque PostgreSQL no permite calcularlo dentro del índice.

## Fechas

Se guardan en UTC. Todo lo que depende del día o la hora (horario, disponibilidad, dashboard, fecha de nacimiento máxima) se calcula en hora de Bogotá, en `common/dates.py`. Los días de la semana van de 0 (domingo) a 6 (sábado), como en la app.

## Imágenes

1. Se comprueba el peso y, leyendo solo la cabecera, las dimensiones.
2. Pillow la decodifica y se **dibuja de nuevo**: se pierden la ubicación, los datos del teléfono y cualquier cosa escondida en el archivo.
3. Se reduce a 1600 px como máximo y se guarda con un nombre aleatorio de 32 caracteres.

**Cómo se sirven.** Django las entrega en `/media/images/<nombre>`, igual en desarrollo que con Gunicorn. Es seguro porque la ruta solo acepta nombres generados aquí, el contenido siempre fue recodificado y se envía con `nosniff`. Son públicas, como cualquier URL de imagen: el teléfono las pide sin token, y el nombre no se puede adivinar.

**Pasar a S3.** El código usa la abstracción de almacenamiento de Django y la base guarda solo `images/<nombre>`, no la dirección completa. Basta con instalar `django-storages`, cambiar `STORAGES["default"]` y copiar los archivos.

## Sesiones

Token aleatorio de 256 bits, uno por dispositivo. En la base solo está su hash SHA-256: quien lea la base no puede usarlo. No depende de `SECRET_KEY`.

El límite de intentos se cuenta en PostgreSQL con una sola instrucción atómica, así que es exacto aunque haya varios procesos. Django Admin comparte el mismo límite.

## Pruebas

`tests/` replica los módulos. Casi todas usan PostgreSQL real. Las de concurrencia lanzan hilos con conexiones propias.
