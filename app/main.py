"""FastAPI application factory for LONEWOLF CALL TRACE."""

import logging

from fastapi import FastAPI, HTTPException
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    ai_reports,
    analytics,
    audit_log,
    blocked_numbers,
    call_records,
    health,
    security_status,
    system_monitor,
)
from app.core.config import get_settings
from app.core.logging import configure_logging
from app.core.security import (
    http_exception_handler,
    unhandled_exception_handler,
    validation_exception_handler,
)

configure_logging()
logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    settings = get_settings()

    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        docs_url="/docs" if not settings.is_production else None,
        redoc_url=None,
        openapi_url="/openapi.json" if not settings.is_production else None,
    )

    # CORS: restrictive by default; origins must be explicitly configured.
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE"],
        allow_headers=["Authorization", "Content-Type"],
        max_age=600,
    )

    # Centralized, safe error handling.
    application.add_exception_handler(HTTPException, http_exception_handler)
    application.add_exception_handler(RequestValidationError, validation_exception_handler)
    application.add_exception_handler(Exception, unhandled_exception_handler)

    application.include_router(health.router)
    application.include_router(call_records.router, prefix="/call-records", tags=["call-records"])
    application.include_router(blocked_numbers.router)
    application.include_router(analytics.router)
    application.include_router(audit_log.router)
    application.include_router(ai_reports.router)
    application.include_router(security_status.router)
    application.include_router(system_monitor.router)

    # Development convenience: create tables on startup.
    # Production must run Alembic migrations instead.
    if (
        settings.CREATE_TABLES_ON_STARTUP
        and not settings.is_production
        and settings.DATABASE_URL.startswith("sqlite")
    ):
        from app.db.session import init_db

        init_db()

    logger.info("Application %s v%s initialized", settings.APP_NAME, settings.APP_VERSION)
    return application


app = create_app()
