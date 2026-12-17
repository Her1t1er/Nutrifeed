"""NutriFeed API application factory."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text

from app.ai.model_registry import registry
from app.api.routes import (
    admin, ai, auth, children, consent, foods, meals, nutrition, recognition, recommendations, reports, users,
)
from app.core.config import get_settings
from app.core.dependencies import DB
from app.core.errors import register_exception_handlers
from app.database.session import session_factory

logger = logging.getLogger("nutrifeed")

DESCRIPTION = """
NutriFeed connects meal photos of children to **AI food recognition (MobileNetV2)**, **user confirmation**,
**nutrition estimation** and **practical recommendations** in English and Kinyarwanda.

Workflow: `POST /meals/analyze` → `POST /meals/{id}/confirm` → `POST /meals/{id}/portions` →
`POST /meals/{id}/nutrition/calculate` → optional `POST /meals/{id}/consent`.

All nutritional values are **estimates**. Results are general guidance, not a medical diagnosis.
"""


@asynccontextmanager
async def lifespan(_: FastAPI):
    # Load the active model once at start-up (not per request).
    try:
        with session_factory()() as db:
            st = registry.status(db)
            logger.info("Food recognition: available=%s mock=%s version=%s %s", st.available, st.is_mock,
                        st.model_version, st.message or "")
    except Exception:  # database may not be migrated yet; the API still starts
        logger.warning("Could not check the AI model at start-up", exc_info=True)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level)
    docs = settings.environment != "production"
    app = FastAPI(title=settings.app_name, version="1.0.0", description=DESCRIPTION, lifespan=lifespan,
                  docs_url="/docs" if docs else None, redoc_url="/redoc" if docs else None,
                  openapi_url=f"{settings.api_prefix}/openapi.json" if docs else None)

    app.add_middleware(CORSMiddleware, allow_origins=settings.cors_origin_list, allow_credentials=False,
                       allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
                       allow_headers=["Authorization", "Content-Type"], max_age=600)

    @app.middleware("http")
    async def security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        if request.url.path.startswith(settings.api_prefix):
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    register_exception_handlers(app)

    for module in (auth, users, children, foods, meals, recognition, ai, nutrition, recommendations, consent,
                   reports, admin):
        app.include_router(module.router, prefix=settings.api_prefix)

    @app.get(f"{settings.api_prefix}/health", tags=["Health"])
    def health(db: DB):
        db.execute(text("SELECT 1"))
        st = registry.status(db)
        return {"status": "ok", "environment": settings.environment,
                "food_recognition": {"available": st.available, "is_mock": st.is_mock,
                                     "model_version": st.model_version, "message": st.message}}

    return app


app = create_app()
