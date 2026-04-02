import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

if __package__ in (None, ""):
    backend_root = Path(__file__).resolve().parents[1]
    if str(backend_root) not in sys.path:
        sys.path.insert(0, str(backend_root))

from app.api.router import api_router
from app.core.config import settings
from app.db.session import ensure_dev_data


@asynccontextmanager
async def lifespan(_: FastAPI):
    ensure_dev_data()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, lifespan=lifespan)
    uploads_root = (Path(__file__).resolve().parents[1] / settings.upload_root).resolve()
    question_assets_root = (Path(__file__).resolve().parents[2] / "my-vue-app" / "public" / "question-assets").resolve()
    guide_assets_root = (Path(__file__).resolve().parents[2] / "my-vue-app" / "public" / "guide-assets").resolve()
    uploads_root.mkdir(parents=True, exist_ok=True)
    question_assets_root.mkdir(parents=True, exist_ok=True)
    guide_assets_root.mkdir(parents=True, exist_ok=True)

    origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.mount(f"/{settings.upload_root}", StaticFiles(directory=uploads_root), name="uploads")
    app.mount("/question-assets", StaticFiles(directory=question_assets_root), name="question-assets")
    app.mount("/guide-assets", StaticFiles(directory=guide_assets_root), name="guide-assets")
    app.include_router(api_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=settings.reload)
