from pathlib import Path


backend_root = Path(__file__).resolve().parents[2]


def resolve_upload_storage_root(upload_root: str) -> Path:
    root = Path(str(upload_root or "uploads").strip() or "uploads")
    if root.is_absolute():
        return root.resolve()
    return (backend_root / root).resolve()


def resolve_upload_route_prefix(upload_root: str) -> str:
    raw_root = str(upload_root or "uploads").strip() or "uploads"
    root_path = Path(raw_root)

    if root_path.is_absolute():
        route_root = root_path.name or "uploads"
    else:
        route_root = raw_root.replace("\\", "/").strip("/") or "uploads"

    return f"/{route_root.strip('/')}"
