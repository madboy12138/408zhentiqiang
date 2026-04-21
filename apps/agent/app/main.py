from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import health, me, threads
from app.core.config import settings
from app.db.bootstrap import load_model_modules

load_model_modules()

app = FastAPI(
    title="kaoyan-agent",
    version="0.1.0",
    description="kaoyanAgent MVP backend",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["Authorization", "Content-Type", "Last-Event-ID", "Cache-Control"],
)

app.include_router(health.router, prefix="/api/v1", tags=["health"])
app.include_router(me.router, prefix="/api/v1", tags=["agent"])
app.include_router(threads.router, prefix="/api/v1", tags=["agent"])
