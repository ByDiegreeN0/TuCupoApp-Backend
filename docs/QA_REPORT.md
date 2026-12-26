# Reporte de QA · Backend MobileIA

## 1. Resumen

**Veredicto: Listo con reservas.** Sirve hoy para seguir desarrollando la app. **No lo abras a internet hasta corregir QA-01.**

- Casos: 140 aprobado, 14 falló, 2 no probado, de un total de 156. Cada caso agrupa varias comprobaciones.
- Fallas: 12. Una crítica, cinco medias y seis bajas.
- Lo central funciona: ningún permiso se pudo saltar, ninguna cita quedó cruzada en la base y los conteos del dashboard coinciden con los propios.
- La falla crítica no está en las reglas del negocio, sino en cómo el servidor atiende conexiones lentas.

## 2. Entorno

| Dato | Valor |
| --- | --- |
| Fecha | 26 de diciembre de 2026, de 02:03 a 02:45 (Bogotá) |
| Equipo | Windows 11 Pro, Docker 28.3.0, Compose 2.38.1 |
| Versiones | Python 3.14.11, Django 5.2.20, DRF 3.18.3, Gunicorn 27.0.1, Pillow 13.0.0, PostgreSQL 18.7 |
| QA | Proyecto `mobileia-qa`, puerto 8001, volúmenes propios, 3 procesos × 4 hilos |
| Producción de QA | Proyecto `mobileia-qa-prod`, con Caddy y certificado local, `https://localhost:8443` |
| Límites de intentos | Primero los de fábrica; luego subidos solo en QA para poder seguir |
| Datos | `seed_demo`, más los creados por las pruebas (unas 2.800 citas) |

Suposiciones: los `id` son UUID aunque el contrato muestre `client-1` (sigue siendo texto), y lo que PROGRESS.md registra como decisión no se cuenta como falla.

La evidencia está en [`docs/qa/`](qa/).

## 3. Fallas

En los ejemplos, `API=http://localhost:8001/v1` y `$T` es un token válido (oculto).

### QA-01 · Unas pocas conexiones lentas dejan la API sin responder a nadie

- **Gravedad:** Crítica. **Rol:** cualquiera, sin cuenta. **Endpoint:** todos.
- **Pasos:**
  1. Abre 14 conexiones y en cada una envía una petición incompleta, sin cerrar:
     ```text
     POST /v1/auth/sign-in HTTP/1.1
     Host: localhost
     Content-Type: application/json
     Content-Length: 500

     {
     ```
  2. Desde otro lado, pide `GET /health`.
- **Esperado:** los demás siguen recibiendo respuesta. La app corta a los 15 segundos (API_CONTRACT, "Convenciones").
- **Obtenido:** `/health` no responde mientras duren esas conexiones. Con 24 conexiones se sostuvo 85 segundos sin que el servidor las cortara (19 de 21 consultas sin respuesta). Al soltarlas, se recupera sola.
- **También pasa sin mala intención:** 14 fotos subiendo a 50 KB/s producen lo mismo, directo y **detrás de Caddy con la receta de DEPLOY.md**.
- **Frecuencia:** en todas las rondas con 12 o más conexiones y datos a medias, salvo una de 9 segundos por Caddy en la que solo se había enviado 1 byte. Con 6 conexiones ya falla a ratos (1 de 2 consultas). Con conexiones abiertas sin enviar nada, el bloqueo dura unos segundos.
- **Evidencia:** `qa/04-conexiones-lentas.txt`.
- **En la app:** todos los usuarios ven "sin conexión" mientras dure.
- **Causa confirmada:** `gunicorn.conf.py:6-11`. El tipo `gthread` tiene 3 × 4 = 12 hilos y cada uno espera los datos del cliente sin límite de tiempo; `timeout = 30` no cuenta esa espera. La receta de Caddy (`docs/DEPLOY.md:38-44`) tampoco pone un límite ni guarda la petición antes de pasarla.

### QA-02 · Tras rechazar una petición con cuerpo grande, el servidor corta la conexión sin avisar

- **Gravedad:** Media. **Rol:** ambos. **Endpoint:** los que rechazan sin leer el cuerpo, sobre todo `POST /images`.
- **Pasos:**
  1. En una conexión, `POST /v1/images` con 200 KB y `Authorization: Bearer malo`. Responde 401 con `Connection: keep-alive`.
  2. En la **misma** conexión, `GET /v1/services` con un token válido.
- **Esperado:** la segunda petición recibe respuesta, o la primera dice `Connection: close`.
- **Obtenido:** la segunda se queda sin respuesta. Igual con una ruta inexistente (404) y con un multipart sin `boundary` (422).
- **Frecuencia:** 10 de 10 en cada variante, y 2 de 2 al repetir. Con cuerpos pequeños no ocurre. Por Caddy no se notó (30 de 30 bien).
- **Evidencia:** `qa/05-keepalive.txt`.
- **En la app:** posible error de red en la petición siguiente a una foto rechazada. No se comprobó en un teléfono: su librería de red podría reintentar sola.
- **Causa probable:** comportamiento de Gunicorn con cuerpos sin leer. No se confirmó una línea.

### QA-03 · Si la base se congela, las peticiones quedan colgadas sin límite

- **Gravedad:** Media. **Rol:** todos. **Endpoint:** los que usan la base.
- **Pasos:** 1. Usa la API para que tenga conexiones abiertas. 2. `docker pause mobileia-qa-db-1`. 3. `GET $API/services` con `Bearer $T`.
- **Esperado:** un error antes de 15 segundos (API_CONTRACT, "Tiempo máximo"). Con la base **apagada** sí ocurre: 4 segundos.
- **Obtenido:** sin respuesta a los 25 segundos, y a los 40 en la primera ronda. Al descongelarla, se recupera en menos de un segundo.
- **Frecuencia:** 1 de 5 peticiones en la primera ronda y 8 de 8 en la segunda, con más conexiones ya abiertas.
- **Evidencia:** `qa/03-reproduccion-fallas.txt`.
- **En la app:** "sin conexión" a los 15 segundos. Las peticiones colgadas ocupan los hilos y agravan QA-01.
- **Causa confirmada:** `config/settings.py:115-118`. `connect_timeout` solo cubre conexiones nuevas y `statement_timeout` lo aplica la propia base, que está congelada. Falta un límite del lado de la API.

### QA-04 · Cambiar el código del rol CLIENT en Django Admin rompe el registro

- **Gravedad:** Media. **Rol:** staff. **Endpoint:** `POST /auth/sign-up`, `GET /clients`.
- **Pasos:** 1. Django Admin › Roles › Cliente. 2. Cambia el código `CLIENT` por `CLIENTE` y guarda. 3. Registra una cuenta y pide `GET /clients`.
- **Esperado:** no se puede cambiar un código del que depende el sistema.
- **Obtenido:** se guarda sin aviso. El registro responde `500 UNKNOWN` y `GET /clients` da `total: 0`. Al devolver el código, todo vuelve. Django Admin también ofrece borrar el rol (no se confirmó el borrado).
- **Frecuencia:** 4 de 4.
- **Evidencia:** `qa/03-reproduccion-fallas.txt`.
- **En la app:** nadie puede registrarse y el negocio ve cero clientes.
- **Causa confirmada:** `apps/accounts/admin.py:62-64` deja editar el código; lo usan `apps/accounts/services.py:62` y `apps/accounts/selectors.py:33`.

### QA-05 · Peticiones mal formadas producen un error 500

- **Gravedad:** Media: el usuario normal no la verá, pero cualquiera sin cuenta puede provocarla. **Endpoint:** todos los que reciben JSON, y `POST /images`.
- **Pasos (cualquiera de estos):**
  1. JSON muy anidado:
     ```bash
     python -c "print('['*100000)" | curl -X POST $API/auth/sign-in -H "Content-Type: application/json" --data-binary @-
     ```
  2. `POST $API/images` con un multipart de 1.200 campos, de 150 archivos, o con un campo de texto de 3 MB.
- **Esperado:** `422 VALIDATION` (API_CONTRACT, "Errores").
- **Obtenido:** `500 UNKNOWN`. La forma es correcta y no muestra detalles, pero llena los registros con trazas largas.
- **Frecuencia:** siempre (más de 20 veces). Con 5.000 niveles todavía responde 422.
- **Evidencia:** `qa/03-reproduccion-fallas.txt`.
- **En la app:** ninguno; la app no envía esto.
- **Causa confirmada:** `apps/common/exceptions.py:43` trata como inesperados `RecursionError` y `TooManyFieldsSent`. Los otros dos multipart caen en el mismo lugar.

### QA-06 · Producción arranca sin ALLOWED_HOSTS, aunque el README dice que no

- **Gravedad:** Media. **Rol:** quien publica.
- **Pasos:** 1. Con `APP_ENV=production` y las demás variables, deja `ALLOWED_HOSTS=` vacía. 2. Enciende.
- **Esperado:** "**(P)** = obligatoria en producción: sin ella, la API no arranca" (README, "Variables").
- **Obtenido:** arranca, `/health` queda en verde y solo acepta `localhost`, `127.0.0.1` y `10.0.2.2`. Desde el dominio real respondería 422 a todo. Es seguro, pero confunde.
- **Frecuencia:** 3 de 3.
- **Evidencia:** `qa/06-produccion.txt`.
- **En la app:** ninguna petición funciona, con el mensaje de "dato inválido".
- **Causa confirmada:** `config/settings.py:37` no lo exige y `compose.yaml:36` pone un valor de desarrollo.

### QA-07 · Se pueden falsificar líneas del registro

- **Gravedad:** Baja. **Rol:** sin cuenta. **Endpoint:** cualquiera.
- **Pasos:** 1. `curl "$API/x%0aFALSO%20GET%20/v1/clients%20200%201B%201ms"`. 2. Mira `docker compose logs api`.
- **Esperado:** una petición, una línea.
- **Obtenido:** el salto de línea se escribe tal cual y aparece una línea inventada que empieza como una real.
- **Frecuencia:** 2 de 2. **Evidencia:** `qa/09-comprobaciones.txt`, caso S17.
- **En la app:** ninguno. Puede engañar a quien investigue un incidente.
- **Causa confirmada:** `gunicorn.conf.py:19`, `%(U)s` es la ruta ya decodificada.

### QA-08 · Algunos errores no tienen la forma del contrato

- **Gravedad:** Baja. **Rol:** cualquiera.
- **Pasos:**
  1. `GET $API/clients?search=` seguido de 5.000 letras: `414` en HTML.
  2. `Authorization` de 9.000 caracteres: `431` en HTML.
  3. Cabecera mal escrita o `Content-Length: abc`: `400` en HTML.
  4. Con la receta de Caddy, una imagen de 13 MB: `413` sin cuerpo, o la conexión cortada, según el cliente.
- **Esperado:** `{ "error": { "code", "message" } }`; para la imagen, `VALIDATION` (API_CONTRACT, "Errores" e "Imágenes").
- **Frecuencia:** siempre; la imagen, 5 de 5. Sin Caddy, los 13 MB sí responden bien.
- **Evidencia:** `qa/03-reproduccion-fallas.txt` y `qa/06-produccion.txt`.
- **En la app:** mensaje genérico en vez de "imagen muy pesada". Es raro: la app reduce la calidad de las fotos.
- **Causa confirmada:** los tres primeros los responde Gunicorn antes de llegar a Django; el cuarto, `docs/DEPLOY.md:41`.

### QA-09 · Django Admin acepta valores que la API no debería entregar

- **Gravedad:** Baja. **Rol:** staff.
- **Pasos y resultado:**
  1. Horario con apertura `08:00:30`: se guarda. `opensAt` dice `08:00`, pero las horas salen como `13:00:30.000Z` y reservar a las 10:00 exactas da `VALIDATION`.
  2. Servicio con imagen `esto no es una url`: la API la devuelve igual en `image`.
  3. Cuenta con foto `javascript:alert(1)`: la API la devuelve en `photo`. Por la API sí se rechaza.
- **Esperado:** turnos con segundos en cero (API_CONTRACT, POST `/appointments`, punto 4) y direcciones de imagen válidas.
- **Frecuencia:** 2 de 2 o más en cada uno. **Evidencia:** `qa/03-reproduccion-fallas.txt`.
- **En la app:** horas extrañas o imágenes rotas.
- **Causa confirmada:** `apps/appointments/admin.py:17-27`, `apps/services/models.py:12` y `apps/accounts/models.py:69` no validan esos valores.

### QA-10 · Un cuerpo enviado por partes se toma como vacío

- **Gravedad:** Baja. **Endpoint:** los que reciben cuerpo.
- **Pasos:** 1. `POST $API/auth/sign-in` con credenciales correctas y `Transfer-Encoding: chunked`.
- **Esperado:** 200. **Obtenido:** `422`, "email: Este campo es requerido".
- **Frecuencia:** 3 de 3. **Evidencia:** `qa/03-reproduccion-fallas.txt`.
- **En la app:** ninguno conocido; afectaría a otro cliente o proxy que envíe así.
- **Causa probable:** Django solo lee lo que indica `Content-Length`.

### QA-11 · OPTIONS en las rutas públicas responde fuera del contrato

- **Gravedad:** Baja. **Endpoint:** `/auth/sign-in` y `/auth/sign-up`.
- **Pasos:** `curl -X OPTIONS $API/auth/sign-in`.
- **Esperado:** `NOT_FOUND`, como todo método no previsto (PROGRESS, "Decisiones"). **Obtenido:** `200 {"name":"Sign In","renders":[…],"parses":[…]}`.
- **Frecuencia:** siempre. **Evidencia:** `qa/03-reproduccion-fallas.txt`. **En la app:** ninguno.
- **Causa confirmada:** `apps/accounts/views.py:11-15` quita la comprobación que oculta los métodos no declarados.

### QA-12 · Pillow 13.0.0 tiene una vulnerabilidad publicada

- **Gravedad:** Baja. **Dónde:** `requirements/base.txt`.
- **Pasos:** `pip-audit -r requirements/base.txt --require-hashes --disable-pip`.
- **Esperado:** ninguna. **Obtenido:** `CVE-2026-137940`, todavía sin versión corregida.
- **No es explotable aquí:** afecta a `ImageMath`, que el proyecto no usa, y necesita un TIFF, formato que la API rechaza.
- **Frecuencia:** 2 de 2. **Evidencia:** `qa/08-dependencias.json`. **En la app:** ninguno.

## 4. Mejoras sugeridas

No son fallas: el contrato no las pide o ya están registradas como decisión.

**Reintentos con mala conexión**
- Si se pierde la respuesta de una **cancelación** y se repite, llega `APPOINTMENT_NOT_PENDING` aunque sí se canceló. Podría responder 200, como la reserva repetida.
- En el **registro**, el reintento dice `EMAIL_IN_USE` aunque la cuenta es suya. Puede entrar con normalidad.
- Repetir **crear servicio** deja dos servicios iguales.

**Abuso**
- Un solo cliente reservó los 20 turnos de un día. Conviene un máximo de citas pendientes por persona.
- El límite de 100 inicios de sesión cuenta por dirección IP, también los correctos. Quienes comparten el wifi del local se bloquean entre sí, incluido el administrador.
- Las sesiones abiertas por cuenta no tienen límite.

**Datos**
- Se acepta un nombre hecho solo de caracteres invisibles.
- `photo` acepta `images/<32 letras>.jpg` aunque el archivo no exista, y queda una imagen rota.
- `createsuperuser --noinput` aceptó el teléfono `1` y una contraseña de una letra.
- `SECRET_KEY` de un solo carácter se acepta en producción.
- Se elimina el perfil de color de las fotos. Las de iPhone pueden verse algo apagadas.

**Operación**
- Una imagen de 155 KB con 49 megapíxeles hizo crecer la memoria: 12 a la vez llegaron a 1,4 GB. No hubo errores, pero en un servidor de 1 GB podría faltar memoria. Baja el máximo de píxeles.
- Con la base apagada, la API responde `500`. `503` describe mejor el problema.
- La app debería reconocer `RATE_LIMITED`, y el contrato incluirlo.

**README, leído por primera vez**
- No dice los correos de los otros 23 clientes: hay que buscarlos en Django Admin.
- No avisa que, tras 10 intentos fallidos, hay que esperar hasta 15 minutos.
- El contrato no dice qué error va primero si el servicio está inactivo **y** la hora ya pasó. Hoy gana `SERVICE_INACTIVE`.

## 5. Matriz de casos

### Fase 1. Preparación

| ID | Rol | Método y ruta | Petición | Resultado esperado | Prioridad | Estado | Nota |
| --- | --- | --- | --- | --- | --- | --- | --- |
| B01 | - | docker compose run test | Pruebas, ruff y makemigrations --check como dice el README | Todo sin errores | Alta | Aprobado | 542 pruebas, ruff y migraciones sin errores |
| B02 | Sin sesión | GET /health | Entorno desde cero | 200 {"status":"ok"} | Alta | Aprobado | 200 tras encender desde cero en 17 s |
| B03 | - | manage.py seed_demo | Ejecutar dos veces | La segunda no agrega filas ni imágenes | Alta | Aprobado | 2.400 citas, 25 cuentas y 6 imágenes; la segunda vez, 0 nuevas |
| B04 | Ambos | Recorrido rápido | Entrar, listar, agendar, editar, completar, cancelar, salir | Todo funciona | Alta | Aprobado | Recorrido cubierto por C01 a C14 con ambos usuarios |

### Fase 2. Contrato

| ID | Rol | Método y ruta | Petición | Resultado esperado | Prioridad | Estado | Nota |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C01 | Público | POST /auth/sign-in | Credenciales correctas de ambos usuarios | 200, campos y tipos exactos, permisos de ROLES_AND_PERMISSIONS | Alta | Aprobado |  |
| C02 | Público | POST /auth/sign-up | Datos válidos | 201, misma forma, rol CLIENT, photo null | Alta | Aprobado |  |
| C03 | Ambos | GET /auth/permissions | Con sesión | 200, igual que sign-in sin token | Alta | Aprobado |  |
| C04 | Ambos | POST /auth/sign-out | Sin cuerpo | 204 vacío | Alta | Aprobado |  |
| C05 | Ambos | GET /services | Sin y con includeInactive | 200, arreglo simple, campos exactos | Alta | Aprobado |  |
| C06 | Ambos | GET /services/:id | Existente, inexistente, id con mal formato | 200 o NOT_FOUND | Alta | Aprobado |  |
| C07 | Admin | POST y PUT /services | Datos válidos | 201 y 200 con el servicio guardado | Alta | Aprobado |  |
| C08 | Admin | DELETE /services/:id | Sin citas y con citas | 200 DELETED / DEACTIVATED | Alta | Aprobado |  |
| C09 | Ambos | GET /appointments | Página 1 | 200, página con campos exactos, client y service | Alta | Aprobado |  |
| C10 | Ambos | GET /appointments/:id | Existente e inexistente | 200 o NOT_FOUND | Alta | Aprobado |  |
| C11 | Cliente | POST /appointments | Válida | 201, forma exacta, historial CREATED | Alta | Aprobado |  |
| C12 | Admin | PATCH /appointments/:id | Cada campo por separado | 200, forma exacta | Alta | Aprobado |  |
| C13 | Admin | POST /appointments/:id/complete | Sin cuerpo | 200, COMPLETED | Alta | Aprobado |  |
| C14 | Ambos | POST /appointments/:id/cancel | reason con texto, "" y sin cuerpo | 200, CANCELED, motivo o null | Alta | Aprobado |  |
| C15 | Ambos | GET /business-hours | Con sesión | 200, valores y tipos del contrato | Alta | Aprobado |  |
| C16 | Ambos | GET /availability | Día hábil, domingo, sin parámetros | 200 arreglo de instantes; [] cerrado; VALIDATION | Alta | Aprobado |  |
| C17 | Admin | GET /clients | Página 1 | 200, campos exactos, orden por nombre | Alta | Aprobado |  |
| C18 | Admin | GET /clients/:id | Existente, inexistente, un administrador | 200 con totalVisits y lastVisit, o NOT_FOUND | Alta | Aprobado |  |
| C19 | Admin | GET /dashboard | HOUR, DAY, MONTH | 200, totales y serie; booked = suma | Alta | Aprobado |  |
| C20 | Ambos | GET y PUT /account | Leer y editar | 200, sin notes | Alta | Aprobado |  |
| C21 | Cliente | GET /faq | Con sesión | 200, arreglo de id, question, answer | Media | Aprobado |  |
| C22 | Ambos | POST /images | JPEG válido | 201 {"url"} absoluta | Alta | Aprobado |  |
| C23 | Todos | Todas las respuestas | Formato de fechas, ids, precio y duración | UTC con milisegundos y Z; ids texto; enteros | Alta | Aprobado |  |
| C24 | Sin sesión | Rutas inexistentes | /v1/x, /x, barra final, doble barra | 404 con la forma de error, JSON | Alta | Aprobado |  |
| C25 | Ambos | Métodos no permitidos | DELETE/PUT/PATCH/OPTIONS en cada ruta | Error JSON con la forma del contrato | Media | Falló | OPTIONS /auth/sign-in sesión → 200 {"name":"Sign In","description":"","renders":["application/json"],"parses":["application/json"]} |
| C26 | Ambos | JSON roto | Cuerpo cortado, vacío, null, arreglo, número | 422 VALIDATION | Alta | Aprobado |  |
| C27 | Ambos | Content-Type equivocado | text/plain, form, XML, sin tipo, charset raro | 422 VALIDATION en JSON | Media | Aprobado |  |
| C28 | Sin sesión | Errores del servidor HTTP | URL, cabecera o petición fuera de los límites de Gunicorn | Error JSON con la forma del contrato, nunca HTML | Media | Falló | search de 5.000 letras en la URL → HTTP/1.1 414 URI Too Long '' |
| C29 | Ambos | Paginación /appointments | primera, última, fuera de rango, 0, -1, texto, enorme | Página o VALIDATION; sin repetidos ni perdidos | Alta | Aprobado |  |
| C30 | Admin | Paginación /clients | Igual que C29 | Igual que C29 | Alta | Aprobado |  |
| C31 | Admin | Filtro status | PENDING, COMPLETED, CANCELED, inválido | Coincide con el conteo propio; VALIDATION | Alta | Aprobado |  |
| C32 | Admin | Filtros from y to | Límite exacto de una cita | from incluye, to excluye | Alta | Aprobado |  |
| C33 | Ambos | Filtro view | UPCOMING, HISTORY | Complementarios; UPCOMING = pendientes sin terminar | Alta | Aprobado |  |
| C34 | Ambos | Filtro order | asc, desc, por defecto | Orden correcto; desc por defecto | Alta | Aprobado |  |
| C35 | Admin | Filtro clientId | Existente, inexistente, mal formato | Solo sus citas; vacío; NOT_FOUND (decisión) | Alta | Aprobado |  |
| C36 | Admin | Filtros combinados | clientId+status+from+to+view+order | Intersección exacta | Alta | Aprobado |  |
| C37 | Ambos | includeInactive | true como admin y cliente; TRUE, 1 | Admin ve todos; cliente se ignora | Alta | Aprobado |  |
| C38 | Ambos | JSON profundamente anidado | Miles de corchetes en el cuerpo | 422 VALIDATION, nunca 500 | Media | Falló | /auth/sign-in 100000 niveles de [ → 500 {"error":{"code":"UNKNOWN","message":"Error inesperado."}} |
| C39 | Ambos | Multipart anómalo | Sin boundary, cortado, 1.200 campos, texto de 3 MB | 422 VALIDATION, nunca 500 | Media | Falló | 1.200 campos → 500 {"error":{"code":"UNKNOWN","message":"Error inesperado."}} |

### Fase 3. Funciones

| ID | Rol | Método y ruta | Petición | Resultado esperado | Prioridad | Estado | Nota |
| --- | --- | --- | --- | --- | --- | --- | --- |
| F01 | Público | POST /auth/sign-in | Contraseña errada y correo inexistente | 401 INVALID_CREDENTIALS idénticos | Alta | Aprobado |  |
| F02 | Público | POST /auth/sign-in y sign-up | Correo con mayúsculas y espacios | Entra; repetido da EMAIL_IN_USE | Alta | Aprobado |  |
| F03 | Público | POST /auth/sign-up | Contraseñas débiles, teléfono y correo inválidos, campos faltantes | 422 VALIDATION | Alta | Aprobado |  |
| F04 | Ambos | Sesiones | Cerrar una de dos sesiones | La cerrada da 401; la otra sigue | Alta | Aprobado |  |
| F05 | Ambos | Sesiones | Sesión vencida (expires_at en el pasado, solo en QA) | 401; las demás siguen | Alta | Aprobado |  |
| F06 | Admin | Servicios | Crear, editar y leer de nuevo | Los cambios persisten | Alta | Aprobado |  |
| F07 | Admin | Servicios | Datos inválidos (precio 0, negativo, decimal, texto, nombre corto) | 422 y nada cambia | Alta | Aprobado |  |
| F08 | Ambos | Servicios | Desactivar | El cliente ya no lo ve ni lo reserva; el admin sí | Alta | Aprobado |  |
| F09 | Ambos | Servicios | Eliminar con y sin citas | Con citas se desactiva y se conservan | Alta | Aprobado |  |
| F10 | Cliente | Citas | Historial: autor, detalle y orden | Entradas correctas, de antigua a reciente | Alta | Aprobado |  |
| F11 | Admin | Citas | PATCH sin cambios | 200 y sin entrada nueva | Media | Aprobado |  |
| F12 | Ambos | Disponibilidad | Reservar cada hora ofrecida de un día | Todas dan 201 | Alta | Aprobado |  |
| F13 | Ambos | Disponibilidad | Probar todos los turnos no ofrecidos | Ninguno es reservable | Alta | Aprobado |  |
| F14 | Admin | Disponibilidad | excludeAppointmentId con el mismo y con otro servicio | Usa la duración de la cita o la del servicio nuevo | Alta | Aprobado |  |
| F15 | Admin | Clientes | Buscar sin tildes, en mayúsculas, por correo, teléfono, comodines | Coincidencias correctas | Alta | Aprobado |  |
| F16 | Admin | Clientes | totalVisits y lastVisit de los 24 clientes | Igual al conteo propio | Alta | Aprobado |  |
| F17 | Admin | Dashboard | HOUR, DAY y MONTH contra conteo propio | Iguales | Alta | Aprobado |  |
| F18 | Admin | Dashboard | Parámetros faltantes, inválidos, rango invertido | VALIDATION o ceros | Media | Aprobado |  |
| F19 | Cliente | Cuenta | Editar y releer; vaciar foto y fecha | Persiste | Alta | Aprobado |  |
| F20 | Cliente | Cuenta | Nombre, teléfono, fecha y foto inválidos | 422 y nada cambia | Alta | Aprobado |  |
| F21 | Cliente | Cuenta | Buscar notes en todas sus respuestas | Nunca aparece | Alta | Aprobado |  |
| F22 | Cliente | FAQ | Orden | Igual a la posición configurada | Media | Aprobado |  |
| F23 | Ambos | Imágenes | JPEG, PNG y WebP válidos; abrir la URL | 201; abre sin token y con su tipo | Alta | Aprobado |  |
| F24 | Ambos | Imágenes | Falso, dañado, vacío, GIF, SVG, sin campo | 422 VALIDATION | Alta | Aprobado |  |
| F25 | Ambos | Imágenes | Más de 10 MB y dimensiones enormes | 422 VALIDATION | Alta | Aprobado |  |
| F26 | Ambos | Imágenes | EXIF con GPS y orientación | Sin metadatos y con el giro aplicado | Alta | Aprobado |  |
| F27 | Ambos | Imágenes | Usar la URL en photo e image | Se guarda y se devuelve igual | Alta | Aprobado |  |
| F28 | Staff | Django Admin horario | Cambiar horario y límite de días | La API lo refleja de inmediato | Alta | Aprobado |  |
| F29 | Staff | Django Admin servicios y FAQ | Crear y editar; subir imagen | La API lo refleja | Alta | Aprobado |  |
| F30 | Staff | Django Admin citas | Agregar, editar, borrar | No se puede: solo lectura | Alta | Aprobado | Agregar, editar y borrar dan 403; la acción masiva no hace nada y la cita no cambió |
| F31 | Staff | Django Admin cuentas | Notas; borrar cuenta con citas; cambiar contraseña | Notas en /clients; no se borra; cierra sesiones | Alta | Aprobado |  |
| F32 | Staff | Django Admin datos extremos | Horario con segundos, turnos de 0, imagen que no es URL | Se rechaza lo que rompe el contrato | Media | Falló | abre 08:00:30 → guardado=True, opensAt=08:00, primera hora ofrecida=['2027-01-29T13:00:30.000Z'] |
| F33 | Staff | Django Admin roles | Renombrar o borrar el rol CLIENT | No debe romper el registro | Media | Falló | cambiar el código del rol CLIENT se permite; registro → 500 {"error":{"code":"UNKNOWN","message":"Error inesperado."}}, GET /clients total=0 |

### Fase 4. Reglas de negocio

| ID | Rol | Método y ruta | Petición | Resultado esperado | Prioridad | Estado | Nota |
| --- | --- | --- | --- | --- | --- | --- | --- |
| R01 | Cliente | POST /appointments | Hora pasada y hora actual | PAST_DATE | Alta | Aprobado |  |
| R02 | Cliente | POST /appointments | 07:30, 08:00 y último turno que cabe; el siguiente | OUTSIDE o 201 en el límite exacto | Alta | Aprobado |  |
| R03 | Cliente | POST /appointments | Domingo | OUTSIDE_BUSINESS_HOURS | Alta | Aprobado |  |
| R04 | Cliente | POST /appointments | Termina justo al cierre y un turno después | 201 / OUTSIDE_BUSINESS_HOURS | Alta | Aprobado |  |
| R05 | Cliente | POST /appointments | 10:15, 10:00:01, 10:00:00.001 | VALIDATION | Alta | Aprobado |  |
| R06 | Cliente | POST /appointments | Último día permitido y el siguiente | 201 / TOO_FAR_AHEAD | Alta | Aprobado |  |
| R07 | Cliente | POST /appointments | Cruces: igual, dentro, contiene, inicio, final | SCHEDULE_CONFLICT en todos | Alta | Aprobado |  |
| R08 | Cliente | POST /appointments | Consecutivas exactas, antes y después | 201 | Alta | Aprobado |  |
| R09 | Cliente | POST /appointments | Varios errores a la vez | El primero en el orden del contrato | Alta | Aprobado |  |
| R10 | Admin | PATCH, complete, cancel | Cita completada y cancelada | APPOINTMENT_NOT_PENDING | Alta | Aprobado |  |
| R11 | Admin | PUT /services/:id | Cambiar precio y duración | Las citas conservan los suyos | Alta | Aprobado |  |
| R12 | Cliente | POST /appointments | Servicio inactivo e inexistente | SERVICE_INACTIVE / NOT_FOUND | Alta | Aprobado |  |
| R13 | Cliente | POST /appointments | Repetir la misma reserva | 200 con la misma cita; una sola en la base | Alta | Aprobado |  |
| R14 | Cliente | POST /appointments | Repetir con el servicio ya inactivo; repetir una cancelada | 200 la misma; 201 una nueva | Media | Aprobado |  |
| R15 | Cliente | POST /appointments, sign-up, account | Enviar price, duration, clientId, status, role | Se ignoran | Alta | Aprobado |  |
| R16 | Admin | PATCH /appointments/:id | Enviar status, price, clientId | Se ignoran | Alta | Aprobado |  |
| R17 | Admin | PATCH /appointments/:id | Mover a ocupada, a su propia hora, a parte de su intervalo | CONFLICT; 200; 200 | Alta | Aprobado |  |
| R18 | Admin | PATCH /appointments/:id | Cambiar servicio: aplica precio y duración y revalida | 200 o SCHEDULE_CONFLICT | Alta | Aprobado |  |
| R19 | Admin | PATCH /appointments/:id | Descripción de una cita que ya empezó | 200, sin PAST_DATE | Alta | Aprobado |  |
| R20 | Admin | POST complete | Completar una cita futura | Contrato no lo prohíbe: 200 | Baja | Aprobado |  |
| R21 | Cliente | Cancelar | La hora se libera y otro la toma | 201 | Alta | Aprobado |  |
| R22 | Ambos | Hora de Bogotá | Cita que cruza la medianoche UTC del 31 de diciembre | Día, mes y año de Bogotá en dashboard y disponibilidad | Alta | Aprobado |  |
| R23 | Admin | Hora de Bogotá | HOUR, DAY y MONTH en el cambio de año | Posiciones 18-19, 31 y 12 | Alta | Aprobado |  |
| R24 | Cliente | POST /appointments | Mismo instante con otra zona (-05:00) | Se trata como el mismo; responde en UTC | Media | Aprobado |  |

### Fase 5. Permisos y seguridad

| ID | Rol | Método y ruta | Petición | Resultado esperado | Prioridad | Estado | Nota |
| --- | --- | --- | --- | --- | --- | --- | --- |
| S01 | Todos | Todas las rutas | Matriz completa rol × ruta × método | Según ROLES_AND_PERMISSIONS | Alta | Aprobado |  |
| S02 | Cliente | Citas ajenas | Ver, cancelar | NOT_FOUND idéntico al de una inexistente | Alta | Aprobado |  |
| S03 | Cliente | GET /appointments?clientId=otro | Filtrar por otra persona | Se ignora: solo las propias | Alta | Aprobado |  |
| S04 | Cliente | GET /availability | excludeAppointmentId ajeno | NOT_FOUND | Alta | Aprobado |  |
| S05 | Staff | Quitar un permiso en Django Admin | Siguiente petición con la sesión abierta | FORBIDDEN de inmediato; al devolverlo, 200 | Alta | Aprobado |  |
| S06 | Sin sesión | Tokens | Alterado, vacío, muy largo, Basic, sin esquema, con espacios | 401 UNAUTHENTICATED | Alta | Aprobado |  |
| S07 | Público | POST /auth/sign-in | Tiempo con correo existente e inexistente | Sin diferencia clara | Alta | Aprobado |  |
| S08 | Público | POST /auth/sign-in | 11 intentos con valores por defecto | 429 desde el 11 con Retry-After | Alta | Aprobado |  |
| S09 | Público | POST /auth/sign-in | 40 intentos simultáneos | Pasan exactamente 10 entre todos los procesos | Alta | Aprobado |  |
| S10 | Público | POST /auth/sign-in | Cambiar X-Forwarded-For, mayúsculas del correo | No evade el límite | Alta | Aprobado |  |
| S11 | Público | POST /auth/sign-up | 31 registros desde una IP | 429 desde el 31 | Media | Aprobado |  |
| S12 | Todos | Inyección SQL | En search, ids, filtros y cuerpos | Sin efecto y sin 500 | Alta | Aprobado |  |
| S13 | Cliente | HTML en textos | Nombre, descripción y motivo; vista en Django Admin | JSON literal; el Admin lo escapa | Alta | Aprobado |  |
| S14 | Sin sesión | /media | ../, %2e%2e, nombres inventados | 404 JSON | Alta | Aprobado |  |
| S15 | Ambos | POST /images | Nombre de archivo malicioso | Se ignora: nombre aleatorio | Alta | Aprobado |  |
| S16 | - | Registros | Buscar contraseñas, tokens y búsquedas | No aparecen | Alta | Aprobado |  |
| S17 | - | Registros | Saltos de línea en la ruta | No permiten falsificar líneas | Media | Falló | %0a en la ruta crea 2 líneas falsas idénticas a las reales |
| S18 | - | Cabeceras y CORS | nosniff, frame, no-store; origen permitido y ajeno | Presentes; solo el permitido | Media | Aprobado |  |
| S19 | - | ALLOWED_HOSTS | Host desconocido | Error JSON, no se atiende | Alta | Aprobado |  |
| S20 | - | Producción | Arrancar sin SECRET_KEY, contraseña local, DEBUG, http | No arranca | Alta | Aprobado | Se niega sin SECRET_KEY, con local-only, con DEBUG y sin https |
| S21 | - | Producción | Arrancar sin ALLOWED_HOSTS (README: obligatoria) | No arranca | Media | Falló | Arranca con solo localhost permitido (QA-06) |
| S22 | - | Producción | /v1/docs, /v1/schema, error interno, seed_demo | 404, sin detalles, se niega | Alta | Aprobado | Docs y schema 404; 500 sin detalles; seed_demo se niega |
| S23 | - | Producción con Caddy | Receta de DEPLOY.md con certificado local | https, HSTS, URL correcta, docs 404 | Alta | Aprobado | https, HSTS, cookies Secure, URL de imagen https y XFF falso ignorado; ver QA-01 y QA-08 |
| S24 | - | Dependencias | pip-audit sobre requirements/base.txt | Sin vulnerabilidades conocidas | Alta | Falló | Pillow 13.0.0: CVE-2026-137940, no alcanzable desde este código (QA-12) |
| S25 | - | Imagen Docker | Usuario, capas y archivos | Sin root ni secretos | Alta | Aprobado | Usuario app (10001), sin .env, pruebas ni secretos en capas; /app no es escribible |
| S26 | Público | Conexiones lentas | 12 conexiones que no terminan de enviar | La API sigue atendiendo a los demás | Alta | Falló | 14 conexiones lentas dejan /health sin respuesta, directo y por Caddy (QA-01) |
| S27 | Cliente | Django Admin | Entrar con cuenta de cliente | No entra | Alta | Aprobado |  |
| S28 | Cliente | PUT /account | photo con javascript:, data:, archivo local | VALIDATION | Media | Aprobado |  |

### Fase 6. Concurrencia y robustez

| ID | Rol | Método y ruta | Petición | Resultado esperado | Prioridad | Estado | Nota |
| --- | --- | --- | --- | --- | --- | --- | --- |
| X01 | Cliente | POST /appointments | 20 personas, misma hora, 5 rondas | 1 × 201 y 19 × SCHEDULE_CONFLICT | Alta | Aprobado |  |
| X02 | Cliente | POST /appointments | 20 personas, horas que se cruzan en parte, 5 rondas | Ninguna cita cruzada, sin 500 | Alta | Aprobado |  |
| X03 | Cliente | POST /appointments | La misma reserva 10 veces a la vez, 5 rondas | Una sola cita; 1 × 201 y 9 × 200 | Alta | Aprobado |  |
| X04 | Admin | complete y cancel a la vez | 20 rondas | Uno gana, el otro APPOINTMENT_NOT_PENDING | Alta | Aprobado |  |
| X05 | Admin | PATCH a la vez | Dos citas a la misma hora, 20 rondas | Una lo logra | Alta | Aprobado |  |
| X06 | Ambos | DELETE servicio y reservar | A la vez, 20 rondas | Sin 500 ni citas huérfanas | Alta | Aprobado |  |
| X07 | Público | POST /auth/sign-up | Mismo correo 10 veces a la vez, 5 rondas | Una cuenta; las demás EMAIL_IN_USE | Alta | Aprobado |  |
| X08 | - | Base de datos | Buscar cruces tras todo lo anterior | Cero | Alta | Aprobado |  |
| X09 | Ambos | Textos | Largos, emojis, espacios, nulos, sustitutos sueltos | Se guardan bien o VALIDATION, nunca 500 | Alta | Aprobado |  |
| X10 | Admin | Números | Negativos, decimales, enormes, NaN, booleanos | VALIDATION | Alta | Aprobado |  |
| X11 | Ambos | Fechas | Imposibles, sin zona, año 0 y 9999, tipos equivocados | VALIDATION | Alta | Aprobado |  |
| X12 | Todos | Base de datos apagada | Peticiones y /health | Error JSON en menos de 15 s; /health 503 | Alta | Falló | base congelada (pause): [('/health', 503, 5029), ('/services', 500, 5028), ('/appointments', 500, 5028), ('/auth/sign-in', 'ReadTimeout', 40015), ('/dashboard?from=2026-01-01T00:00:00Z&to=2027-01-01T00:00:00Z&grouping=MO |
| X13 | Todos | Base de datos encendida | Sin reiniciar la API | Se recupera sola | Alta | Aprobado |  |
| X14 | Todos | Reinicio de contenedores | Datos, imágenes y sesiones | Siguen ahí | Alta | Aprobado | Tras restart y down/up sin -v: mismas citas y cuentas (md5), sesión e imagen con 200 |
| X15 | Todos | Rendimiento | Mediana y peor caso por endpoint | Muy por debajo de 15 s | Alta | Aprobado |  |
| X16 | - | Consultas N+1 | Consultas por endpoint con 1 y 20 filas | No crecen con las filas | Media | Aprobado |  |
| X17 | - | Copia y restauración | Pasos de DEPLOY.md | Datos e imágenes recuperados | Alta | Aprobado | Restauración idéntica byte a byte según md5 de tablas e imágenes |
| X18 | Cliente | POST /images | 12 imágenes de 49 megapíxeles a la vez | La API sigue viva y responde a otros | Alta | Aprobado |  |
| X19 | Ambos | Mezcla de carga | 20 usuarios durante 20 s | Sin 500 | Media | Aprobado |  |

### Fase 7. Exploración libre

| ID | Rol | Método y ruta | Petición | Resultado esperado | Prioridad | Estado | Nota |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E01 | Cliente | App con mala conexión | Cortar la respuesta y reintentar todo | Sin duplicados ni estados raros | Alta | Aprobado |  |
| E02 | Cliente | Cliente curioso | Manipular peticiones, parámetros repetidos, métodos falsos | Sin acceso indebido | Alta | Aprobado |  |
| E03 | Admin | Negocio lleno | Día completo, mover y cancelar | Coherente | Media | Aprobado |  |
| E04 | - | README desde cero | Seguir los pasos literalmente | Se entiende y funciona | Media | Aprobado | Funciona; las dudas están en Mejoras |
| E05 | - | Documentos | Comparar README, DEPLOY y contrato con lo observado | Sin contradicciones | Media | Falló | README dice que ALLOWED_HOSTS es obligatoria y no lo es (QA-06) |
| E06 | - | Servidor real | Dominio y HTTPS públicos | Igual que en local | Alta | No probado | No hay servidor ni dominio reales |
| E07 | Ambos | Teléfono físico con la app | Recorrido completo | Funciona | Alta | No probado | No se usó un teléfono ni un emulador |

### Fase +. Agregados durante la ejecución

| ID | Rol | Método y ruta | Petición | Resultado esperado | Prioridad | Estado | Nota |
| --- | --- | --- | --- | --- | --- | --- | --- |
| C40 | Público | POST /auth/sign-in | Cuerpo válido enviado por partes (Transfer-Encoding: chunked) | Se lee igual que con Content-Length | Media | Falló | 422: el cuerpo se toma como vacío, 3 de 3 veces (QA-10) |
| X20 | Ambos | Reutilizar la conexión tras un rechazo | Foto de 200 KB con sesión vencida y otra petición en la misma conexión | La segunda recibe respuesta, o el servidor avisa que cierra | Media | Falló | La siguiente petición queda sin respuesta en 10 de 10 (QA-02) |

### Matriz de permisos

Código HTTP obtenido. 401 es `UNAUTHENTICATED`; 403, `FORBIDDEN`. Los 404 y 422 prueban que pasó el permiso, con un dato inexistente o inválido a propósito.

| Método | Ruta | Administrador | Cliente | Sin sesión |
| --- | --- | :---: | :---: | :---: |
| GET | /auth/permissions | 200 | 200 | 401 |
| GET | /services | 200 | 200 | 401 |
| GET | /services/:id | 200 | 200 | 401 |
| POST | /services | 422 | 403 | 401 |
| PUT | /services/:id | 200 | 403 | 401 |
| DELETE | /services/:id | 404 | 403 | 401 |
| GET | /appointments | 200 | 200 | 401 |
| GET | /appointments/:id (ajena) | 200 | 404 | 401 |
| GET | /appointments/:id | 200 | 200 | 401 |
| POST | /appointments | 403 | 422 | 401 |
| PATCH | /appointments/:id | 200 | 403 | 401 |
| POST | /appointments/:id/complete | 404 | 403 | 401 |
| POST | /appointments/:id/cancel | 404 | 404 | 401 |
| GET | /business-hours | 200 | 200 | 401 |
| GET | /availability | 200 | 200 | 401 |
| GET | /clients | 200 | 403 | 401 |
| GET | /clients/:id | 200 | 403 | 401 |
| GET | /dashboard | 200 | 403 | 401 |
| GET | /account | 200 | 200 | 401 |
| PUT | /account | 200 | 200 | 401 |
| GET | /faq | 403 | 200 | 401 |
| POST | /images | 201 | 201 | 401 |

`/auth/sign-in` y `/auth/sign-up` son públicas. Todas las celdas coinciden con lo esperado.

## 6. Tiempos de respuesta

Una petición a la vez, con unas 2.800 citas. En milisegundos.

| Endpoint | Muestras | Mediana | Peor |
| --- | ---: | ---: | ---: |
| GET /health | 30 | 3 | 5 |
| POST /auth/sign-in | 15 | 627 | 670 |
| GET /auth/permissions | 30 | 9 | 13 |
| GET /services | 30 | 10 | 15 |
| GET /services/:id | 30 | 10 | 37 |
| GET /appointments (admin, 2.400+) | 30 | 20 | 26 |
| GET /appointments última página | 30 | 27 | 36 |
| GET /appointments (cliente) | 30 | 23 | 32 |
| GET /appointments/:id | 30 | 14 | 16 |
| GET /availability | 30 | 14 | 16 |
| GET /business-hours | 30 | 7 | 11 |
| GET /clients | 30 | 14 | 18 |
| GET /clients?search | 30 | 15 | 17 |
| GET /clients/:id | 30 | 12 | 14 |
| GET /dashboard (año) | 30 | 14 | 16 |
| GET /account | 30 | 8 | 10 |
| PUT /account | 30 | 48 | 51 |
| GET /faq | 30 | 9 | 12 |
| POST /images (12 MP, 6 MB) | 5 | 456 | 470 |
| POST /appointments | 20 | 61 | 70 |
| PATCH /appointments/:id | 20 | 56 | 60 |
| POST /appointments/:id/cancel | 20 | 56 | 63 |

- Con 20 usuarios a la vez: 3801 peticiones en 20 s: {200: 3233, 201: 80, 'SCHEDULE_CONFLICT': 488}; mediana 101 ms, p95 167 ms, peor 270 ms.
- Iniciar sesión tarda más a propósito, para proteger las contraseñas. El tiempo no revela si el correo existe: medianas de 40: existe 613 ms (±17), no existe 614 ms (±198), desactivada 614 ms (±16).
- Sin consultas N+1: {'citas, 1 fila': 5, 'citas, 20 filas': 5, 'clientes, 1 fila': 4, 'clientes, 20 filas': 4, 'servicios': 3, 'disponibilidad': 5, 'dashboard': 3, 'permisos': 3, 'detalle de cliente': 3}.

## 7. Lo que no se probó

| Qué | Motivo |
| --- | --- |
| Servidor real con dominio y HTTPS público | No hay uno. Se probó en local con Caddy y certificado propio |
| La app en un teléfono o emulador | Fuera de este entorno. Los efectos en la app salen de leer su código |
| Renovación del certificado y copias con `cron` | Necesitan un servidor real |
| Borrar del todo el rol CLIENT | Solo se vio que Django Admin lo ofrece |
| `createsuperuser` con preguntas en pantalla | Solo se probó `--noinput` |
| Uso prolongado (horas o días) | La sesión duró menos de una hora |

**Aclaraciones**

- Este archivo se actualizó al inicio y al final, no después de cada fase.
- Tres comprobaciones fallaron primero por un error de los scripts, que contaban datos creados por otros a la vez. Se corrigieron y repitieron.
- Se descartaron una ronda de subidas lentas con datos mal formados y otra por un puerto de prueba trabado. Ambas se repitieron bien.

## 8. Cierre

- Comparación de hashes: los 146 archivos que había al empezar siguen idénticos. Solo se agregaron `docs/QA_REPORT.md` y `docs/qa/`.
- Entorno de QA eliminado: contenedores, redes, volúmenes e imágenes de `mobileia-qa` y `mobileia-qa-prod`.
- Backend del puerto 8000: sigue encendido, sin reinicios desde las 01:52, y responde `/health`. No se escribió en su base.
