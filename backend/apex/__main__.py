"""Start the server: python -m apex [--lan] [--open]"""

import argparse
import asyncio
import contextlib
import json
import logging
import socket
import sys
import threading
import time
import urllib.request
import webbrowser

import uvicorn
from fastapi import FastAPI

from .config import Settings, get_settings
from .main import create_app
from .security import lan_addresses
from .tls import ensure


class Guest(uvicorn.Server):
    """The second entrance. Ctrl+C belongs to the first one, which then closes this one too."""

    @contextlib.contextmanager
    def capture_signals(self):
        yield


def running(port: int) -> bool:
    """Is APEX AI already answering on this port?"""
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=1) as r:
            return json.load(r).get("app") == "apex-ai"
    except (OSError, ValueError):
        return False


def taken(host: str, port: int) -> bool:
    with socket.socket() as s:
        if sys.platform != "win32":
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            s.bind((host, port))
        except OSError:
            return True
    return False


def open_when_ready(port: int) -> None:
    def wait() -> None:
        for _ in range(120):
            if running(port):
                webbrowser.open(f"http://127.0.0.1:{port}")
                return
            time.sleep(0.5)
    threading.Thread(target=wait, daemon=True).start()


async def serve(settings: Settings, app: FastAPI) -> None:
    common = {"log_level": "warning", "access_log": False, "proxy_headers": False, "server_header": False, "timeout_graceful_shutdown": 2}
    main = uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=settings.port, **common))
    if not settings.lan:
        await main.serve()
        return
    bundle = ensure(settings.cert_dir, addresses=lan_addresses(settings.lan_address))
    guest = Guest(uvicorn.Config(app, host="0.0.0.0", port=settings.lan_port, lifespan="off", ssl_certfile=bundle.cert, ssl_keyfile=bundle.key, **common))  # noqa: S104
    second = asyncio.create_task(guest.serve())
    try:
        await main.serve()
    finally:
        guest.should_exit = True
        await second


def main() -> int:
    parser = argparse.ArgumentParser(prog="apex", description="APEX AI server")
    parser.add_argument("--lan", action="store_true", help="also accept paired devices on the home network, over HTTPS")
    parser.add_argument("--open", action="store_true", help="open the browser when the server is ready")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)-7s %(name)s: %(message)s", datefmt="%H:%M:%S")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    settings = get_settings()
    settings.lan |= args.lan
    if taken("127.0.0.1", settings.port):
        if running(settings.port):
            print(f"APEX AI is already running: http://127.0.0.1:{settings.port}")
            if args.lan:
                print("To reach it from the iPhone, close that window first and start again.")
            if args.open:
                webbrowser.open(f"http://127.0.0.1:{settings.port}")
            return 0
        print(f"Another program uses port {settings.port}. Set APEX_PORT in the file .env to a free one, for example 8790.", file=sys.stderr)
        return 2
    if settings.lan and taken("0.0.0.0", settings.lan_port):  # noqa: S104
        print(f"Another program uses port {settings.lan_port}. Set APEX_LAN_PORT in the file .env to a free one.", file=sys.stderr)
        return 2
    print(f"\n  APEX AI   http://127.0.0.1:{settings.port}   data: {settings.data_mode.value}")
    if settings.lan:
        for address in lan_addresses(settings.lan_address) or ["(no network found)"]:
            print(f"  iPhone    https://{address}:{settings.lan_port}   pair it under Settings > Devices")
    print("  Close this window or press Ctrl+C to stop.\n", flush=True)
    if args.open:
        open_when_ready(settings.port)
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(serve(settings, create_app(settings)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
