"""A database that stops answering does not keep a request waiting forever."""

import select
import socket
import threading
import time

import pytest
from django.db import OperationalError, connection


class Relay:
    """Passes everything between Django and PostgreSQL until it is frozen: from then on the
    connection stays open and nothing answers, like a database whose machine stalls."""

    def __init__(self, host: str, port: int):
        self.target = (host, port)
        self.frozen = False
        self.sockets = [socket.create_server(("127.0.0.1", 0))]
        self.port = self.sockets[0].getsockname()[1]
        threading.Thread(target=self.accept, daemon=True).start()

    def accept(self):
        while True:
            try:
                client, _ = self.sockets[0].accept()
            except OSError:
                return
            server = socket.create_connection(self.target)
            self.sockets += [client, server]
            threading.Thread(target=self.pass_on, args=(client, server), daemon=True).start()

    def pass_on(self, client, server):
        other = {client: server, server: client}
        while True:
            try:
                for ready in select.select([client, server], [], [])[0]:
                    data = ready.recv(65536)
                    if self.frozen:
                        return
                    if not data:
                        client.close()
                        server.close()
                        return
                    other[ready].sendall(data)
            except OSError, ValueError:
                return

    def close(self):
        for item in self.sockets:
            item.close()


@pytest.fixture
def relay(transactional_db):
    settings = connection.settings_dict
    relay = Relay(settings["HOST"], int(settings["PORT"]))
    yield relay
    relay.close()


@pytest.fixture
def database(relay, settings):
    settings.DATABASE_ANSWER_SECONDS = 0.5
    database = connection.copy()
    database.settings_dict.update(HOST="127.0.0.1", PORT=str(relay.port))
    yield database
    database.close()


def ask(database) -> int:
    with database.cursor() as cursor:
        cursor.execute("SELECT 1")
        return cursor.fetchone()[0]


def test_a_query_without_an_answer_is_abandoned(database, relay):
    assert ask(database) == 1
    relay.frozen = True
    started = time.monotonic()
    with pytest.raises(OperationalError):
        ask(database)
    assert time.monotonic() - started < 2


def test_saving_without_an_answer_is_abandoned(database, relay):
    database.set_autocommit(False)
    assert ask(database) == 1
    relay.frozen = True
    started = time.monotonic()
    with pytest.raises(OperationalError):
        database.commit()
    assert time.monotonic() - started < 2


def test_the_next_request_opens_another_connection(database, relay):
    ask(database)
    relay.frozen = True
    with pytest.raises(OperationalError):
        ask(database)
    relay.frozen = False
    database.close_if_unusable_or_obsolete()  # What Django does between requests.
    assert ask(database) == 1


def test_checking_a_connection_before_reusing_it_has_a_shorter_limit(
    database, relay, settings, monkeypatch
):
    settings.DATABASE_ANSWER_SECONDS = 60
    ask(database)
    monkeypatch.setattr("apps.common.postgres.base.CHECK_SECONDS", 0.5)
    relay.frozen = True
    started = time.monotonic()
    assert database.is_usable() is False
    assert time.monotonic() - started < 2


def test_the_limits_fit_in_the_time_the_app_waits(settings):
    from apps.common.postgres.base import CHECK_SECONDS

    # PostgreSQL stops a slow query first, because its answer explains the reason.
    assert settings.STATEMENT_TIMEOUT_MS / 1000 < settings.DATABASE_ANSWER_SECONDS < 15
    # A connection that fails its check is replaced by a new one.
    connecting = settings.DATABASES["default"]["OPTIONS"]["connect_timeout"]
    assert CHECK_SECONDS + connecting < 15


def test_migrations_have_no_limit():
    """The entrypoint removes the one of PostgreSQL, and this one goes with it."""
    from config.settings import answer_seconds

    assert answer_seconds(0) is None
    assert answer_seconds(12_000) == 13
