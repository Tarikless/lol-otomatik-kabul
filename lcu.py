"""LoL istemcisinin yerel API'sine (LCU) bağlantı.

İstemci yalnızca 127.0.0.1 üzerinde, kendinden imzalı sertifikayla HTTPS sunar;
şifre her açılışta değişir ve istemcinin komut satırında / lockfile'ında yazar.
"""
from __future__ import annotations

import base64
import json
import os
import ssl
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

CLIENT_PROCESS_NAMES = {"leagueclientux.exe", "leagueclientux"}
LOCKFILE_CANDIDATES = [
    Path(r"C:\Riot Games\League of Legends\lockfile"),
    Path(r"D:\Riot Games\League of Legends\lockfile"),
    Path(r"C:\Program Files\Riot Games\League of Legends\lockfile"),
    Path(r"C:\Program Files (x86)\Riot Games\League of Legends\lockfile"),
]


class LcuError(Exception):
    """İstemciye ulaşılamadı (kapalı, yeniden başlıyor vb.)."""


@dataclass(frozen=True)
class Credentials:
    port: int
    password: str


def _creds(port: str, password: str) -> Credentials | None:
    if not password or not port.isdigit():
        return None
    return Credentials(int(port), password)


def parse_lockfile(text: str) -> Credentials | None:
    """Biçim: ad:pid:port:şifre:protokol"""
    parts = text.strip().split(":")
    if len(parts) != 5:
        return None
    return _creds(parts[2], parts[3])


def parse_cmdline(args: list[str]) -> Credentials | None:
    opts = {}
    for a in args:
        if a.startswith("--") and "=" in a:
            k, v = a[2:].split("=", 1)
            opts[k] = v.strip('"')
    if "app-port" not in opts or "remoting-auth-token" not in opts:
        return None
    return _creds(opts["app-port"], opts["remoting-auth-token"])


def _from_process() -> Credentials | None:
    try:
        import psutil
    except ImportError:
        return None
    for p in psutil.process_iter(["name"]):
        try:
            if (p.info["name"] or "").lower() in CLIENT_PROCESS_NAMES:
                creds = parse_cmdline(p.cmdline())
                if creds:
                    return creds
                exe_dir = Path(p.exe()).parent
                lf = exe_dir / "lockfile"
                if lf.exists():
                    return parse_lockfile(lf.read_text(encoding="utf-8", errors="replace"))
        except (psutil.Error, OSError):
            continue
    return None


def _from_lockfile() -> Credentials | None:
    extra = os.environ.get("LOL_LOCKFILE")
    for path in ([Path(extra)] if extra else []) + LOCKFILE_CANDIDATES:
        try:
            if path.exists():
                creds = parse_lockfile(path.read_text(encoding="utf-8", errors="replace"))
                if creds:
                    return creds
        except OSError:
            continue
    return None


def find_credentials() -> Credentials | None:
    """Çalışan istemciyi bul; yoksa None. Önce süreç, sonra bilinen kurulum yolları."""
    return _from_process() or _from_lockfile()


class LcuClient:
    def __init__(self, creds: Credentials, timeout: float = 2.0, host: str = "127.0.0.1"):
        self.base = f"https://{host}:{creds.port}"
        token = base64.b64encode(f"riot:{creds.password}".encode()).decode()
        self.headers = {"Authorization": f"Basic {token}", "Accept": "application/json"}
        self.timeout = timeout
        # İstemcinin sertifikası kendinden imzalı; bağlantı sadece bu bilgisayarın içinde.
        self.ctx = ssl.create_default_context()
        self.ctx.check_hostname = False
        self.ctx.verify_mode = ssl.CERT_NONE

    def request(self, method: str, path: str, body: object | None = None) -> tuple[int, object | None]:
        headers = dict(self.headers)
        if body is not None:
            data = json.dumps(body).encode()
            headers["Content-Type"] = "application/json"
        else:
            data = b"" if method in ("POST", "PUT", "PATCH") else None
        req = urllib.request.Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=self.ctx) as resp:
                status, body = resp.status, resp.read()
        except urllib.error.HTTPError as e:
            status, body = e.code, e.read()
        except (urllib.error.URLError, OSError) as e:
            raise LcuError(str(e)) from e
        if not body:
            return status, None
        try:
            return status, json.loads(body)
        except ValueError:
            return status, None
