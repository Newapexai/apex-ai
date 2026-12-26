#!/usr/bin/env python3
"""Creates .env and .env.signer with random secrets. Existing files are never changed."""

import argparse
import os
import secrets
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def fill(example: str, values: dict[str, str]) -> str:
    out = []
    for line in (ROOT / example).read_text().splitlines():
        name = line.split("=", 1)[0]
        out.append(f"{name}={values[name]}" if name in values else line)
    return "\n".join(out) + "\n"


def write(path: Path, text: str) -> None:
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.write(text)


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--domain", required=True, help="for example app.example.com")
    domain = a.parse_args().domain.strip().removeprefix("https://").strip("/")
    env, signer = ROOT / ".env", ROOT / ".env.signer"
    if env.exists() or signer.exists():
        raise SystemExit("There is already a configuration. Nothing was changed: new secrets would make existing keys and wallets useless.")
    s = {k: secrets.token_hex(32) for k in ("db", "admin", "redis", "pepper", "data", "signer", "master")}
    write(env, fill(".env.example", {
        "RI_DOMAIN": domain, "RI_PUBLIC_URL": f"https://{domain}", "RI_POSTGRES_ADMIN_PASSWORD": s["admin"], "RI_DB_PASSWORD": s["db"], "RI_REDIS_PASSWORD": s["redis"],
        "RI_KEY_PEPPER": s["pepper"], "RI_DATA_KEY": s["data"], "RI_SIGNER_SECRET": s["signer"],
        "RI_DATABASE_URL": f"postgresql+asyncpg://reportintel:{s['db']}@postgres:5432/reportintel", "RI_REDIS_URL": f"redis://:{s['redis']}@redis:6379/0"}))
    write(signer, fill(".env.signer.example", {"RI_SIGNER_MASTER_KEY": s["master"], "RI_SIGNER_SECRET": s["signer"]}))
    for name in ("postgres", "signer"):
        (ROOT / "backups" / name).mkdir(parents=True, exist_ok=True)
    if os.geteuid() == 0:
        os.chown(ROOT / "backups/signer", 10001, 10001)               # the user inside the signer's container
    print("Written: .env and .env.signer.\n\n1. Fill in the Telegram, RPC and Stripe values in .env.\n2. Store RI_SIGNER_MASTER_KEY from .env.signer offline, now. "
          "Without it the trading wallets are lost for ever.\n3. docker compose up -d --build")


main()
