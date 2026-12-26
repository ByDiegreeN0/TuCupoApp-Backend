# Conectar la app

La app ya tiene sus clases HTTP. Solo falta que el teléfono encuentre este backend y que la app deje de usar los datos simulados. Son dos archivos `.env`, uno en cada proyecto.

## 1. Averigua la IP de tu computador

`localhost` en el teléfono es el propio teléfono, así que hace falta la IP. En una terminal:

```powershell
ipconfig
```

Busca **Dirección IPv4** en el adaptador **Wi-Fi** o **Ethernet**. Suele empezar por `192.168.` o `10.`. Ignora los adaptadores de VPN o virtuales (Radmin, Hamachi, WSL, VirtualBox): su dirección no sirve para el teléfono.

El teléfono y el computador deben estar en la misma red. Los ejemplos usan `192.168.1.10`: cámbiala por la tuya.

## 2. Configura el backend

Si no tienes `.env`, créalo con `Copy-Item .env.example .env`. Pon la **misma IP** en las dos líneas:

```bash
ALLOWED_HOSTS=localhost,10.0.2.2,192.168.1.10
PUBLIC_BASE_URL=http://192.168.1.10:8000
```

- `ALLOWED_HOSTS` son las direcciones por las que se acepta llamar a la API.
- `PUBLIC_BASE_URL` es la dirección con la que se arman las URL de las imágenes.

Aplica el cambio:

```powershell
docker compose up -d
```

**Compruébalo antes de seguir:** abre `http://192.168.1.10:8000/health` en el navegador del teléfono. Debe decir `{"status": "ok"}`.

Si no abre, casi siempre es el Firewall de Windows. En una terminal **como administrador**:

```powershell
New-NetFirewallRule -DisplayName "MobileIA API" -Direction Inbound -Protocol TCP -LocalPort 8000 -Action Allow -Profile Private
```

La red debe estar marcada como **privada** en la configuración de Windows.

## 3. Apunta la app a este backend

En el proyecto `MobileIA`, crea `.env` a partir de `.env.example` y pon:

```bash
EXPO_PUBLIC_DATA_SOURCE=api
EXPO_PUBLIC_API_URL=http://192.168.1.10:8000/v1
```

| Dónde corre la app | `EXPO_PUBLIC_API_URL` |
| --- | --- |
| Teléfono | `http://192.168.1.10:8000/v1` |
| Emulador de Android | `http://10.0.2.2:8000/v1`, o la IP |

En el emulador es más sencillo usar también la IP: las imágenes siempre salen de `PUBLIC_BASE_URL`, que solo puede tener un valor. Si usas `10.0.2.2` en la app, pon `PUBLIC_BASE_URL=http://10.0.2.2:8000`.

Reinicia Expo, porque lee las variables al arrancar:

```powershell
npx expo start --clear
```

### Probar sin crear `.env`

Expo vigila el `.env`: si ya hay un `npx expo start` abierto, crearlo o cambiarlo también lo afecta. Para usar el backend solo en una terminal, sin tocar la otra:

```powershell
$env:EXPO_PUBLIC_DATA_SOURCE='api'; $env:EXPO_PUBLIC_API_URL='http://192.168.1.10:8000/v1'; npx expo start --port 8082
```

Estos valores tienen prioridad sobre el `.env` y duran hasta cerrar esa terminal.

## 4. Recorrido de prueba

1. Entra con `cliente@demo.co` / `Cliente123`. Debes ver dos citas próximas.
2. Agenda una cita, ábrela y cancélala.
3. Entra con `admin@demo.co` / `Admin123`. Revisa el panel, busca un cliente sin tildes y edita una cita.
4. Crea un servicio con foto. La foto debe verse.
5. Entra con `cliente.spa@demo.co` / `Cliente123`. Debes ver los servicios del spa y ninguno de la barbería.
6. Cierra y abre la app: la sesión debe seguir.

## Bueno saberlo

- **Volver a los datos simulados:** pon `EXPO_PUBLIC_DATA_SOURCE=mock` y reinicia Expo.
- **Las clases HTTP** están junto a cada `…Mock`, en `src/*/infrastructure/`. Las explica `docs/CONNECT_BACKEND.md` de la app.
- **Si cambia tu IP** (otra red, o el router la renueva), actualiza los dos `.env`. Las imágenes guardadas siguen funcionando: en la base solo se guarda su nombre.
- **Demasiados intentos.** Tras 10 inicios de sesión fallidos con el mismo correo, el backend responde `429` y la app pide esperar unos minutos. El límite se ajusta en el `.env` del backend.
- **`http` solo sirve para desarrollar** con Expo Go. Una app compilada para las tiendas necesita `https`: ver [DEPLOY.md](DEPLOY.md).
