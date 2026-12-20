import base64
import http.server
import json
import shutil
import ssl
import subprocess
import threading

import pytest

from lcu import Credentials, LcuClient, LcuError, parse_cmdline, parse_lockfile


def test_parse_lockfile_ok():
    assert parse_lockfile("LeagueClient:1234:51234:s3cr3t:https") == Credentials(51234, "s3cr3t")


@pytest.mark.parametrize("text", ["", "a:b", "LeagueClient:1:notaport:pw:https", "LeagueClient:1:5000::https"])
def test_parse_lockfile_bad(text):
    assert parse_lockfile(text) is None


def test_parse_cmdline_ok():
    args = ["LeagueClientUx.exe", "--riotclient-app-port=1", "--app-port=60000", "--remoting-auth-token=tok-en"]
    assert parse_cmdline(args) == Credentials(60000, "tok-en")


def test_parse_cmdline_missing():
    assert parse_cmdline(["LeagueClientUx.exe", "--app-port=60000"]) is None
    assert parse_cmdline(["LeagueClientUx.exe", "--app-port=x", "--remoting-auth-token=t"]) is None


BODIES = []


@pytest.fixture
def fake_lcu(tmp_path):
    if not shutil.which("openssl"):
        pytest.skip("openssl yok")
    cert, key = tmp_path / "c.pem", tmp_path / "k.pem"
    subprocess.run(
        ["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-keyout", str(key),
         "-out", str(cert), "-days", "1", "-subj", "/CN=127.0.0.1"],
        check=True, capture_output=True,
    )
    seen = []
    bodies = BODIES
    bodies.clear()

    class H(http.server.BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _reply(self):
            n = int(self.headers.get("Content-Length") or 0)
            self.last_body = self.rfile.read(n) if n else b""
            seen.append((self.command, self.path, self.headers.get("Authorization")))
            bodies.append((self.last_body, self.headers.get("Content-Type")))
            if self.path == "/empty":
                self.send_response(204)
                self.end_headers()
                return
            body = json.dumps("ReadyCheck").encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        do_GET = do_POST = do_PATCH = do_DELETE = _reply

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    ctx.load_cert_chain(cert, key)
    srv.socket = ctx.wrap_socket(srv.socket, server_side=True)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield srv.server_address[1], seen
    srv.shutdown()


def test_client_get_json_and_auth(fake_lcu):
    port, seen = fake_lcu
    status, data = LcuClient(Credentials(port, "pw")).request("GET", "/lol-gameflow/v1/gameflow-phase")
    assert (status, data) == (200, "ReadyCheck")
    expected = "Basic " + base64.b64encode(b"riot:pw").decode()
    assert seen[0] == ("GET", "/lol-gameflow/v1/gameflow-phase", expected)


def test_client_post_empty_body(fake_lcu):
    port, seen = fake_lcu
    status, data = LcuClient(Credentials(port, "pw")).request("POST", "/empty")
    assert (status, data) == (204, None)
    assert seen[0][0] == "POST"


def test_client_connection_refused_raises():
    with pytest.raises(LcuError):
        LcuClient(Credentials(1, "pw"), timeout=0.5).request("GET", "/x")


def test_client_sends_json_body(fake_lcu):
    port, seen = fake_lcu
    LcuClient(Credentials(port, "pw")).request("PATCH", "/lol-champ-select/v1/session/actions/3", {"championId": 86})
    assert seen[0][:2] == ("PATCH", "/lol-champ-select/v1/session/actions/3")
    body, ctype = BODIES[0]
    assert json.loads(body) == {"championId": 86}
    assert ctype == "application/json"
