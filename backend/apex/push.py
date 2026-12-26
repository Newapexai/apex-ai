"""Web Push to installed browsers. Keys are generated on this PC; the only outside party is the browser's own push service."""

import asyncio
import base64
import json
import logging
import re
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import requests
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from pywebpush import WebPushException, webpush

from .clock import now
from .db import Database

log = logging.getLogger("apex.push")
# Only the real push services of Apple, Google, Mozilla and Microsoft can be contacted.
SERVICES = re.compile(r"^(web\.push\.apple\.com|[\w-]+\.push\.apple\.com|fcm\.googleapis\.com|updates\.push\.services\.mozilla\.com|[\w.-]+\.notify\.windows\.com)$")


class PushService:
    def __init__(self, db: Database, data_dir: Path, send=webpush):
        self.db, self._send = db, send
        self._path = data_dir / "vapid.pem"

    def _key(self) -> ec.EllipticCurvePrivateKey:
        if not self._path.exists():
            key = ec.generate_private_key(ec.SECP256R1())
            pem = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
            self._path.touch(mode=0o600)
            self._path.write_bytes(pem)
        return serialization.load_pem_private_key(self._path.read_bytes(), None)

    def public_key(self) -> str:
        raw = self._key().public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    def subscribe(self, subscription: dict[str, Any], device_id: int | None = None) -> None:
        parts = urlsplit(str(subscription.get("endpoint", "")))
        keys = subscription.get("keys") or {}
        if parts.scheme != "https" or parts.port not in (None, 443) or not SERVICES.match(parts.hostname or ""):
            raise ValueError("Unknown push service")
        if not all(isinstance(keys.get(k), str) and len(keys[k]) < 200 for k in ("p256dh", "auth")):
            raise ValueError("The subscription is incomplete")
        clean = {"endpoint": subscription["endpoint"], "keys": {k: keys[k] for k in ("p256dh", "auth")}}
        self.db.execute("INSERT OR REPLACE INTO push_subscriptions VALUES (?,?,?,?)", (clean["endpoint"], json.dumps(clean), now(), device_id))

    def unsubscribe(self, endpoint: str) -> bool:
        return bool(self.db.execute("DELETE FROM push_subscriptions WHERE endpoint=?", (endpoint,)))

    def count(self) -> int:
        return self.db.one("SELECT COUNT(*) n FROM push_subscriptions")["n"]

    def _deliver(self, subscription: dict[str, Any], body: str) -> bool:
        try:
            self._send(subscription_info=subscription, data=body, vapid_private_key=str(self._path), ttl=3600, timeout=10,
                       vapid_claims={"sub": "mailto:push@example.com"})
            return True
        except WebPushException as exc:
            code = exc.response.status_code if exc.response is not None else 0
            if code in (404, 410):
                self.unsubscribe(subscription["endpoint"])
            log.info("push failed with HTTP %s", code)
        except requests.RequestException as exc:
            log.info("push failed: %s", type(exc).__name__)
        return False

    async def send(self, title: str, body: str, link: str = "/") -> int:
        rows = self.db.query("SELECT payload FROM push_subscriptions")
        if not rows:
            return 0
        self._key()
        message = json.dumps({"title": title[:120], "body": body[:300], "link": link if link.startswith("/") else "/"})
        return sum(await asyncio.gather(*(asyncio.to_thread(self._deliver, json.loads(r["payload"]), message) for r in rows)))
