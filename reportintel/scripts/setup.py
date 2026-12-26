#!/usr/bin/env python3
"""Creates .env and .env.signer with random secrets. Existing files are never changed."""

import argparse
import getpass
import json
import os
import re
import secrets
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PUBLIC_RPC = "https://api.mainnet-beta.solana.com"


def fill(example: str, values: dict[str, str]) -> str:
    out = []
    for line in (ROOT / example).read_text().splitlines():
        name = line.split("=", 1)[0]
        out.append(f"{name}={values[name]}" if name in values else line)
    return "\n".join(out) + "\n"


def write(path: Path, text: str) -> None:
    with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.write(text)


def telegram(token: str) -> str:
    """Returns the bot's name. The token is checked here, so that a typing mistake shows at once."""
    with urllib.request.urlopen(f"https://api.telegram.org/bot{token}/getMe", timeout=20) as r:
        return json.load(r)["result"]["username"]


def ask(question: str, hint: str, given: str | None, pattern: str = "", secret: bool = False) -> str:
    """An empty pattern means that the answer may be left out."""
    while True:
        value = (given if given is not None else (getpass.getpass if secret else input)(f"\n{question}\n  {hint}\n> ")).strip()
        if not pattern or re.fullmatch(pattern, value):
            return value
        if given is not None:
            raise SystemExit(f"{question}: this value does not look right.")
        print("  This does not look right. Please try again.")


def address(domain: str) -> dict[str, str]:
    """With "localhost" everything stays on this computer: no web address, no router, no certificate."""
    if domain == "localhost":
        return {"RI_DOMAIN": "http://localhost", "RI_PUBLIC_URL": "http://localhost", "RI_BIND": "127.0.0.1:"}
    return {"RI_DOMAIN": domain, "RI_PUBLIC_URL": f"https://{domain}", "RI_BIND": ""}


def change_domain(env: Path, domain: str) -> None:
    if not env.exists():
        raise SystemExit("There is no configuration yet. Run this script without --change-domain first.")
    new, lines = address(domain), env.read_text().splitlines()
    lines = [f"{k}={new.pop(k)}" if (k := x.split("=", 1)[0]) in new else x for x in lines]
    env.write_text("\n".join([*lines, *(f"{k}={v}" for k, v in new.items())]) + "\n")
    print("Changed. Now run: docker compose up -d")


def main() -> None:
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--domain", help="only this value, without questions; the rest is filled in by hand in .env")
    a.add_argument("--change-domain", metavar="DOMAIN", help="changes only the address of an existing installation; all secrets and wallets stay")
    args, env, signer = a.parse_args(), ROOT / ".env", ROOT / ".env.signer"
    if args.change_domain:
        return change_domain(env, args.change_domain)
    domain = args.domain
    if env.exists() or signer.exists():
        raise SystemExit("There is already a configuration. Nothing was changed: new secrets would make existing keys and wallets useless.")
    more: dict[str, str] = {}
    quiet = domain is not None
    domain = ask("Domain", "for example app.example.com, without https. It must already point to this server.\n  Enter localhost to use ReportIntel only on this computer.",
                 domain and domain.strip().removeprefix("https://").strip("/"), r"[a-z0-9.-]+")
    if not quiet:
        while True:
            token = ask("Telegram bot token", "from @BotFather. It stays invisible while you paste it.", None, r"\d+:[\w-]{30,}", secret=True)
            try:
                name = telegram(token)
                break
            except (OSError, KeyError, ValueError):
                print("  Telegram does not accept this token.")
        print(f"  Found the bot @{name}")
        more = {
            "RI_TELEGRAM_TOKEN": token,
            "RI_TELEGRAM_BOT_USERNAME": name,
            "RI_TELEGRAM_ADMIN_IDS": ask("Your Telegram id", "a number, @userinfobot tells you. This account becomes the administrator.", None, r"\d{3,}(,\d{3,})*"),
            "RI_JUPITER_API_KEY": ask("Jupiter key", "free from portal.jup.ag. Enter leaves it out.", None, secret=True),
            "RI_STRIPE_SECRET_KEY": "" if domain == "localhost" else ask("Stripe secret key", "sk_live_… or sk_test_…, optional. Enter leaves it out.", None, r"((sk|rk)_(live|test)_\w+)?", secret=True),
            "RI_STRIPE_WEBHOOK_SECRET": "" if domain == "localhost" else ask("Stripe webhook secret", f"whsec_… of the webhook https://{domain}/api/stripe/webhook, optional.", None, r"(whsec_\w+)?", secret=True),
        }
        rpc = ask("Solana RPC address", "https://… of your provider. Enter uses only the free public one.", None, r"(https://\S+)?")
        more["RI_RPC_URLS"] = ",".join(dict.fromkeys(x for x in (rpc, PUBLIC_RPC) if x))
    s = {k: secrets.token_hex(32) for k in ("db", "admin", "redis", "pepper", "data", "signer", "master")}
    write(env, fill(".env.example", {
        **address(domain), "RI_POSTGRES_ADMIN_PASSWORD": s["admin"], "RI_DB_PASSWORD": s["db"], "RI_REDIS_PASSWORD": s["redis"],
        "RI_KEY_PEPPER": s["pepper"], "RI_DATA_KEY": s["data"], "RI_SIGNER_SECRET": s["signer"],
        "RI_DATABASE_URL": f"postgresql+asyncpg://reportintel:{s['db']}@postgres:5432/reportintel", "RI_REDIS_URL": f"redis://:{s['redis']}@redis:6379/0", **more}))
    write(signer, fill(".env.signer.example", {"RI_SIGNER_MASTER_KEY": s["master"], "RI_SIGNER_SECRET": s["signer"],
        **({"RI_SIGNER_RPC_URLS": ",".join(dict.fromkeys((PUBLIC_RPC, *more["RI_RPC_URLS"].split(","))))} if more else {})}))
    for name in ("postgres", "signer"):
        (ROOT / "backups" / name).mkdir(parents=True, exist_ok=True)
    if os.geteuid() == 0:
        os.chown(ROOT / "backups/signer", 10001, 10001)               # the user inside the signer's container
    print("\nWritten: .env and .env.signer.\n\n1. " + ("Fill in the Telegram, RPC and Stripe values in .env." if quiet else "Everything is filled in.")
          + "\n2. Store RI_SIGNER_MASTER_KEY from .env.signer offline, now. Without it the trading wallets are lost for ever."
          "\n3. docker compose up -d --build\n4. docker compose exec api python -m reportintel check")


main()
