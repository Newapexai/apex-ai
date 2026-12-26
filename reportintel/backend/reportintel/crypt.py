import hashlib
import hmac
import os
from base64 import b64decode, b64encode

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF


def derive(secret: str, purpose: str) -> bytes:
    return HKDF(algorithm=hashes.SHA256(), length=32, salt=b"reportintel", info=purpose.encode()).derive(secret.encode())


def seal(secret: str, plain: bytes, context: str) -> str:
    """AES-256-GCM. The context is authenticated, so a value cannot be moved to another row."""
    nonce = os.urandom(12)
    return b64encode(nonce + AESGCM(derive(secret, "seal")).encrypt(nonce, plain, context.encode())).decode()


def unseal(secret: str, sealed: str, context: str) -> bytes:
    raw = b64decode(sealed)
    return AESGCM(derive(secret, "seal")).decrypt(raw[:12], raw[12:], context.encode())


def sha256(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def keyed_hash(secret: str, text: str) -> str:
    return hmac.new(secret.encode(), text.encode(), hashlib.sha256).hexdigest()
