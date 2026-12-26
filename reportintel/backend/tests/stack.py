"""Starts the whole product for the browser test: API, bot, worker, signer and web server as real processes, with invented outside services.

python tests/stack.py            runs until Ctrl-C
python tests/stack.py CMD ...    runs CMD while the product is running, and ends with its result"""

import asyncio
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

import asyncpg

HERE = Path(__file__).parent
BACKEND, WEB = HERE.parent, HERE.parents[1] / "web"
PG, REDIS = os.environ.get("RI_TEST_PG", "postgresql://reportintel@127.0.0.1:5544"), "redis://127.0.0.1:" + os.environ.get("RI_TEST_REDIS_PORT", "6390") + "/0"
UP = "http://127.0.0.1:8899"


async def fresh_database() -> None:
    c = await asyncpg.connect(f"{PG}/postgres")
    await c.execute("DROP DATABASE IF EXISTS ri_e2e WITH (FORCE)")
    await c.execute("CREATE DATABASE ri_e2e")
    await c.close()


def wait(url: str, what: str, processes: list[subprocess.Popen[bytes]]) -> None:
    for _ in range(300):
        try:
            urllib.request.urlopen(url, timeout=2)  # noqa: S310
            return
        except OSError as e:
            if getattr(e, "code", None):
                return
            if any(p.poll() is not None for p in processes):
                break
            time.sleep(0.1)
    sys.exit(f"{what} did not start")


def main() -> int:
    asyncio.run(fresh_database())
    subprocess.run(["redis-cli", "-p", REDIS.split(":")[2].split("/")[0], "flushdb"], check=True, stdout=subprocess.DEVNULL)
    data = Path(tempfile.mkdtemp(prefix="ri-e2e-"))
    logs = Path(os.environ.get("RI_E2E_LOGS", data))
    logs.mkdir(parents=True, exist_ok=True)
    secret = "e2e-" + "x" * 40
    env = {**os.environ, "PYTHONPATH": str(BACKEND), "RI_DATABASE_URL": f"{PG.replace('postgresql', 'postgresql+asyncpg')}/ri_e2e", "RI_REDIS_URL": REDIS, "RI_PUBLIC_URL": "http://localhost:8810",
           "RI_RPC_URLS": f"{UP}/rpc/", "RI_JUPITER_URL": f"{UP}/jupiter", "RI_JUPITER_API_KEY": "test", "RI_DEXSCREENER_URL": f"{UP}/dex", "RI_GECKO_URL": f"{UP}/gecko",
           "RI_STRIPE_URL": f"{UP}/stripe", "RI_STRIPE_SECRET_KEY": "sk_test_x", "RI_STRIPE_WEBHOOK_SECRET": "whsec_test", "RI_TELEGRAM_URL": f"{UP}/telegram", "RI_TELEGRAM_TOKEN": "1:e2e",
           "RI_TELEGRAM_ADMIN_IDS": "999", "RI_SIGNER_SECRET": secret, "RI_SIGNER_DB": str(data / "signer.db"), "RI_SIGNER_RPC_URLS": f"{UP}/rpc/", "RI_SCAN_INTERVAL_S": "6",
           "RI_POSITION_INTERVAL_S": "2"}
    for k in ("HTTP_PROXY", "HTTPS_PROXY", "http_proxy", "https_proxy", "ALL_PROXY", "all_proxy"):
        env.pop(k, None)                                               # this run must not reach the internet
    static = WEB / ".next/standalone/.next/static"
    shutil.rmtree(static, ignore_errors=True)
    shutil.copytree(WEB / ".next/static", static)
    subprocess.run([sys.executable, "-m", "reportintel", "migrate"], check=True, cwd=BACKEND, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    running: list[subprocess.Popen[bytes]] = []

    def start(name: str, *command: str, cwd: Path = BACKEND, **more: str) -> None:
        with open(logs / f"{name}.log", "wb") as f:
            running.append(subprocess.Popen(command, cwd=cwd, env={**env, **more}, stdout=f, stderr=subprocess.STDOUT))
    try:
        start("upstreams", sys.executable, str(HERE / "upstreams.py"), "8899")
        wait(f"{UP}/", "the imitated services", running)
        if os.environ.get("RI_E2E_SEED", "1") == "1":
            subprocess.run([sys.executable, str(HERE / "seed.py"), UP], check=True, env=env)
        for name in ("api", "signer", "bot", "worker"):
            start(name, sys.executable, "-m", "reportintel", name)
        start("web", "node", "server.js", cwd=WEB / ".next/standalone", PORT="3100", HOSTNAME="127.0.0.1")
        start("gateway", "node", str(WEB / "e2e/gateway.mjs"))
        wait("http://127.0.0.1:8800/api/health", "the API", running)
        wait("http://127.0.0.1:8900/health", "the signer", running)
        wait("http://localhost:8810/login", "the web server", running)
        print(f"running on http://localhost:8810, logs in {logs}", flush=True)
        if len(sys.argv) > 1:
            return subprocess.run(sys.argv[1:], env=env, cwd=WEB).returncode
        while all(p.poll() is None for p in running):
            time.sleep(1)
        return 1
    except KeyboardInterrupt:
        return 0
    finally:
        for p in reversed(running):
            p.terminate()
        for p in running:
            try:
                p.wait(5)
            except subprocess.TimeoutExpired:
                p.kill()


sys.exit(main())
