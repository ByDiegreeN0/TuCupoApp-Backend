"""Two sample businesses with their people. In Spanish, because people read them."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Sample:
    """A business and everything needed to try the app in it."""

    business: dict
    admin: dict
    client: dict
    # They share the password of the client above.
    others: tuple[str, ...]
    services: tuple[dict, ...]
    faq: tuple[tuple[str, str], ...]


ADMIN = {
    "name": "Carolina Duarte",
    "email": "admin@demo.co",
    "password": "Admin123",
    "phone": "3105550101",
}
CLIENT = {
    "name": "Andrés Molina",
    "email": "cliente@demo.co",
    "password": "Cliente123",
    "phone": "3066311418",
}

OTHER_CLIENTS = (
    "Laura Gómez",
    "Santiago Peña",
    "Camila Restrepo",
    "Julián Cárdenas",
    "Mateo Suárez",
    "Valentina Ortiz",
    "Felipe Navarro",
    "Óscar Benavides",
    "Daniela Quintero",
    "Sebastián Mejía",
    "Nicolás Arango",
    "Paula Cifuentes",
    "Ricardo Salcedo",
    "Tomás Echeverri",
    "Manuela Zapata",
    "Hernán Bautista",
    "Iván Castellanos",
    "Gabriel Londoño",
    "Mariana Duque",
    "Esteban Rojas",
    "Cristian Vargas",
    "Sara Montoya",
    "Álvaro Pineda",
)
NOTES = (
    "",
    "",
    "",
    "Prefiere tijera, no máquina.",
    "Alergia a productos con fragancia.",
    "Suele llegar 10 minutos antes.",
)

SERVICES = (
    {
        "name": "Corte clásico",
        "description": "Corte a tijera o máquina, lavado y peinado. "
        "Incluye asesoría según tu tipo de rostro.",
        "image": "classic-cut.png",
        "duration": 45,
        "price": 35000,
    },
    {
        "name": "Corte y barba",
        "description": "Corte completo más perfilado de barba con toalla caliente "
        "y aceite hidratante.",
        "image": "beard-trim.png",
        "duration": 60,
        "price": 52000,
    },
    {
        "name": "Afeitado con navaja",
        "description": "Afeitado tradicional a navaja, con espuma tibia y bálsamo para después.",
        "image": "shave.png",
        "duration": 30,
        "price": 28000,
    },
    {
        "name": "Perfilado de cejas",
        "description": "Limpieza y perfilado con navaja o hilo, respetando la forma natural.",
        "image": "eyebrows.png",
        "duration": 30,
        "price": 15000,
    },
    {
        "name": "Color",
        "description": "Tinte completo o cobertura de canas. "
        "Incluye prueba de sensibilidad y lavado.",
        "image": "color.png",
        "duration": 90,
        "price": 95000,
    },
    {
        "name": "Corte infantil",
        "description": "Para menores de 10 años. Sin afán y con silla especial.",
        "image": "kids-cut.png",
        "duration": 30,
        "price": 25000,
    },
)

FAQ = (
    (
        "¿Cómo agendo una cita?",
        'En Inicio toca "Agendar cita", elige el servicio, el día y una hora libre. '
        "Al confirmar, la cita queda reservada de inmediato.",
    ),
    (
        "¿Puedo cancelar mi cita?",
        'Sí, mientras esté pendiente. Abre la cita desde Inicio y toca "Cancelar cita". '
        "La hora queda libre para otra persona.",
    ),
    (
        "¿Cómo cambio la fecha de mi cita?",
        "Cancela la cita y agenda una nueva, o llámanos y la movemos por ti.",
    ),
    (
        "¿Qué pasa si llego tarde?",
        "Te esperamos 10 minutos. Después de ese tiempo puede que solo alcancemos a hacer "
        "una parte del servicio.",
    ),
    (
        "¿Cuál es el horario de atención?",
        "De lunes a sábado, de 8:00 a. m. a 6:00 p. m. Los domingos no abrimos.",
    ),
    ("¿Cómo pago?", "Pagas en el local al terminar: efectivo, tarjeta o transferencia."),
    ("Si el precio sube, ¿cambia el de mi cita?", "No. Pagas el precio que viste al reservar."),
    (
        "¿Puedo llevar a un niño?",
        'Claro. Elige "Corte infantil", que incluye silla especial para menores de 10 años.',
    ),
)

SPA_SERVICES = (
    {
        "name": "Masaje relajante",
        "description": "Cuerpo completo, con aceites tibios.",
        "duration": 60,
        "price": 110000,
    },
    {
        "name": "Limpieza facial",
        "description": "Limpieza profunda, mascarilla e hidratación.",
        "duration": 60,
        "price": 85000,
    },
    {
        "name": "Manicure",
        "description": "Limado, cutícula y esmalte tradicional.",
        "duration": 45,
        "price": 30000,
    },
    {
        "name": "Pedicure",
        "description": "Exfoliación, hidratación y esmalte tradicional.",
        "duration": 60,
        "price": 42000,
    },
)
SPA_FAQ = (
    (
        "¿Con cuánto tiempo debo llegar?",
        "Diez minutos antes, para que empieces con calma.",
    ),
    ("¿Puedo cancelar mi cita?", "Sí, desde el detalle de la cita, mientras esté pendiente."),
    ("¿Cómo pago?", "En el spa, al terminar: efectivo, tarjeta o transferencia."),
)

BARBERSHOP = Sample(
    # The same one that receives what existed before there were several businesses.
    business={
        "code": "BARBERIA-CENTRAL",
        "name": "Barbería Central",
        "tagline": "Tu corte, a la hora que elijas",
        "mode": "DARK",
        "primary": "#d9202b",
    },
    admin=ADMIN,
    client=CLIENT,
    others=OTHER_CLIENTS,
    services=SERVICES,
    faq=FAQ,
)
SPA = Sample(
    business={
        "code": "SPA-ROSA",
        "name": "Spa Rosa",
        "tagline": "Un rato para ti",
        "mode": "LIGHT",
        "primary": "#db2777",
    },
    admin={**ADMIN, "name": "Marcela Ríos", "email": "admin.spa@demo.co", "phone": "3105550202"},
    client={
        **CLIENT,
        "name": "Lucía Herrera",
        "email": "cliente.spa@demo.co",
        "phone": "3066311419",
    },
    others=("Ana Lozano", "Beatriz Salas", "Carlos Mina", "Diana Prieto", "Elena Vargas"),
    services=SPA_SERVICES,
    faq=SPA_FAQ,
)
SAMPLES = (BARBERSHOP, SPA)

DESCRIPTIONS = ("", "", "", "Degradado bajo.", "Es para un evento.", "Vengo con mi hijo.")
CANCELLATION_REASONS = ("Me salió un viaje", "No alcanzo a llegar", "")
