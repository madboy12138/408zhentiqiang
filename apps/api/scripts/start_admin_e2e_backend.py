from __future__ import annotations

import argparse
import os
import re
import shutil
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[3]
BACKEND_ROOT = REPO_ROOT / "apps" / "api"
BASE_RUNTIME_ROOT = REPO_ROOT / "artifacts" / "admin-e2e-runtime"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Start an isolated backend for admin Playwright E2E tests.")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument(
        "--prepare-only",
        action="store_true",
        help="Prepare the isolated runtime and database, then exit without starting uvicorn.",
    )
    parser.add_argument(
        "--runtime-id",
        default=None,
        help="Optional runtime directory id. Defaults to the backend port to avoid concurrent E2E runs sharing SQLite files.",
    )
    return parser.parse_args()


def normalize_runtime_id(raw_runtime_id: str) -> str:
    normalized = re.sub(r"[^A-Za-z0-9_.-]+", "-", raw_runtime_id.strip()).strip(".-")
    return normalized or "default"


def resolve_runtime_root(args: argparse.Namespace) -> Path:
    override_root = os.environ.get("ADMIN_E2E_RUNTIME_ROOT")
    if override_root:
        return Path(override_root).resolve()

    backend_port = os.environ.get("PLAYWRIGHT_BACKEND_PORT") or str(args.port)
    runtime_id = args.runtime_id or os.environ.get("ADMIN_E2E_RUNTIME_ID") or f"port-{backend_port}"
    return BASE_RUNTIME_ROOT / normalize_runtime_id(runtime_id)


def reset_runtime_root(runtime_root: Path) -> None:
    if runtime_root.exists():
        shutil.rmtree(runtime_root)
    runtime_root.mkdir(parents=True, exist_ok=True)


def copy_tree(source: Path, target: Path) -> None:
    if target.exists():
        shutil.rmtree(target)
    if source.exists():
        shutil.copytree(source, target)
    else:
        target.mkdir(parents=True, exist_ok=True)


def configure_environment(runtime_root: Path) -> dict[str, Path]:
    runtime_paths = {
        "question_content_root": runtime_root / "content" / "questions",
        "guide_content_root": runtime_root / "content" / "guides",
        "question_asset_root": runtime_root / "assets" / "question-assets",
        "guide_asset_root": runtime_root / "assets" / "guide-assets",
        "upload_root": runtime_root / "uploads",
        "database_path": runtime_root / "admin-e2e.db",
    }

    copy_tree(REPO_ROOT / "content" / "questions", runtime_paths["question_content_root"])
    copy_tree(REPO_ROOT / "content" / "guides", runtime_paths["guide_content_root"])
    copy_tree(REPO_ROOT / "assets" / "question-assets", runtime_paths["question_asset_root"])
    copy_tree(REPO_ROOT / "assets" / "guide-assets", runtime_paths["guide_asset_root"])
    runtime_paths["upload_root"].mkdir(parents=True, exist_ok=True)

    os.environ["ENV"] = "dev"
    os.environ["RELOAD"] = "false"
    os.environ["DATABASE_URL"] = f"sqlite:///{runtime_paths['database_path'].as_posix()}"
    os.environ["QUESTION_CONTENT_ROOT"] = str(runtime_paths["question_content_root"])
    os.environ["GUIDE_CONTENT_ROOT"] = str(runtime_paths["guide_content_root"])
    os.environ["QUESTION_ASSET_ROOT"] = str(runtime_paths["question_asset_root"])
    os.environ["GUIDE_ASSET_ROOT"] = str(runtime_paths["guide_asset_root"])
    os.environ["UPLOAD_ROOT"] = str(runtime_paths["upload_root"])

    return runtime_paths


def bootstrap_database(question_source_root: Path) -> None:
    if str(BACKEND_ROOT) not in sys.path:
        sys.path.insert(0, str(BACKEND_ROOT))

    from app.db.bootstrap import create_all_tables
    from app.db.runtime import SessionLocal, engine
    from app.db.seed import seed_dev_admin
    from scripts.import_questions import collect_questions, import_questions

    create_all_tables(engine)
    seed_dev_admin(engine=engine, session_factory=SessionLocal)

    rows = collect_questions(question_source_root)
    import_questions(rows, replace=True)


def main() -> None:
    args = parse_args()
    runtime_root = resolve_runtime_root(args)
    reset_runtime_root(runtime_root)
    runtime_paths = configure_environment(runtime_root)
    bootstrap_database(runtime_paths["question_content_root"])

    if args.prepare_only:
        print(f"[admin-e2e-backend] runtime prepared at {runtime_root}")
        return

    from app.main import app
    import uvicorn

    uvicorn.run(app, host=args.host, port=args.port, reload=False)


if __name__ == "__main__":
    main()
