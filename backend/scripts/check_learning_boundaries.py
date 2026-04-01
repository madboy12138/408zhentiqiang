from pathlib import Path
import re
import sys


BACKEND_ROOT = Path(__file__).resolve().parents[1]
ENDPOINT_ROOT = BACKEND_ROOT / "app" / "api" / "v1" / "endpoints"
SERVICES_ROOT = BACKEND_ROOT / "app" / "services"

LEARNING_ENDPOINTS = [
    "auth.py",
    "questions.py",
    "answers.py",
    "comments.py",
    "wrong_book.py",
    "stats.py",
    "exams.py",
]
ADMIN_ENDPOINTS = [
    "admin_authoring.py",
    "admin_guides.py",
    "admin_questions.py",
]

DB_CALL_PATTERN = re.compile(r"\bdb\.(commit|execute|scalar|scalars|refresh|add|delete|flush)\s*\(")
MODEL_IMPORT_PATTERN = re.compile(r"from\s+app\.models\s+import|import\s+app\.models")
HTTP_EXCEPTION_PATTERN = re.compile(r"\bHTTPException\b")


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def main() -> int:
    violations: list[str] = []

    for filename in [*LEARNING_ENDPOINTS, *ADMIN_ENDPOINTS]:
        path = ENDPOINT_ROOT / filename
        code = read_text(path)

        if MODEL_IMPORT_PATTERN.search(code):
            violations.append(f"{path.relative_to(BACKEND_ROOT)}: endpoint 不应直接依赖 models")
        if DB_CALL_PATTERN.search(code):
            violations.append(f"{path.relative_to(BACKEND_ROOT)}: endpoint 不应直接执行 DB 读写")

    for path in sorted(SERVICES_ROOT.glob("*.py")):
        code = read_text(path)
        if HTTP_EXCEPTION_PATTERN.search(code):
            violations.append(f"{path.relative_to(BACKEND_ROOT)}: service 不应直接使用 HTTPException")

    if violations:
        print("BACKEND_BOUNDARY_CHECK_FAILED")
        for violation in violations:
            print(violation)
        return 1

    print("BACKEND_BOUNDARY_CHECK_PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
