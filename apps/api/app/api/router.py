from fastapi import APIRouter

from app.api.v1.endpoints import (
    admin_auth,
    admin_authoring,
    answers,
    auth,
    countdown,
    errors,
    exams,
    health,
    questions,
    stats,
    wrong_book,
)

api_router = APIRouter()
api_router.include_router(health.router, tags=["health"])
api_router.include_router(auth.router, prefix="/auth", tags=["auth"])
api_router.include_router(admin_auth.router, prefix="/admin/auth", tags=["admin-auth"])
api_router.include_router(admin_authoring.router, prefix="/admin/authoring", tags=["admin-authoring"])
api_router.include_router(questions.router, prefix="/questions", tags=["questions"])
api_router.include_router(answers.router, prefix="/answers", tags=["answers"])
api_router.include_router(exams.router, prefix="/exams", tags=["exams"])
api_router.include_router(countdown.router, prefix="/countdown", tags=["countdown"])
api_router.include_router(wrong_book.router, prefix="/wrong-book", tags=["wrong-book"])
api_router.include_router(errors.router, prefix="/errors", tags=["errors"])
api_router.include_router(stats.router, prefix="/stats", tags=["stats"])
