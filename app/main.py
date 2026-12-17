"""FastAPI application. Start with: uvicorn app.main:app

No frontend yet (T4) and no AI module yet (T5).
Error responses are generic: they never echo the request, a note, or an exception message.
"""
from __future__ import annotations

import logging
from typing import Optional

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.api import router
from app.config import Config, VERSION, get_config
from app.context import build_context

access_log = logging.getLogger("coaching.access")


def create_app(config: Optional[Config] = None) -> FastAPI:
    config = config or get_config()
    application = FastAPI(title="Coaching Pathway Tracker", version=VERSION)
    application.state.config = config
    application.state.ctx = build_context(config)  # read-only load of the CSVs, validation, store
    application.include_router(router)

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
        # Only method, path, status and a validated role are logged: never headers, bodies or notes.
        access_log.info("%s %s -> %s role=%s", request.method, request.url.path, response.status_code,
                        getattr(request.state, "role", "-"))
        return response

    @application.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        return JSONResponse(status_code=422, content={"detail": "invalid request"})

    return application


app = create_app()
