"""
Django's PostgreSQL backend, with a limit on how long an answer is awaited.

PostgreSQL stops a slow query by itself (statement_timeout), but one that is frozen or
unreachable stops nothing: without a limit on this side, the request would wait forever
and keep its thread.
"""

import psycopg
from django.conf import settings
from django.db.backends.postgresql import base
from django.db.backends.postgresql.psycopg_any import IsolationLevel

# Checking an open connection before reusing it. If it fails, there must be time to open
# another one while the app is still waiting.
CHECK_SECONDS = 3


class LimitedConnection(psycopg.Connection):
    limit: float | None = None

    def wait(self, gen, interval=0.1, timeout=None):
        """Every exchange with the server goes through here: queries, commits, rollbacks."""
        try:
            return super().wait(gen, interval, self.limit if timeout is None else timeout)
        except psycopg.errors._WaitTimeout as error:
            # Its answer could still arrive and be taken for the one of another query.
            self.pgconn.finish()
            raise psycopg.OperationalError("The database did not answer in time.") from error


class DatabaseWrapper(base.DatabaseWrapper):
    def get_new_connection(self, conn_params):
        # What Django does without a pool nor an isolation level of its own, which this
        # project does not use. It offers no way to choose the class.
        self.isolation_level = IsolationLevel.READ_COMMITTED
        connection = LimitedConnection.connect(**conn_params)
        connection.limit = settings.DATABASE_ANSWER_SECONDS
        return connection

    def is_usable(self):
        if self.connection is None:
            return False
        usual, self.connection.limit = self.connection.limit, CHECK_SECONDS
        try:
            return super().is_usable()
        finally:
            self.connection.limit = usual
