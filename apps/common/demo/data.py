"""Sample people, services and questions. In Spanish, because people read them."""

ADMIN = {
    "name": "Carolina Duarte",
    "email": "admin@demo.co",
    "password": "Admin123",
    "phone": "3105550101",
}
DEMO_CLIENT = {
    "name": "Andrés Molina",
    "email": "cliente@demo.co",
    "password": "Cliente123",
    "phone": "3066311418",
}

# They share the password of the demo client.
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

DESCRIPTIONS = ("", "", "", "Degradado bajo.", "Es para un evento.", "Vengo con mi hijo.")
CANCELLATION_REASONS = ("Me salió un viaje", "No alcanzo a llegar", "")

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
