import secrets

from django.conf import settings
from django.contrib.auth import authenticate
from django.db import IntegrityError, transaction
from django.utils import timezone
from psycopg.errors import UniqueViolation

from apps.accounts.models import CLIENT, Role, SessionToken, User
from apps.accounts.selectors import email_in_use, hash_token
from apps.businesses.selectors import find_business
from apps.common.errors import ApiError, ErrorCode
from apps.common.rate_limit import count_attempt, forget_attempts


def open_session(user: User) -> str:
    """Creates a token for one device. It is returned once and stored only as a hash."""
    now = timezone.now()
    user.session_tokens.filter(expires_at__lte=now).delete()
    token = secrets.token_urlsafe(32)
    SessionToken.objects.create(
        user=user,
        token_hash=hash_token(token.encode()),
        created_at=now,
        expires_at=now + settings.SESSION_TOKEN_LIFETIME,
    )
    return token


def close_all_sessions(user: User) -> None:
    user.session_tokens.all().delete()


def count_sign_in(email: str, address: str) -> None:
    """By account and address: nobody can lock another person out from elsewhere."""
    count_attempt("sign-in-address", address, settings.SIGN_IN_MAX_PER_IP)
    count_attempt("sign-in-account", f"{email}|{address}", settings.SIGN_IN_MAX_PER_ACCOUNT)


def forget_sign_in(email: str, address: str) -> None:
    """After entering, earlier mistakes no longer count."""
    forget_attempts("sign-in-account", f"{email}|{address}")


def sign_in(*, email: str, password: str, address: str) -> tuple[User, str]:
    count_sign_in(email, address)
    # It takes the same time whether the account exists or not.
    user = authenticate(username=email, password=password)
    # Without a business there is nothing to see in the app: only in Django Admin.
    if user is None or user.business is None:
        raise ApiError(ErrorCode.INVALID_CREDENTIALS)
    forget_sign_in(email, address)
    return user, open_session(user)


def sign_up(
    *, name: str, email: str, phone: str, password: str, business_code: str, address: str
) -> tuple[User, str]:
    """Always creates a client, in the business of the code."""
    count_attempt("sign-up-address", address, settings.SIGN_UP_MAX_PER_IP)
    business = find_business(business_code)
    if email_in_use(email):
        raise ApiError(ErrorCode.EMAIL_IN_USE)
    try:
        with transaction.atomic():
            user = User.objects.create_user(
                email, password, name=name, phone=phone, business=business
            )
            user.roles.add(Role.objects.get(code=CLIENT))
            return user, open_session(user)
    except IntegrityError as error:
        # Another sign up with the same email finished between the check and here.
        if isinstance(error.__cause__, UniqueViolation):
            raise ApiError(ErrorCode.EMAIL_IN_USE) from error
        raise


def update_account(user: User, **data) -> User:
    """The email identifies the account and is not changed here."""
    for field, value in data.items():
        setattr(user, field, value)
    user.save(update_fields=list(data))
    return user
