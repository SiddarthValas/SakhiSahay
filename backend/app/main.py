from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api import routes_anemia, routes_auth, routes_chat, routes_pcos, routes_doctors, routes_privacy, routes_summary, routes_health, routes_insights, routes_knowledge, routes_tracker, routes_medicines, routes_notifications
from app.config import get_settings
from app.db.init_db import init_db
from app.logging_config import configure_logging

log = logging.getLogger("sakhisahay")


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    development = settings.app_env in {"development", "test"}
    if not development and settings.auth_mode != "session":
        raise RuntimeError("A hosted deployment requires AUTH_MODE=session.")
    if settings.auth_mode == "session":
        origin = urlsplit(settings.auth_origin)
        local_http = development and origin.scheme == "http" and origin.hostname in {"localhost", "127.0.0.1", "::1"}
        if (
            (origin.scheme != "https" and not local_http)
            or not origin.hostname
            or origin.username is not None
            or settings.auth_origin != f"{origin.scheme}://{origin.netloc}"
        ):
            raise RuntimeError("Set AUTH_ORIGIN to the browser's HTTPS origin without a path or trailing slash.")
    configure_logging(settings.log_level)
    init_db()
    log.info(
        "SakhiSahay API ready (env=%s, auth=%s, llm_configured=%s)",
        settings.app_env,
        settings.auth_mode,
        settings.llm_enabled,
    )
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="SakhiSahay API",
        version="0.1.0",
        description="Multilingual, source-grounded women's health companion.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.middleware("http")
    async def protect_account_requests(request: Request, call_next):
        if not request.url.path.startswith("/api/"):
            return await call_next(request)
        if (
            settings.auth_mode == "session"
            and request.method not in {"GET", "HEAD", "OPTIONS"}
            and request.headers.get("origin") != settings.auth_origin
        ):
            response = JSONResponse({"detail": "This request must come from the SakhiSahay site."}, status_code=403)
        else:
            response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(RequestValidationError)
    async def _validation_handler(_: Request, exc: RequestValidationError):
        # Flatten pydantic errors into field -> message pairs the UI can show inline.
        errors = [
            {"field": ".".join(str(p) for p in e.get("loc", []) if p not in ("body", "query")), "message": e.get("msg", "")}
            for e in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": "Validation failed", "errors": errors})

    app.include_router(routes_health.router)
    app.include_router(routes_auth.router)
    app.include_router(routes_tracker.router)
    app.include_router(routes_insights.router)
    app.include_router(routes_chat.router)
    app.include_router(routes_knowledge.router)
    app.include_router(routes_doctors.router)
    app.include_router(routes_medicines.router)
    app.include_router(routes_anemia.router)
    app.include_router(routes_pcos.router)
    app.include_router(routes_summary.router)
    app.include_router(routes_notifications.router)
    app.include_router(routes_privacy.router)
    return app


app = create_app()
