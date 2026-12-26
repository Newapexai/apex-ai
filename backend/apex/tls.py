"""A private certificate authority for the home network.

An iPhone only runs an installed web app with offline use and notifications over HTTPS that it trusts. Public
certificates need a public host name, so this PC signs its own. The authority is limited to private addresses and
to this PC's name: even if its key were stolen, it could not be used to imitate a public website.
"""

import ipaddress
import os
import socket
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

from .clock import now
from .security import HOME_NETWORKS, lan_addresses

PRIVATE = [*HOME_NETWORKS, ipaddress.ip_network("127.0.0.0/8")]
SERVER_DAYS, RENEW_DAYS = 800, 30  # Apple accepts at most 825 days


@dataclass
class Bundle:
    cert: Path
    key: Path
    ca: Path
    fingerprint: str
    covers: list[str]
    renewed: bool


def host_names() -> list[str]:
    name = socket.gethostname().lower()
    return ["localhost", name] if name.endswith(".local") else ["localhost", name, f"{name}.local"]


def fingerprint(cert: x509.Certificate) -> str:
    return cert.fingerprint(hashes.SHA256()).hex(":").upper()


def _write_secret(path: Path, key: ec.EllipticCurvePrivateKey) -> None:
    data = key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption())
    path.unlink(missing_ok=True)
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "wb") as f:
        f.write(data)


def _pem(path: Path, cert: x509.Certificate) -> None:
    path.write_bytes(cert.public_bytes(serialization.Encoding.PEM))


def _builder(subject: x509.Name, issuer: x509.Name, key: ec.EllipticCurvePublicKey, days: int) -> x509.CertificateBuilder:
    moment = datetime.fromtimestamp(now(), UTC)
    return (x509.CertificateBuilder().subject_name(subject).issuer_name(issuer).public_key(key).serial_number(x509.random_serial_number())
            .not_valid_before(moment - timedelta(days=1)).not_valid_after(moment + timedelta(days=days)))


def _authority(folder: Path, names: list[str]) -> tuple[x509.Certificate, ec.EllipticCurvePrivateKey, bool]:
    cert_path, key_path = folder / "apex-ca.crt", folder / "apex-ca.key"
    if cert_path.exists() and key_path.exists():
        cert = x509.load_pem_x509_certificate(cert_path.read_bytes())
        key = serialization.load_pem_private_key(key_path.read_bytes(), None)
        permitted = cert.extensions.get_extension_for_class(x509.NameConstraints).value.permitted_subtrees or []
        allowed = {n.value for n in permitted if isinstance(n, x509.DNSName)}
        if set(names) <= allowed and cert.not_valid_after_utc.timestamp() - now() > SERVER_DAYS * 86400:
            return cert, key, False
    key = ec.generate_private_key(ec.SECP256R1())
    subject = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, f"APEX AI on {names[1] if len(names) > 1 else names[0]}")])
    cert = (_builder(subject, subject, key.public_key(), 3650)
            .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
            .add_extension(x509.KeyUsage(False, False, False, False, False, True, True, False, False), critical=True)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
            # Not critical: a device that does not know this limit still accepts the certificate, all others apply it.
            .add_extension(x509.NameConstraints([*(x509.DNSName(n) for n in names), *(x509.IPAddress(n) for n in PRIVATE)], None), critical=False)
            .sign(key, hashes.SHA256()))
    _write_secret(key_path, key)
    _pem(cert_path, cert)
    return cert, key, True


def _covers(cert: x509.Certificate) -> set[str]:
    san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    return {*san.get_values_for_type(x509.DNSName), *(str(ip) for ip in san.get_values_for_type(x509.IPAddress))}


def ensure(folder: Path, names: list[str] | None = None, addresses: list[str] | None = None) -> Bundle:
    """Return certificates that cover this PC now. New files are written only when something changed."""
    folder.mkdir(parents=True, exist_ok=True)
    names = names or host_names()
    addresses = sorted({"127.0.0.1", *(lan_addresses() if addresses is None else addresses)})
    ca, ca_key, new_ca = _authority(folder, names)
    cert_path, key_path = folder / "server.crt", folder / "server.key"
    wanted = {*names, *addresses}
    if not new_ca and cert_path.exists() and key_path.exists():
        current = x509.load_pem_x509_certificate(cert_path.read_bytes())
        if wanted <= _covers(current) and current.not_valid_after_utc.timestamp() - now() > RENEW_DAYS * 86400:
            return Bundle(cert_path, key_path, folder / "apex-ca.crt", fingerprint(ca), sorted(_covers(current)), False)
        if len(_covers(current)) < 20:  # a laptop returns to its networks, so earlier addresses stay
            wanted |= {a for a in _covers(current) if a[0].isdigit()}
    key = ec.generate_private_key(ec.SECP256R1())
    ips = sorted(a for a in wanted if a[0].isdigit())
    san = [*(x509.DNSName(n) for n in names), *(x509.IPAddress(ipaddress.ip_address(a)) for a in ips)]
    cert = (_builder(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "APEX AI")]), ca.subject, key.public_key(), SERVER_DAYS)
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.SubjectAlternativeName(san), critical=False)
            .add_extension(x509.KeyUsage(True, False, False, False, False, False, False, False, False), critical=True)
            .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
            .add_extension(x509.SubjectKeyIdentifier.from_public_key(key.public_key()), critical=False)
            .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
            .sign(ca_key, hashes.SHA256()))
    _write_secret(key_path, key)
    _pem(cert_path, cert)
    return Bundle(cert_path, key_path, folder / "apex-ca.crt", fingerprint(ca), [*names, *ips], True)
