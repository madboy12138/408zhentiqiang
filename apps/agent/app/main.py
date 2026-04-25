from contextlib import asynccontextmanager
import json
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session

from app.api.v1 import cards, health, me, onboarding, scheduler, snippet, threads
from app.core.config import effective_deepseek_model_config, settings
from app.db.bootstrap import load_model_modules
from app.db.session import SessionLocal, ensure_dev_data
from app.scheduler.runtime import get_scheduler_service
from app.services.card_service import cleanup_expired_idempotency_keys
from app.services.diagnostic_seed import validate_diagnostic_seed

load_model_modules()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    logger.info(
        "deepseek_model_config_loaded %s",
        json.dumps(effective_deepseek_model_config(), ensure_ascii=False, sort_keys=True),
    )
    ensure_dev_data()
    db: Session = SessionLocal()
    try:
        cleanup_expired_idempotency_keys(db)
        validate_diagnostic_seed(db)
    finally:
        db.close()
    scheduler_service = get_scheduler_service()
    scheduler_service.start()
    try:
        yield
    finally:
        scheduler_service.shutdown()


app = FastAPI(
    title="kaoyan-agent",
    version="0.1.0",
    description="kaoyanAgent MVP backend",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type", "Last-Event-ID", "Cache-Control", "Idempotency-Key"],
)

app.include_router(health.router, prefix="/api/v1", tags=["health"])
app.include_router(me.router, prefix="/api/v1", tags=["agent"])
app.include_router(threads.router, prefix="/api/v1", tags=["agent"])
app.include_router(cards.router, prefix="/api/v1", tags=["agent"])
app.include_router(onboarding.router, prefix="/api/v1", tags=["agent"])
app.include_router(snippet.router, prefix="/api/v1", tags=["agent"])
app.include_router(scheduler.router, prefix="/api/v1", tags=["scheduler"])
