"""Access control. The app serves its owner on this PC, plus devices the owner has paired."""

import hashlib
import ipaddress
import secrets
import socket
from typing import Any
from urllib.parse import urlsplit

from starlette.datastructures import Headers, MutableHeaders
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from .clock import now
from .config import Settings
from .db import Database

COOKIE = "apex_session"
SESSION_DAYS = 90
CODE_SECONDS = 600  # enough to install the certificate on the phone first
MAX_TRIES = 5
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"  # no characters that look alike
PUBLIC = {"/api/access/me", "/api/access/pair", "/api/health"}
CSP = ("default-src 'self'; img-src 'self' https: data:; style-src 'self' 'unsafe-inline'; font-src 'self'; connect-src 'self'; "
       "script-src 'self'; worker-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'")


HOME_NETWORKS = [ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16", "169.254.0.0/16", "100.64.0.0/10")]


def lan_addresses(chosen: str = "") -> list[str]:
    """This PC's addresses in home networks, the one that leads to the router first."""
    if chosen:
        return [a.strip() for a in chosen.split(",") if a.strip()]
    found: dict[str, None] = {}
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 9))  # chooses the outgoing interface; UDP connect sends nothing
            found[s.getsockname()[0]] = None
    except OSError:
        pass
    try:
        found.update(dict.fromkeys(i[4][0] for i in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET)))
    except OSError:
        pass
    return [a for a in found if any(ipaddress.ip_address(a) in n for n in HOME_NETWORKS)]


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


class Access:
    def __init__(self, settings: Settings, db: Database):
        self.settings, self.db = settings, db
        self._code: tuple[str, float] | None = None
        self._tries: list[float] = []
        name = socket.gethostname().lower()
        self.local_hosts = {"localhost", "127.0.0.1", "::1"}
        self.hosts = self.local_hosts | set(settings.extra_hosts)
        if settings.lan:
            self.hosts |= {name, f"{name}.local", *lan_addresses(settings.lan_address)}

    # --- pairing ----------------------------------------------------------------------------------------
    def new_code(self) -> dict[str, Any]:
        code = "".join(secrets.choice(ALPHABET) for _ in range(8))
        self._code, self._tries = (_hash(code), now() + CODE_SECONDS), []
        return {"code": f"{code[:4]}-{code[4:]}", "expires_at": self._code[1]}

    def pair(self, code: str, name: str) -> str:
        """Exchange a valid code for a session token. A code works once, for ten minutes, with five tries in total."""
        cleaned = "".join(c for c in code.upper() if c.isalnum())
        if not self._code or now() > self._code[1]:
            self._code = None
            raise PermissionError("There is no active code. Create one on the PC under Settings › Devices.")
        self._tries.append(now())
        if len(self._tries) > MAX_TRIES:
            self._code = None
            raise PermissionError("Too many wrong codes. Create a new one on the PC.")
        if not secrets.compare_digest(_hash(cleaned), self._code[0]):
            raise PermissionError("Wrong code")
        self._code = None
        token = secrets.token_urlsafe(32)
        self.db.execute("INSERT INTO devices (name, token_hash, created_at, last_seen_at, expires_at) VALUES (?,?,?,?,?)",
                        (name.strip()[:60] or "Device", _hash(token), now(), now(), now() + SESSION_DAYS * 86400))
        return token

    def device(self, token: str | None) -> dict[str, Any] | None:
        if not token:
            return None
        row = self.db.one("SELECT * FROM devices WHERE token_hash=? AND expires_at>?", (_hash(token), now()))
        if row and now() - row["last_seen_at"] > 60:
            self.db.execute("UPDATE devices SET last_seen_at=? WHERE id=?", (now(), row["id"]))
        return row

    def devices(self) -> list[dict[str, Any]]:
        return self.db.query("SELECT id, name, created_at, last_seen_at, expires_at FROM devices ORDER BY last_seen_at DESC")

    def revoke(self, device_id: int) -> bool:
        self.db.execute("DELETE FROM push_subscriptions WHERE device_id=?", (device_id,))
        return bool(self.db.execute("DELETE FROM devices WHERE id=?", (device_id,)))

    # --- requests ---------------------------------------------------------------------------------------
    def host_allowed(self, host_header: str) -> str | None:
        host = (urlsplit(f"//{host_header}").hostname or "").lower()
        return host if host in self.hosts else None

    def is_local(self, scope: Scope, headers: Headers, host: str) -> bool:
        """The browser on this PC. A reverse proxy also connects from loopback, but it adds headers or uses another host name."""
        client = (scope.get("client") or ("", 0))[0]
        proxied = any(h in headers for h in ("x-forwarded-for", "forwarded", "x-forwarded-host", "x-real-ip", "tailscale-user-login"))
        return client in ("127.0.0.1", "::1", "testclient") and not proxied and host in self.local_hosts


class AccessMiddleware:
    def __init__(self, app: ASGIApp, access: Access):
        self.app, self.access = app, access

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            if scope["type"] == "websocket":
                await send({"type": "websocket.close", "code": 1008})
                return
            await self.app(scope, receive, send)
            return
        headers, path = Headers(scope=scope), scope["path"]
        secure = scope.get("scheme") == "https" or headers.get("x-forwarded-proto") == "https"

        async def harden(message):
            if message["type"] == "http.response.start":
                h = MutableHeaders(scope=message)
                h["Content-Security-Policy"] = CSP
                h["X-Content-Type-Options"] = "nosniff"
                h["Referrer-Policy"] = "no-referrer"
                h["Cross-Origin-Opener-Policy"] = "same-origin"
                h["Cross-Origin-Resource-Policy"] = "same-origin"
                h["Permissions-Policy"] = "camera=(), microphone=(), geolocation=(), payment=()"
                if path.startswith("/api/"):
                    h.setdefault("Cache-Control", "no-store")
            await send(message)

        async def refuse(code: int, text: str) -> None:
            await JSONResponse({"error": text}, code)(scope, receive, harden)

        host = self.access.host_allowed(headers.get("host", ""))
        if not host:
            # Stops DNS rebinding: a foreign site that points its own name at this PC.
            return await refuse(421, "This host name is not allowed. Add it to APEX_ALLOWED_HOSTS in .env.")
        if scope["method"] not in ("GET", "HEAD", "OPTIONS"):
            origin = headers.get("origin")
            same = origin and urlsplit(origin).netloc.lower() == headers["host"].lower()
            if (origin and not same) or headers.get("sec-fetch-site") in ("cross-site", "same-site"):
                return await refuse(403, "Requests from other websites are refused")
            if int(headers.get("content-length") or 0) > 1_000_000:
                return await refuse(413, "The request is too large")
        local = self.access.is_local(scope, headers, host)
        cookie = next((c.split("=", 1)[1] for c in headers.get("cookie", "").split("; ") if c.startswith(f"{COOKIE}=")), None)
        device = None if local else self.access.device(cookie)
        scope.setdefault("state", {}).update(local=local, device=device, secure=secure)
        if path.startswith("/api/") and path not in PUBLIC and not local and not device:
            return await refuse(401, "This device is not paired")
        await self.app(scope, receive, harden)
