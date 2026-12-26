"""The closed list of errors the app understands (docs/API_CONTRACT.md of the app)."""

from enum import StrEnum


class ErrorCode(StrEnum):
    UNAUTHENTICATED = "UNAUTHENTICATED"
    INVALID_CREDENTIALS = "INVALID_CREDENTIALS"
    FORBIDDEN = "FORBIDDEN"
    NOT_FOUND = "NOT_FOUND"
    EMAIL_IN_USE = "EMAIL_IN_USE"
    SCHEDULE_CONFLICT = "SCHEDULE_CONFLICT"
    APPOINTMENT_NOT_PENDING = "APPOINTMENT_NOT_PENDING"
    SERVICE_INACTIVE = "SERVICE_INACTIVE"
    VALIDATION = "VALIDATION"
    PAST_DATE = "PAST_DATE"
    TOO_FAR_AHEAD = "TOO_FAR_AHEAD"
    OUTSIDE_BUSINESS_HOURS = "OUTSIDE_BUSINESS_HOURS"
    RATE_LIMITED = "RATE_LIMITED"
    UNKNOWN = "UNKNOWN"


# HTTP status and default message. The app shows its own text for each code: the
# message is only for whoever is programming.
DEFINITIONS: dict[ErrorCode, tuple[int, str]] = {
    ErrorCode.UNAUTHENTICATED: (401, "Falta el token, venció o se cerró la sesión."),
    ErrorCode.INVALID_CREDENTIALS: (401, "Correo o contraseña incorrectos."),
    ErrorCode.FORBIDDEN: (403, "La cuenta no tiene el permiso."),
    ErrorCode.NOT_FOUND: (404, "No existe."),
    ErrorCode.EMAIL_IN_USE: (409, "Ya hay una cuenta con ese correo."),
    ErrorCode.SCHEDULE_CONFLICT: (409, "Se cruza con otra cita."),
    ErrorCode.APPOINTMENT_NOT_PENDING: (409, "La cita ya está completada o cancelada."),
    ErrorCode.SERVICE_INACTIVE: (409, "El servicio no se puede reservar."),
    ErrorCode.VALIDATION: (422, "Un dato falta o tiene mal formato."),
    ErrorCode.PAST_DATE: (422, "La hora ya pasó."),
    ErrorCode.TOO_FAR_AHEAD: (422, "Todavía no se puede agendar ese día."),
    ErrorCode.OUTSIDE_BUSINESS_HOURS: (422, "No cabe en el horario de atención."),
    ErrorCode.RATE_LIMITED: (429, "Demasiados intentos. Espera unos minutos."),
    ErrorCode.UNKNOWN: (500, "Error inesperado."),
}


class ApiError(Exception):
    """A failure with a code of the contract. Business rules raise it."""

    def __init__(self, code: ErrorCode, message: str = "", *, headers: dict | None = None):
        self.code = code
        self.status, default = DEFINITIONS[code]
        self.message = message or default
        self.headers = headers or {}
        super().__init__(f"{code}: {self.message}")

    @property
    def body(self) -> dict:
        return {"error": {"code": self.code.value, "message": self.message}}
