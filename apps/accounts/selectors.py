import hashlib

from django.db.models import Count, Max, Q, QuerySet
from django.db.models.functions import Collate
from django.utils import timezone

from apps.accounts.models import CLIENT, SessionToken, User
from apps.common.errors import ApiError, ErrorCode
from apps.common.ids import parse_id

SPANISH = "es-x-icu"


def hash_token(token: bytes) -> str:
    """The token is random and long, so a plain fast hash is enough."""
    return hashlib.sha256(token).hexdigest()


def find_session(token: bytes) -> SessionToken | None:
    """The session of a token, if it is still open and its account is active."""
    return (
        SessionToken.objects.select_related("user")
        .filter(token_hash=hash_token(token), expires_at__gt=timezone.now(), user__is_active=True)
        .first()
    )


def email_in_use(email: str) -> bool:
    return User.objects.filter(email=email).exists()


def _clients() -> QuerySet[User]:
    return User.objects.filter(roles__code=CLIENT)


def list_clients(search: str = "") -> QuerySet[User]:
    """By name. Every word must appear, ignoring accents and case."""
    clients = _clients()
    for word in search.split():
        clients = clients.filter(
            Q(name__unaccent__icontains=word)
            | Q(email__unaccent__icontains=word)
            | Q(phone__contains=word)
        )
    return clients.order_by(Collate("name", SPANISH), "id")


def get_client(client_id: str) -> User:
    """With its visits. Any other account is NOT_FOUND."""
    # An appointment can be completed early: it is a visit once its time comes.
    visits = Q(appointments__status="COMPLETED", appointments__start__lte=timezone.now())
    client = (
        _clients()
        .filter(id=parse_id(client_id))
        .annotate(
            total_visits=Count("appointments", filter=visits),
            last_visit=Max("appointments__start", filter=visits),
        )
        .first()
    )
    if client is None:
        raise ApiError(ErrorCode.NOT_FOUND)
    return client
