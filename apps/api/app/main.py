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
from app.core.exam_config import load_exam_definitions
from app.core.upload_paths import resolve_upload_route_prefix, resolve_upload_storage_root
from app.db.session import ensure_dev_data


@asynccontextmanager
async def lifespan(_: FastAPI):
    load_exam_definitions()
    ensure_dev_data()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title=settings.app_name, lifespan=lifespan)
    uploads_root = resolve_upload_storage_root(settings.upload_root)
    uploads_route_prefix = resolve_upload_route_prefix(settings.upload_root)
    question_assets_root = Path(settings.question_asset_root).resolve()
    guide_assets_root = Path(settings.guide_asset_root).resolve()
    user_notes_root = (uploads_root / settings.user_note_upload_dir).resolve()
    uploads_root.mkdir(parents=True, exist_ok=True)
    question_assets_root.mkdir(parents=True, exist_ok=True)
    guide_assets_root.mkdir(parents=True, exist_ok=True)
    user_notes_root.mkdir(parents=True, exist_ok=True)

    origins = [origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()]
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins or ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.mount(uploads_route_prefix, StaticFiles(directory=uploads_root), name="uploads")
    app.mount("/question-assets", StaticFiles(directory=question_assets_root), name="question-assets")
    app.mount("/guide-assets", StaticFiles(directory=guide_assets_root), name="guide-assets")
    app.mount(f"/{settings.user_note_upload_dir}", StaticFiles(directory=user_notes_root), name="user-notes")
    app.include_router(api_router, prefix=settings.api_v1_prefix)
    return app


app = create_app()


if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host=settings.host, port=settings.port, reload=settings.reload)
