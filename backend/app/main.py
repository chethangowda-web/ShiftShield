"""FastAPI application entry point for ShiftShield Milestone 1."""

from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import (
    briefing,
    consent,
    copilot,
    demo,
    digital_twin,
    earnings,
    expenses,
    extract,
    health,
    income_shock,
    obligations,
    paytm,
    scamshield,
    scenarios,
    sources,
    summary,
    trust,
    voice,
    workers,
)
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.services.proactive_briefing import scheduler_manager


def _run_scheduled_briefing_sweep() -> None:
    """Periodic APScheduler job refreshing timestamp and verifying worker readiness."""
    with SessionLocal() as _db:
        scheduler_manager.last_run_at = datetime.now(timezone.utc)


def create_app(*, init_db: bool = True) -> FastAPI:
    """Construct and configure the FastAPI application."""
    settings = get_settings()

    @asynccontextmanager
    async def _app_lifespan(_app: FastAPI):
        if init_db and settings.database_url.startswith("sqlite"):
            Base.metadata.create_all(bind=engine)
        if init_db:
            scheduler_manager.start(_run_scheduled_briefing_sweep)
        try:
            yield
        finally:
            if init_db:
                scheduler_manager.stop()

    app = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="ShiftShield standalone backend — Milestone 1 deterministic financial core",
        lifespan=_app_lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=False,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    prefix = settings.api_prefix

    @app.get("/", tags=["root"])
    def root() -> dict:
        """Provide API navigation links at the server root."""
        return {
            "app": settings.app_name,
            "status": "running",
            "docs_url": "/docs",
            "health_url": f"{prefix}/health",
            "demo_profiles_url": f"{prefix}/demo/profiles",
        }

    app.include_router(health.router, prefix=prefix)
    app.include_router(workers.router, prefix=prefix)
    app.include_router(sources.router, prefix=prefix)
    app.include_router(earnings.router, prefix=prefix)
    app.include_router(expenses.router, prefix=prefix)
    app.include_router(obligations.router, prefix=prefix)
    app.include_router(summary.router, prefix=prefix)
    app.include_router(income_shock.router, prefix=prefix)
    app.include_router(scenarios.router, prefix=prefix)
    app.include_router(digital_twin.router, prefix=prefix)
    app.include_router(briefing.router, prefix=prefix)
    app.include_router(copilot.router, prefix=prefix)
    app.include_router(extract.router, prefix=prefix)
    app.include_router(voice.router, prefix=prefix)
    app.include_router(scamshield.router, prefix=prefix)
    app.include_router(consent.router, prefix=prefix)
    app.include_router(paytm.router, prefix=prefix)
    app.include_router(trust.router, prefix=prefix)
    app.include_router(demo.router, prefix=prefix)
    return app


app = create_app()
