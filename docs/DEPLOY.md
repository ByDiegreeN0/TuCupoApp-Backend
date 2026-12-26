# Publicar en un servidor

Guía para un servidor Linux con Docker y un dominio que apunte a él. Los ejemplos usan `api.ejemplo.com`.

> **Qué se comprobó.** La configuración de producción y esta receta con Caddy se probaron en local, con un certificado de prueba. Falta probarla con un dominio y un servidor reales.

## 1. Variables

Copia `.env.example` como `.env` en el servidor:

```bash
APP_ENV=production
SECRET_KEY=            # la clave generada abajo
POSTGRES_PASSWORD=     # otra distinta
ALLOWED_HOSTS=api.ejemplo.com
PUBLIC_BASE_URL=https://api.ejemplo.com
CORS_ALLOWED_ORIGINS=
DOMAIN=api.ejemplo.com
```

Genera cada clave con:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(64))"
```

Con `APP_ENV=production` la API **no arranca** si falta `SECRET_KEY` o `ALLOWED_HOSTS`, si la contraseña de la base es la local, si `DEBUG` está activo o si `PUBLIC_BASE_URL` no usa `https`. Además desaparece `/v1/docs` y `seed_demo` se niega a correr.

El archivo `.env` no se sube a Git. Protégelo con `chmod 600 .env`.

## 2. HTTPS

Caddy recibe el tráfico, obtiene el certificado y lo renueva solo. Detrás sigue Nginx, el servicio `proxy`, que protege a la API de las conexiones lentas. Crea estos dos archivos junto a `compose.yaml`.

**`Caddyfile`**

```text
{$DOMAIN} {
	reverse_proxy proxy:8000
}
```

**`compose.production.yaml`**

```yaml
services:
  db:
    restart: unless-stopped

  api:
    restart: unless-stopped

  proxy:
    restart: unless-stopped
    # Solo Caddy habla con Nginx.
    ports: !reset []
    volumes:
      - ./docker/nginx/behind-https.conf:/etc/nginx/extra/behind-https.conf:ro

  caddy:
    image: caddy:2
    restart: unless-stopped
    depends_on:
      - proxy
    ports:
      - '80:80'
      - '443:443'
    environment:
      DOMAIN: ${DOMAIN}
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile:ro
      - caddy-data:/data

volumes:
  caddy-data:
```

`behind-https.conf` hace que Nginx crea la IP que le informa Caddy, para contar los intentos de cada persona. **Úsalo solo con el puerto de `proxy` cerrado**, como arriba: de lo contrario, cualquiera podría inventar su dirección y evitar el límite.

**No publiques el puerto de `api`.** Gunicorn atiende pocas peticiones a la vez y unas cuantas conexiones lentas lo dejan sin responder. Si usas otro servicio en lugar de estos contenedores, confirma que guarde completas las peticiones y las respuestas (*request and response buffering*).

## 3. Encender

```bash
docker compose -f compose.yaml -f compose.production.yaml up --build -d --wait
docker compose exec api python manage.py createsuperuser
```

Entra a `/admin/` con esa cuenta y crea el primer negocio, como explica el [README](../README.md#agregar-un-negocio).

Comprueba `https://api.ejemplo.com/health`. Las migraciones se aplican solas en cada arranque.

**Actualizar:** haz una copia de seguridad, trae el código nuevo y repite el primer comando.

## 4. Copias de seguridad

Hay que guardar dos cosas: la base de datos y las imágenes.

```bash
mkdir -p backups
docker compose exec -T db sh -c 'pg_dump -U "$POSTGRES_USER" -d "$POSTGRES_DB" -Fc -f /tmp/mobileia.dump'
docker compose cp db:/tmp/mobileia.dump "backups/$(date +%F).dump"
docker compose exec -T api tar -czf - -C /app media > "backups/$(date +%F)-media.tgz"
```

Prográmalo a diario con `cron`, guarda las copias **en otro lugar** y ensaya la restauración de vez en cuando. En Windows usa los dos primeros comandos y `docker compose cp api:/app/media backups/media`: la redirección `>` de PowerShell daña los archivos binarios.

**Restaurar.** Reemplaza lo que haya en la base:

```bash
docker compose cp backups/2026-12-26.dump db:/tmp/mobileia.dump
docker compose stop api
docker compose exec -T db sh -c 'pg_restore -U "$POSTGRES_USER" -d "$POSTGRES_DB" --clean --if-exists /tmp/mobileia.dump'
docker compose start api
docker compose exec -T api tar -xzf - -C /app < backups/2026-12-26-media.tgz
```

## 5. Antes de abrir al público

- [ ] `https://api.ejemplo.com/v1/docs` responde 404.
- [ ] Ninguna cuenta `@demo.co` existe en el servidor.
- [ ] Hay copias de seguridad automáticas y ya restauraste una.
- [ ] Solo los puertos 80 y 443 están abiertos.
- [ ] La app usa `EXPO_PUBLIC_API_URL=https://api.ejemplo.com/v1`.
- [ ] Si puedes, limita `/admin/` a tu IP o a una VPN.

## Notas

- **HSTS** dura un año: los navegadores recuerdan que el dominio es solo `https`. Si dudas, empieza con `SECURE_HSTS_SECONDS=3600`.
- **PostgreSQL:** actualizar de versión mayor (18 a 19) requiere copiar y restaurar. No basta con cambiar la imagen.
- **Registros:** `docker compose logs api`. Muestran método, ruta, estado y duración, nunca contraseñas, tokens ni búsquedas. Lo que Nginx rechaza sin llegar a la API sale en `docker compose logs proxy`.
- **Más carga:** sube `WEB_CONCURRENCY`. Cada proceso abre hasta `WEB_THREADS` conexiones, y PostgreSQL admite 100 por defecto.
- **Imágenes de más de 24 MB:** además de `MAX_IMAGE_MB`, sube `client_max_body_size` en `docker/nginx/nginx.conf`.
