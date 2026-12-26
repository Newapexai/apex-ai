"""Creates the FastAPI application."""

import logging
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from pydantic import ValidationError

from . import __version__
from .api import analyst, market, system, trading
from .config import Settings, get_settings
from .container import Services
from .db import Database
from .market.service import UnknownAsset
from .net.cache import DataUnavailable
from .paper.ledger import OrderError
from .security import AccessMiddleware

log = logging.getLogger("apex")


def _message(errors) -> str:
    first = errors[0]
    text = first["msg"].removeprefix("Value error, ")
    where = [str(x) for x in first["loc"] if x not in ("body", "query") and not isinstance(x, int)]
    return text if first["type"] == "value_error" or not where else f"{'.'.join(where)}: {text}"


def create_app(settings: Settings | None = None, transport: httpx.AsyncBaseTransport | None = None, **client_options) -> FastAPI:
    settings = settings or get_settings()
    if settings.simulated and transport is None:
        from .testing.simulator import Simulator
        simulator = Simulator()
        simulator.ollama, simulator.real_ai = settings.sim_ollama, httpx.AsyncHTTPTransport()
        transport = simulator.transport()
        log.warning("SIMULATED MODE: all market data is synthetic")
    http = httpx.AsyncClient(transport=transport, follow_redirects=True, max_redirects=4,
                             limits=httpx.Limits(max_connections=40, max_keepalive_connections=20))
    db = Database(settings.db_path)
    services = Services(settings, http, db, client_options=client_options)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        if settings.background_jobs:
            services.jobs.start()
        yield
        await services.jobs.stop()
        await http.aclose()
        db.close()

    app = FastAPI(title="APEX AI", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url="/api/openapi.json")
    app.state.services = services
    app.add_middleware(AccessMiddleware, access=services.access)
    for r in (market.router, trading.router, analyst.router, system.router):
        app.include_router(r)

    @app.exception_handler(DataUnavailable)
    async def unavailable(_: Request, exc: DataUnavailable):
        return JSONResponse({"error": f"{exc.what}: not available right now", "reasons": exc.reasons}, 503)

    @app.exception_handler(UnknownAsset)
    async def unknown(_: Request, exc: UnknownAsset):
        return JSONResponse({"error": str(exc)}, 404)

    @app.exception_handler(OrderError)
    async def refused(_: Request, exc: OrderError):
        return JSONResponse({"error": str(exc)}, 400)

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, exc: RequestValidationError):
        return JSONResponse({"error": _message(exc.errors()), "fields": [".".join(map(str, e["loc"][1:])) for e in exc.errors()]}, 422)

    @app.exception_handler(ValidationError)
    async def invalid_model(_: Request, exc: ValidationError):
        return JSONResponse({"error": _message(exc.errors())}, 422)

    @app.exception_handler(ValueError)
    async def bad_value(_: Request, exc: ValueError):
        return JSONResponse({"error": str(exc)}, 422)

    @app.exception_handler(HTTPException)
    async def http_error(_: Request, exc: HTTPException):
        return JSONResponse({"error": exc.detail}, exc.status_code)

    root = Path(settings.frontend_dir).resolve()

    @app.get("/apex-ca.crt", include_in_schema=False)
    async def authority():
        """Public by nature: the certificate a device needs to trust this PC. The key never leaves the PC."""
        file = settings.cert_dir / "apex-ca.crt"
        if not settings.lan or not file.is_file():
            return JSONResponse({"error": "This server does not use its own certificate"}, 404)
        return FileResponse(file, media_type="application/x-x509-ca-cert", filename="apex-ca.crt")

    @app.get("/{path:path}", include_in_schema=False)
    async def frontend(path: str):
        if path.startswith("api/"):
            return JSONResponse({"error": "Not found"}, 404)
        file = (root / path).resolve()
        if path and file.is_relative_to(root) and file.is_file():
            forever = path.startswith("assets/")
            return FileResponse(file, headers={"Cache-Control": "public, max-age=31536000, immutable" if forever else "no-cache"})
        if (root / "index.html").is_file():
            if Path(path).suffix and "/" not in path:
                return JSONResponse({"error": "Not found"}, 404)
            return FileResponse(root / "index.html", headers={"Cache-Control": "no-cache"})
        return JSONResponse({"error": "The interface is not built yet. Run: npm run build in the frontend folder."}, 503)

    return app
