"""FastAPI application (spec §10.1, §11.1)."""

from __future__ import annotations

from fastapi import FastAPI

from daedalus.api import (
    analysis,
    blackbox,
    cad,
    data,
    engineering,
    evidence,
    f1,
    factory,
    forge,
    jobs,
    lab,
    oracle,
    paired,
    pointsmap,
    race,
)
from daedalus.api.guard import guard
from daedalus.lab import judges


def create_app() -> FastAPI:
    app = FastAPI(title="Daedalus X API", version="0.1.0")
    app.middleware("http")(guard)
    app.include_router(race.router)
    app.include_router(cad.router)
    app.include_router(engineering.router)
    app.include_router(jobs.router)
    app.include_router(data.router)
    app.include_router(oracle.router)
    app.include_router(forge.router)
    app.include_router(evidence.router)
    app.include_router(analysis.router)
    app.include_router(paired.router)
    app.include_router(lab.router)
    app.include_router(blackbox.router)
    app.include_router(pointsmap.router)
    app.include_router(factory.router)
    app.include_router(f1.router)

    @app.get("/v1/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/v1/status")
    def status() -> dict[str, dict[str, object]]:
        return judges.status()

    return app


app = create_app()
