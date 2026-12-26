# Varios negocios en una sola app

Aprobado por Diego el 26 de diciembre de 2026.

## Para qué

Una sola app publicada sirve a muchos negocios (barbería, spa, tienda). Cada uno ve solo sus clientes, servicios, citas, horario y preguntas, y tiene sus colores. Sumar un negocio no exige publicar otra versión de la app.

**Fuera de alcance:** vender productos con carrito o inventario, una misma cuenta en varios negocios, y que cada negocio edite sus colores desde la app.

## Enfoques considerados

| Tema | Elegido | Descartado y por qué |
| --- | --- | --- |
| Quién agrupa a los clientes | Un **negocio**, con uno o varios administradores | Atar los clientes a la cuenta del administrador: si cambia la persona, se pierden |
| Cómo llega un cliente | Con un **código**, solo al registrarse | Una lista: todos verían qué negocios usan la app |
| Correo | Único en todo el sistema: una cuenta, un negocio | Único por negocio: obligaría a pedir el código en cada inicio de sesión |
| Separar los datos | Columna `business` y consultas que la exigen | Una base o un esquema por negocio: cada migración se repetiría por cliente |
| Colores | Color principal y modo claro u oscuro. La app deduce el resto | Nombre de paleta: cada color nuevo exige actualizar la app. Los más de 20 colores: es fácil dejar algo ilegible |

## Contrato nuevo

**Negocio.** Siempre con esta forma:

```json
{
  "id": "7c0e…",
  "code": "SPA-ROSA",
  "name": "Spa Rosa",
  "tagline": "Un rato para ti",
  "logo": "https://…/logo.png",
  "theme": { "mode": "LIGHT", "primary": "#db2777", "onPrimary": "#ffffff" }
}
```

- `tagline` puede ser `""` y `logo`, `null`.
- `mode` es `LIGHT` o `DARK`. Los colores son siempre `#rrggbb` en minúsculas.
- Garantías del backend: `onPrimary` sobre `primary` contrasta 4,5 o más. `primary` contrasta 3 o más con cualquier fondo entre `#f5f5f5` y `#ffffff` en `LIGHT`, y entre `#000000` y `#1f1f1f` en `DARK`.

**Cambios por ruta**

| Ruta | Cambio |
| --- | --- |
| `GET /businesses/:code` | Nueva y pública. Responde el negocio. `NOT_FOUND` si el código no existe; `RATE_LIMITED` con demasiados intentos. No distingue mayúsculas ni espacios alrededor |
| `POST /auth/sign-up` | Campo nuevo y obligatorio, `businessCode`. Falta o está vacío: `VALIDATION`. No existe: `NOT_FOUND`. Se revisa antes que `EMAIL_IN_USE` |
| `POST /auth/sign-in`, `POST /auth/sign-up`, `GET /auth/permissions` | La respuesta agrega `business` |
| Todas las demás | Misma forma. Solo ven lo del negocio de la sesión: lo de otro responde `NOT_FOUND` |

`POST /auth/sign-in` no cambia lo que recibe.

## Reglas

- **Una agenda por negocio.** Dos citas activas del mismo negocio nunca se cruzan; las de negocios distintos no se estorban. Se conservan el turno, la comprobación y la `ExclusionConstraint`, ahora con el negocio incluido.
- El turno de la agenda es la fila del negocio. Orden de bloqueo: cita, servicio, negocio.
- El horario pasa a ser parte del negocio, así ninguno puede quedar sin horario.
- Una cuenta sin negocio (quien administra la plataforma) entra a Django Admin, pero no a la app.
- Una cuenta con citas no puede cambiar de negocio.
- Lo que ya existe pasa a "Barbería Central" (`BARBERIA-CENTRAL`), sin perder nada.

## Plan

1. `apps/businesses`: modelo con horario y tema, reglas de color, `GET /businesses/:code` y Django Admin.
2. Migraciones: columna opcional, traspaso de datos, columna obligatoria y restricción nueva.
3. Cada consulta recibe el negocio: servicios, citas, disponibilidad, clientes, panel y preguntas.
4. Registro con código y `business` en la sesión.
5. Datos de ejemplo con dos negocios.
6. Prueba de aislamiento que recorre todas las rutas y falla si se agrega una sin incluirla.
7. Suite completa, reglas rotas a propósito y ensayo de la migración en una copia de los datos reales.
