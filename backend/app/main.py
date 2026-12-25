import logging

from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from redis import Redis
from sqlalchemy import text

from app.api import router as sources_router, rules_router
from app.conflicts import router as conflicts_router
from app.research import router as research_router
from app.editorial import router as editorial_router
from app.stories import router as stories_router
from app.editions import router as editions_router
from app.public import router as public_router
from app.operations import router as operations_router
from app.national_editions import router as national_editions_router
from app.investigation import router as investigation_router
from app.institutional_sources import router as institutional_sources_router
from app.media_attention import router as media_attention_router
from app.monitoring import router as monitoring_router
from app.core.config import settings
from app.core.database import engine

logging.basicConfig(level=settings.log_level.upper())

app = FastAPI(title=settings.app_name, version="0.3.0", description="News monitoring and editorial analysis.")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://localhost:3000", "http://localhost:8080"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(sources_router)
app.include_router(rules_router)
app.include_router(conflicts_router)
app.include_router(research_router)
app.include_router(editorial_router)
app.include_router(stories_router)
app.include_router(editions_router)
app.include_router(public_router)
app.include_router(operations_router)
app.include_router(national_editions_router)
app.include_router(investigation_router)
app.include_router(institutional_sources_router)
app.include_router(media_attention_router)
app.include_router(monitoring_router)


@app.get("/health/live", tags=["health"])
def live():
    return {"status": "ok", "service": "daily-obstruction-api"}


@app.get("/health/ready", tags=["health"])
def ready():
    checks = {"database": False, "redis": False}
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        checks["database"] = True
    except Exception:
        logging.exception("Database readiness check failed")
    try:
        client = Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2)
        checks["redis"] = bool(client.ping())
        client.close()
    except Exception:
        logging.exception("Redis readiness check failed")
    if not all(checks.values()):
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail={"status": "degraded", "checks": checks})
    return {"status": "ok", "checks": checks}
