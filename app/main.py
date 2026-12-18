"""FastAPI application. Start with: uvicorn app.main:app   then open http://localhost:8000

Serves the JSON API under /api and the single-page UI at "/" (plain HTML, CSS and JavaScript from
app/static, no CDN). No AI module yet (T5).
Error responses are generic: they never echo the request, a note, or an exception message.
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.api import router
from app.brief import router as brief_router
from app.config import Config, VERSION, get_config
from app.context import build_context

access_log = logging.getLogger("coaching.access")

STATIC_DIR = Path(__file__).resolve().parent / "static"

# The page loads only its own files and draws nothing from outside: strict CSP on "/" and "/static".
CSP = ("default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data:; font-src 'self'; "
       "connect-src 'self'; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


def create_app(config: Optional[Config] = None) -> FastAPI:
    config = config or get_config()
    # /docs and /redoc load their assets from a CDN, which would break "works offline": off.
    application = FastAPI(title="Coaching Pathway Tracker", version=VERSION, docs_url=None, redoc_url=None)
    application.state.config = config
    application.state.ctx = build_context(config)  # read-only load of the CSVs, validation, store
    application.include_router(router)
    application.include_router(brief_router)
    application.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @application.get("/", include_in_schema=False)
    def index() -> FileResponse:
        """The app shell. It carries no personal data: everything is fetched from /api with role headers."""
        return FileResponse(STATIC_DIR / "index.html", media_type="text/html")

    @application.middleware("http")
    async def no_store_and_log(request: Request, call_next):
        try:
            response = await call_next(request)
        except Exception as exc:  # noqa: BLE001
            # Handled here (not re-raised) so the server never logs a traceback, whose message
            # could contain data. Only the exception TYPE is logged.
            access_log.error("unhandled %s on %s %s", type(exc).__name__, request.method, request.url.path)
            response = JSONResponse(status_code=500, content={"detail": "server error"})
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        if request.url.path == "/" or request.url.path.startswith("/static/"):
            response.headers["Content-Security-Policy"] = CSP
            response.headers["X-Frame-Options"] = "DENY"
        # Only method, path, status and a validated role are logged: never headers, bodies or notes.
        access_log.info("%s %s -> %s role=%s", request.method, request.url.path, response.status_code,
                        getattr(request.state, "role", "-"))
        return response

    @application.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"detail": "invalid request"})

    return application


app = create_app()
