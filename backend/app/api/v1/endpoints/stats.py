from fastapi import APIRouter

router = APIRouter()


@router.get("/overview")
def overview_stats() -> dict:
    return {
        "message": "TODO: overview stats",
        "data": {
            "totalQuestions": 0,
            "submittedQuestions": 0,
            "wrongCollected": 0,
        },
    }
