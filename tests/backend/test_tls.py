"""The private certificate authority, checked with a real TLS connection."""

import asyncio
import ipaddress
import os
import socket
import ssl
import subprocess
import sys
import time
from pathlib import Path

import httpx
import pytest
from cryptography import x509

from apex import clock
from apex.tls import ensure

BACKEND = Path(__file__).resolve().parents[2] / "backend"


def load(path):
    return x509.load_pem_x509_certificate(path.read_bytes())


def test_the_certificate_follows_apples_rules(tmp_path):
    b = ensure(tmp_path, ["localhost", "pc", "pc.local"], ["192.168.1.20"])
    cert, ca = load(b.cert), load(b.ca)
    assert (cert.not_valid_after_utc - cert.not_valid_before_utc).days <= 825
    san = cert.extensions.get_extension_for_class(x509.SubjectAlternativeName).value
    assert san.get_values_for_type(x509.DNSName) == ["localhost", "pc", "pc.local"]
    assert ipaddress.ip_address("192.168.1.20") in san.get_values_for_type(x509.IPAddress)
    assert x509.ExtendedKeyUsageOID.SERVER_AUTH in cert.extensions.get_extension_for_class(x509.ExtendedKeyUsage).value
    cert.verify_directly_issued_by(ca)
    limits = ca.extensions.get_extension_for_class(x509.NameConstraints).value.permitted_subtrees
    assert all(n.value in ("localhost", "pc", "pc.local") if isinstance(n, x509.DNSName) else not n.value.is_global for n in limits)
    if os.name == "posix":
        assert all((tmp_path / k).stat().st_mode & 0o077 == 0 for k in ("apex-ca.key", "server.key"))


def test_a_new_address_does_not_need_a_new_profile_on_the_phone(tmp_path):
    first = ensure(tmp_path, ["localhost", "pc"], ["192.168.1.20"])
    same = ensure(tmp_path, ["localhost", "pc"], ["192.168.1.20"])
    moved = ensure(tmp_path, ["localhost", "pc"], ["10.0.0.7"])
    assert first.renewed and not same.renewed and moved.renewed
    assert first.fingerprint == same.fingerprint == moved.fingerprint and {"192.168.1.20", "10.0.0.7"} <= set(moved.covers)
    clock.travel(780 * 86400)
    late = ensure(tmp_path, ["localhost", "pc"], ["10.0.0.7"])
    assert late.renewed and late.fingerprint == first.fingerprint


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.fixture
def server(tmp_path):
    port, lan = free_port(), free_port()
    env = {**os.environ, "APEX_DATA_MODE": "simulated", "APEX_DATA_DIR": str(tmp_path / "data"), "APEX_CERT_DIR": str(tmp_path / "certs"),
           "APEX_PORT": str(port), "APEX_LAN_PORT": str(lan),
           "APEX_LAN_ADDRESS": "127.0.0.2", "APEX_BACKGROUND_JOBS": "false"}
    process = subprocess.Popen([sys.executable, "-m", "apex", "--lan"], cwd=BACKEND, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    for _ in range(100):
        try:
            httpx.get(f"http://127.0.0.1:{port}/api/health", trust_env=False)
            break
        except httpx.TransportError:
            time.sleep(0.1)
    yield process, port, lan, tmp_path / "certs" / "apex-ca.crt"
    process.terminate()
    process.wait(10)


async def test_the_network_entrance_is_encrypted_and_only_for_paired_devices(server):
    _, port, lan, ca = server
    async with httpx.AsyncClient(verify=ssl.create_default_context(cafile=ca), trust_env=False) as phone, httpx.AsyncClient(trust_env=False) as pc:
        assert (await phone.get(f"https://localhost:{lan}/api/health")).json()["app"] == "apex-ai"
        served = await phone.get(f"https://localhost:{lan}/apex-ca.crt")
        assert served.headers["content-type"] == "application/x-x509-ca-cert" and b"PRIVATE" not in served.content
        assert (await pc.get(f"http://127.0.0.1:{port}/api/paper")).status_code == 200
        with pytest.raises(httpx.ConnectError):  # a device without the profile does not trust the server
            await pc.get(f"https://localhost:{lan}/api/health")
        with pytest.raises(httpx.TransportError):  # and there is no unencrypted way in
            await pc.get(f"http://localhost:{lan}/api/health")
        code = (await pc.post(f"http://127.0.0.1:{port}/api/access/code")).json()
        assert code["ready"] and code["ca"]["fingerprint"].count(":") == 31 and code["links"][0]["url"].split("#")[0] == f"https://127.0.0.2:{lan}/pair"
        address = "127.0.0.2"
        assert (await phone.get(f"https://{address}:{lan}/api/paper")).status_code == 401
        origin = {"origin": f"https://{address}:{lan}"}
        r = await phone.post(f"https://{address}:{lan}/api/access/pair", json={"code": code["code"], "name": "iPhone"}, headers=origin)
        assert r.status_code == 200 and "Secure" in r.headers["set-cookie"]
        assert (await phone.get(f"https://{address}:{lan}/api/paper")).status_code == 200


async def test_a_second_start_reports_the_first_one(server):
    _, port, lan, _ = server
    env = {**os.environ, "APEX_PORT": str(port), "APEX_LAN_PORT": str(lan)}
    second = await asyncio.create_subprocess_exec(sys.executable, "-m", "apex", cwd=BACKEND, env=env, stdout=asyncio.subprocess.PIPE)
    out, _ = await asyncio.wait_for(second.communicate(), 20)
    assert second.returncode == 0 and b"already running" in out


def test_stopping_closes_both_entrances(server):
    process, port, lan, _ = server
    process.terminate()
    assert process.wait(10) is not None
    for p in (port, lan):
        with socket.socket() as s:
            assert s.connect_ex(("127.0.0.1", p)) != 0
