"""The server as it runs: the real Gunicorn, with the real Nginx settings in front."""

import http.client
import json
import os
import re
import socket
import subprocess
import threading
import time
from contextlib import ExitStack
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
NGINX = ROOT / "docker" / "nginx"
PICTURE = f"{'a' * 32}.jpg"
THREADS = 4
SLOW_CLIENTS = 3 * THREADS


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def start(command: list[str], port: int, **options) -> subprocess.Popen:
    process = subprocess.Popen(command, cwd=ROOT, **options)  # noqa: S603
    deadline = time.monotonic() + 20
    while time.monotonic() < deadline and process.poll() is None:
        with socket.socket() as probe:
            if probe.connect_ex(("127.0.0.1", port)) == 0:
                return process
        time.sleep(0.05)
    process.kill()
    raise AssertionError(f"{command[0]} did not start")


def stop(process: subprocess.Popen) -> None:
    process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait()


@pytest.fixture(scope="module")
def cleanup():
    with ExitStack() as stack:
        yield stack


@pytest.fixture(scope="module")
def access_log(tmp_path_factory) -> Path:
    return tmp_path_factory.mktemp("logs") / "access.log"


@pytest.fixture(scope="module")
def gunicorn(cleanup, tmp_path_factory, access_log) -> int:
    """One process with four threads: a few slow clients would be enough to stop it."""
    media = tmp_path_factory.mktemp("media")
    (media / "images").mkdir()
    (media / "images" / PICTURE).write_bytes(os.urandom(4_000_000))
    port = free_port()
    process = start(
        ["gunicorn", "config.wsgi:application", "--bind", f"127.0.0.1:{port}"],
        port,
        env={
            **os.environ,
            "WEB_CONCURRENCY": "1",
            "WEB_THREADS": str(THREADS),
            "MEDIA_ROOT": str(media),
            "GUNICORN_CMD_ARGS": f"--access-logfile {access_log}",
        },
    )
    cleanup.callback(stop, process)
    return port


@pytest.fixture(scope="module")
def start_nginx(cleanup, tmp_path_factory):
    """Nginx with the settings of the project, in front of the given port."""

    def run(api: int, extra: str | None = None, **changes: str) -> int:
        folder, port = tmp_path_factory.mktemp("nginx"), free_port()
        (folder / "extra").mkdir()
        if extra:
            (folder / "extra" / extra).write_text((NGINX / extra).read_text())
        settings = (NGINX / "nginx.conf").read_text()
        replacements = {
            "/tmp/": f"{folder}/",  # noqa: S108
            "/etc/nginx/extra/": f"{folder}/extra/",
            "listen 8000;": f"listen 127.0.0.1:{port};",
            "api:8000;": f"127.0.0.1:{api};",
            **changes,
        }
        for current, new in replacements.items():
            assert current in settings
            settings = settings.replace(current, new)
        (folder / "nginx.conf").write_text(settings)
        # Root only here, where the temporary folders of pytest are private.
        options = ["-g", "daemon off; user root;"]
        process = start(["nginx", "-c", str(folder / "nginx.conf"), *options], port)
        cleanup.callback(stop, process)
        return port

    return run


@pytest.fixture(scope="module")
def server(start_nginx, gunicorn) -> int:
    return start_nginx(gunicorn)


@pytest.fixture(scope="module")
def echo(cleanup) -> int:
    """Stands in for the API to see exactly what Nginx passes on."""

    class Echo(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path == "/hang":
                time.sleep(3)
            length = int(self.headers.get("Content-Length") or 0)
            seen = {"path": self.path, "body": self.rfile.read(length).decode()}
            answer = json.dumps({**seen, "headers": dict(self.headers)}).encode()
            self.send_response(200)
            self.send_header("Content-Length", str(len(answer)))
            self.end_headers()
            self.wfile.write(answer)

        do_POST = do_GET

        def log_message(self, *args):
            pass

    upstream = ThreadingHTTPServer(("127.0.0.1", 0), Echo)
    threading.Thread(target=upstream.serve_forever, daemon=True).start()
    cleanup.callback(upstream.server_close)
    cleanup.callback(upstream.shutdown)
    return upstream.server_port


def request(port: int, method: str, path: str, body=None, headers=None, **options):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request(method, path, body, headers or {}, **options)
        response = connection.getresponse()
        return response.status, json.loads(response.read())
    finally:
        connection.close()


def raw(port: int, data: bytes) -> tuple[int, dict]:
    with socket.create_connection(("127.0.0.1", port), timeout=5) as connection:
        connection.sendall(data)
        response = http.client.HTTPResponse(connection)
        response.begin()
        return response.status, json.loads(response.read())


def assert_failure(answer: tuple[int, dict], status: int, code: str) -> None:
    assert answer[0] == status
    assert set(answer[1]) == {"error"}
    assert set(answer[1]["error"]) == {"code", "message"}
    assert answer[1]["error"]["code"] == code


class TestLog:
    """A path with an encoded line break cannot pass for another request."""

    ENDING = "%0AGET%20/v1/clients%20200%2012B%203ms%0D%1B%5B31m%C3%B1%F0%9F%98%80"

    def written(self, log: Path) -> list[str]:
        """The line is written after answering."""
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            text = log.read_text() if log.exists() else ""
            if "forged" in text and text.endswith("\n"):
                lines = text.split("\n")
                return lines[next(i for i, line in enumerate(lines) if "forged" in line) : -1]
            time.sleep(0.05)
        raise AssertionError("nothing was written")

    def test_of_gunicorn(self, gunicorn, access_log):
        path = f"/v1/forged{self.ENDING}"
        assert request(gunicorn, "GET", f"{path}?search=secret")[0] == 404
        lines = self.written(access_log)
        assert len(lines) == 1
        assert re.fullmatch(rf"GET {re.escape(path)} 404 \d+B \d+ms", lines[0])

    def test_of_nginx(self, start_nginx, tmp_path):
        log = tmp_path / "access.log"
        port = start_nginx(free_port(), **{"/dev/stdout": str(log)})
        # It only writes the path of what the client leaves half sent.
        with socket.create_connection(("127.0.0.1", port), timeout=5) as client:
            client.sendall(
                f"POST /v1/forged{self.ENDING} HTTP/1.1\r\nHost: x\r\n".encode()
                + b"Content-Length: 500\r\n\r\n{"
            )
        lines = self.written(log)
        assert len(lines) == 1
        assert lines[0].isprintable()


class TestSlowClients:
    @pytest.mark.parametrize(
        "sent",
        [
            pytest.param(b"", id="nothing sent"),
            pytest.param(b"GET /health HTTP/1.1\r\nHost: loc", id="headers never finish"),
            pytest.param(
                b"POST /v1/auth/sign-in HTTP/1.1\r\nHost: localhost\r\n"
                b"Content-Type: application/json\r\nContent-Length: 500\r\n\r\n{",
                id="body never finishes",
            ),
            pytest.param(
                b"POST /v1/images HTTP/1.1\r\nHost: localhost\r\n"
                b"Content-Type: multipart/form-data; boundary=x\r\n"
                b"Content-Length: 3000000\r\n\r\n" + b"a" * 200_000,
                id="photo on a slow network",
            ),
            pytest.param(
                f"GET /media/images/{PICTURE} HTTP/1.1\r\nHost: localhost\r\n\r\n".encode() * 5,
                id="answers never read",
            ),
        ],
    )
    def test_do_not_stop_the_others(self, server, sent):
        with ExitStack() as held:
            for _ in range(SLOW_CLIENTS):
                client = held.enter_context(socket.socket())
                client.setsockopt(socket.SOL_SOCKET, socket.SO_RCVBUF, 4096)
                client.connect(("127.0.0.1", server))
                client.sendall(sent)
            time.sleep(0.5)
            for _ in range(3):
                assert request(server, "GET", "/health") == (200, {"status": "ok"})


@pytest.mark.parametrize(
    ("path", "content_type", "status"),
    [
        ("/v1/unknown", "application/json", 404),
        ("/v1/images", "multipart/form-data", 401),
    ],
)
def test_a_body_rejected_without_reading_it_leaves_the_connection_usable(
    gunicorn, path, content_type, status
):
    connection = http.client.HTTPConnection("127.0.0.1", gunicorn, timeout=5)
    connection.connect()
    connection.auto_open = 0  # A silent reconnection would hide the failure.
    for _ in range(3):
        connection.request("POST", path, b"a" * 300_000, {"Content-Type": content_type})
        response = connection.getresponse()
        response.read()
        assert response.status == status
    connection.request("GET", "/health")
    assert connection.getresponse().status == 200
    connection.close()


class TestNginx:
    def test_the_address_of_the_client_cannot_be_forged(self, start_nginx, echo):
        port = start_nginx(echo)
        headers = {"X-Forwarded-For": "1.1.1.1", "Host": "192.168.1.10:8000"}
        seen = request(port, "GET", "/v1/faq?x=%C3%B1", headers=headers)[1]
        assert seen["headers"]["X-Forwarded-For"] == "127.0.0.1"
        assert seen["headers"]["X-Forwarded-Proto"] == "http"
        assert seen["headers"]["Host"] == "192.168.1.10:8000"
        assert seen["path"] == "/v1/faq?x=%C3%B1"

    def test_behind_the_https_proxy_it_keeps_the_address_that_one_saw(self, start_nginx, echo):
        port = start_nginx(echo, extra="behind-https.conf")
        headers = {"X-Forwarded-For": "200.1.2.3", "X-Forwarded-Proto": "https"}
        seen = request(port, "GET", "/v1/faq", headers=headers)[1]
        assert seen["headers"]["X-Forwarded-For"] == "200.1.2.3"
        assert seen["headers"]["X-Forwarded-Proto"] == "https"

    def test_a_body_sent_in_pieces_arrives_whole(self, start_nginx, echo):
        port = start_nginx(echo)
        pieces = iter([b"one ", b"two"])
        seen = request(port, "POST", "/v1/x", pieces, encode_chunked=True)[1]
        assert seen["body"] == "one two"

    @pytest.mark.parametrize(
        "data",
        [
            pytest.param(b"GET /" + b"a" * 40_000 + b" HTTP/1.1\r\nHost: x\r\n\r\n", id="address"),
            pytest.param(
                b"GET / HTTP/1.1\r\nHost: x\r\nAuthorization: " + b"a" * 40_000 + b"\r\n\r\n",
                id="header",
            ),
            pytest.param(b"GET / HTTP/1.1\r\nHost: x\r\nContent-Length: abc\r\n\r\n", id="length"),
            pytest.param(b"nonsense\r\n\r\n", id="nonsense"),
            pytest.param(
                b"POST /v1/images HTTP/1.1\r\nHost: x\r\nContent-Length: 99000000\r\n\r\n",
                id="size",
            ),
        ],
    )
    def test_what_it_rejects_has_the_shape_of_the_contract(self, server, data):
        assert_failure(raw(server, data), 422, "VALIDATION")

    def test_its_own_pages_are_not_routes(self, server):
        assert_failure(request(server, "GET", "/_nginx/invalid"), 404, "NOT_FOUND")

    def test_an_api_that_is_off_is_an_unexpected_error(self, start_nginx):
        port = start_nginx(free_port())
        assert_failure(request(port, "GET", "/v1/faq"), 500, "UNKNOWN")

    def test_an_api_that_does_not_answer_is_an_unexpected_error(self, start_nginx, echo):
        limit = re.search(r"proxy_read_timeout (\d+)s;", (NGINX / "nginx.conf").read_text())
        assert int(limit[1]) < 15  # What the app waits.
        port = start_nginx(echo, **{limit[0]: "proxy_read_timeout 1s;"})
        assert_failure(request(port, "GET", "/hang"), 500, "UNKNOWN")
