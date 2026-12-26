# MobileIA · Backend

API REST de la app de citas (Expo / React Native). Django, Django REST Framework y PostgreSQL, todo en Docker.

- [Conectar la app](docs/CONNECT_APP.md)
- [Arquitectura](docs/ARCHITECTURE.md)
- [Publicar en un servidor](docs/DEPLOY.md)
- [Estado y decisiones](docs/PROGRESS.md)

## Ejecutar paso a paso

Solo necesitas [Docker Desktop](https://www.docker.com/products/docker-desktop/) abierto. Los comandos se escriben en una terminal dentro de esta carpeta.

**1. Encender.** La primera vez tarda unos minutos.

```powershell
docker compose up --build -d --wait
```

**2. Cargar los datos de ejemplo.** Se puede repetir: no duplica nada.

```powershell
docker compose exec api python manage.py seed_demo
```

**3. Comprobar.** Abre <http://localhost:8000/health>. Debe decir `{"status": "ok"}`.

| Dirección | Qué es |
| --- | --- |
| <http://localhost:8000/v1/docs> | Documentación interactiva de la API (solo en desarrollo, necesita internet) |
| <http://localhost:8000/admin/> | Django Admin: horario, servicios, cuentas, preguntas, roles y citas |

| Usuario de prueba | Contraseña | Tipo |
| --- | --- | --- |
| `admin@demo.co` | `Admin123` | Administración. También entra a Django Admin |
| `cliente@demo.co` | `Cliente123` | Cliente. Los otros 23 clientes usan la misma contraseña |

**4. Usarla desde el teléfono.** Sigue [CONNECT_APP.md](docs/CONNECT_APP.md).

### Uso diario

| Para | Comando |
| --- | --- |
| Encender | `docker compose up -d` |
| Apagar, sin perder datos | `docker compose down` |
| Aplicar cambios del código o de `.env` | `docker compose up --build -d` |
| Ver los registros | `docker compose logs -f api` |
| Empezar de cero. **Borra todos los datos y las imágenes** | `docker compose down -v` |

Las citas de ejemplo se crean alrededor del día en que ejecutas `seed_demo`. Si pasadas unas semanas ya no quedan próximas, empieza de cero y vuelve a cargarlas.

## Crear un administrador

```powershell
docker compose exec api python manage.py createsuperuser
```

Pide correo, nombre, teléfono (10 dígitos) y contraseña. Esa cuenta entra a la app como administración y también a Django Admin.

Para dar acceso solo a la app: en Django Admin, **Cuentas › Añadir cuenta**, y elige el rol **Administración**.

## Pruebas

Usan su propia base de datos en memoria: nunca tocan tus datos.

```powershell
docker compose run --rm --build test
```

```powershell
docker compose run --rm test ruff check .
```

```powershell
docker compose run --rm test python manage.py makemigrations --check
```

Al terminar, `docker compose stop test-db` apaga esa base.

## Variables

Se leen del archivo `.env`. Sin él todo funciona, pero solo desde este computador. Si no existe, créalo:

```powershell
Copy-Item .env.example .env
```

Edita `.env` y aplica con `docker compose up -d`. **(P)** = obligatoria en producción: sin ella, la API no arranca.

| Variable | Qué hace | Por defecto |
| --- | --- | --- |
| `APP_ENV` | `development` o `production` | `development` en `compose.yaml`; `production` si falta |
| `DEBUG` | Páginas de error detalladas. Prohibida en producción | `false` |
| `SECRET_KEY` **(P)** | Firma las sesiones de Django Admin | Se genera al iniciar |
| `ALLOWED_HOSTS` **(P)** | Direcciones por las que se puede llamar a la API, separadas por comas | Este computador y el emulador de Android |
| `PUBLIC_BASE_URL` **(P)** | Dirección con la que se arman las URL de las imágenes. En producción, con `https://` | `http://localhost:8000` |
| `CORS_ALLOWED_ORIGINS` | Sitios web que pueden llamar a la API, como Expo web. El teléfono no lo necesita | Ninguno |
| `API_PORT` | Puerto en este computador | `8000` |
| `POSTGRES_DB`, `POSTGRES_USER` | Nombre y usuario de la base de datos | `mobileia` |
| `POSTGRES_PASSWORD` **(P)** | Contraseña de la base. Se fija al crearla | `local-only`, no válida en producción |
| `SESSION_TOKEN_DAYS` | Días que dura una sesión de la app | `30` |
| `RATE_LIMIT_WINDOW_MINUTES` | Duración de la ventana en la que se cuentan los intentos | `15` |
| `SIGN_IN_MAX_PER_ACCOUNT` | Intentos de inicio de sesión por correo y dirección IP | `10` |
| `SIGN_IN_MAX_PER_IP` | Intentos de inicio de sesión por dirección IP | `100` |
| `SIGN_UP_MAX_PER_IP` | Registros por dirección IP | `30` |
| `MAX_IMAGE_MB` | Peso máximo de una imagen. Para más de 24, ver [DEPLOY.md](docs/DEPLOY.md) | `10` |
| `SECURE_SSL_REDIRECT` | Lleva de `http` a `https` | Sí en producción |
| `SECURE_HSTS_SECONDS` | Tiempo que los navegadores recuerdan usar solo `https` | Un año en producción |
| `WEB_CONCURRENCY`, `WEB_THREADS` | Procesos de Gunicorn y peticiones simultáneas de cada uno | `3` y `4` |
| `LOG_LEVEL` | Detalle de los registros | `INFO` |

Fuera de Docker Compose también existen `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_STATEMENT_TIMEOUT_MS`, `MEDIA_ROOT` y `TRUST_PROXY_HEADERS` (`true` solo si nadie puede llegar a la API sin pasar por un proxy propio).

## Dependencias

Las versiones están fijadas, con sus verificaciones, en `requirements/*.txt`. Para actualizar una, cambia su número en `requirements/*.in` y regenera los `.txt`:

```powershell
docker run --rm -v "${PWD}:/w" -w /w/requirements python:3.14-slim sh -c "pip install -q pip-tools && pip-compile -q --generate-hashes --strip-extras --allow-unsafe -o base.txt base.in && pip-compile -q --generate-hashes --strip-extras --allow-unsafe -o dev.txt dev.in"
```

## Problemas frecuentes

| Síntoma | Solución |
| --- | --- |
| `Cannot connect to the Docker daemon` o `error during connect` | Abre Docker Desktop y espera a que termine de iniciar |
| `port is already allocated` | Otro programa usa el puerto 8000. Pon `API_PORT=8001` en `.env` |
| `Revisa que la dirección esté en ALLOWED_HOSTS` | Agrega a `ALLOWED_HOSTS` la IP que estás usando |
| La app funciona, pero no se ven las imágenes | `PUBLIC_BASE_URL` no apunta a la IP de este computador |
| `password authentication failed` | Cambiaste `POSTGRES_PASSWORD` con la base ya creada. Vuelve a la anterior o empieza de cero |
