"""python -m reportintel api | bot | worker | signer | migrate | check"""

import asyncio
import subprocess  # noqa: S404
import sys

import uvicorn


async def bot() -> None:
    from . import log
    from .config import settings
    from .core import Core
    from .telegram.api import Telegram
    from .telegram.bot import Bot

    log.setup(settings().log_level)
    b = Bot(Core(), Telegram())
    await b.setup()
    await b.poll()


def main() -> None:
    what = sys.argv[1] if len(sys.argv) > 1 else ""
    host = sys.argv[2] if len(sys.argv) > 2 else "127.0.0.1"
    if what == "api":
        uvicorn.run(
            "reportintel.api.app:create_app",
            factory=True,
            host=host,
            port=8800,
            proxy_headers=True,
            forwarded_allow_ips="*" if host != "127.0.0.1" else "127.0.0.1",
            log_config=None,
        )
    elif what == "signer":
        uvicorn.run("reportintel.signer.app:create_app", factory=True, host=host, port=8900, log_config=None, access_log=False)
    elif what == "bot":
        asyncio.run(bot())
    elif what == "worker":
        from .worker import run

        run()
    elif what == "check":
        from .check import run as check

        sys.exit(asyncio.run(check()))
    elif what == "migrate":
        subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], check=True)  # noqa: S603
    else:
        sys.exit(__doc__)


main()
