"""模考结果页与复盘页服务。

这里把已结束考试整理成结果页和复盘页需要的 payload，并根据复盘 scope
筛选题目范围。核心区别是：结果页看全量总结，复盘页看可复盘集合。
"""

from __future__ import annotations

from collections import defaultdict

from sqlalchemy.orm import Session

from app.models import ExamSession, User
from app.services.exam_serializers import SUBJECT_LABELS, serialize_exam_review_item, serialize_exam_session
from app.services.exam_session_service import load_session_bundle, resolve_session_or_404
from app.services.service_errors import ConflictError, ValidationError


ALLOWED_REVIEW_SCOPES = {"reviewable", "all", "wrong_only"}


def normalize_review_scope(scope: str | None) -> str:
    """归一化复盘范围，默认 reviewable。"""
    normalized_scope = str(scope or "").strip() or "reviewable"
    if normalized_scope not in ALLOWED_REVIEW_SCOPES:
        raise ValidationError("复盘视图无效")
    return normalized_scope


def get_reviewable_exam_items(
    db: Session,
    session: ExamSession,
    scope: str = "reviewable",
) -> tuple[list[dict], dict]:
    normalized_scope = normalize_review_scope(scope)
    bundle = load_session_bundle(db, session)

    payload_items: list[dict] = []
    for item in bundle.items:
        question = bundle.question_map.get(item.question_uid)
        if not question:
            continue

        answer = bundle.answer_map.get(item.question_uid)
        include_item = True

        if question.type == "choice":
            # 客观题在 reviewable / wrong_only 下都只看“做错或未答”的题；
            # all 才会把整张卷子完整放出来。
            is_correct = bool(answer and answer.is_correct)
            if normalized_scope in {"wrong_only", "reviewable"}:
                include_item = not is_correct
        elif normalized_scope == "wrong_only":
            # 主观题没有自动判错语义，因此 wrong_only 视图不展示主观题。
            include_item = False

        if include_item:
            payload_items.append(serialize_exam_review_item(question, answer))

    return payload_items, {"totalReviewItems": len(payload_items)}


def build_exam_result_payload(db: Session, session: ExamSession) -> dict:
    bundle = load_session_bundle(db, session)
    subject_summary: dict[str, dict] = defaultdict(
        lambda: {"subject": "", "label": "", "correct": 0, "submitted": 0, "total": 0}
    )
    objective_items: list[dict] = []
    wrong_items: list[dict] = []
    subjective_items: list[dict] = []
    subjective_pending_count = 0
    objective_count = 0
    correct_count = 0

    for item in bundle.items:
        question = bundle.question_map.get(item.question_uid)
        if not question:
            continue

        answer = bundle.answer_map.get(item.question_uid)
        bucket = subject_summary[question.subject]
        bucket["subject"] = question.subject
        bucket["label"] = SUBJECT_LABELS.get(question.subject, question.subject.upper())
        bucket["total"] += 1

        if question.type == "choice":
            # 结果页里客观题既要生成逐题列表，也要同步累加分科统计和错题列表。
            objective_count += 1
            if answer and answer.selected_option:
                bucket["submitted"] += 1

            status = "correct" if answer and answer.is_correct else ("wrong" if answer and answer.selected_option else "unanswered")
            objective_items.append(
                {
                    "questionUid": item.question_uid,
                    "year": item.year,
                    "questionId": item.question_id,
                    "subject": question.subject,
                    "subjectLabel": SUBJECT_LABELS.get(question.subject, question.subject.upper()),
                    "title": question.title,
                    "selectedOption": answer.selected_option if answer else "",
                    "correctAnswer": question.answer,
                    "status": status,
                }
            )

            if answer and answer.is_correct:
                bucket["correct"] += 1
                correct_count += 1
            else:
                wrong_items.append(
                    {
                        "questionUid": item.question_uid,
                        "year": item.year,
                        "questionId": item.question_id,
                        "subject": question.subject,
                        "title": question.title,
                        "selectedOption": answer.selected_option if answer else "",
                        "correctAnswer": question.answer,
                    }
                )
            continue

        if answer and answer.subjective_answer:
            bucket["submitted"] += 1
        # 主观题当前只有“是否作答”语义，没有自动判分，因此都计入待人工复盘数量。
        subjective_pending_count += 1
        subjective_items.append(
            {
                "questionUid": item.question_uid,
                "year": item.year,
                "questionId": item.question_id,
                "subject": question.subject,
                "subjectLabel": SUBJECT_LABELS.get(question.subject, question.subject.upper()),
                "title": question.title,
                "subjectiveAnswer": answer.subjective_answer if answer else "",
            }
        )

    summary = {
        "objectiveAccuracy": round((correct_count / objective_count) * 100, 1) if objective_count else 0,
        "subjectivePendingCount": subjective_pending_count,
        "reviewableCount": len(wrong_items) + len(subjective_items),
    }

    return {
        "session": serialize_exam_session(session),
        "summary": summary,
        "subjects": list(subject_summary.values()),
        "objectiveItems": objective_items,
        "wrongItems": wrong_items,
        "subjectiveItems": subjective_items,
    }


def get_exam_result_payload_for_user(db: Session, *, user: User, session_id: int) -> dict:
    session = resolve_session_or_404(db, session_id, user)
    if session.status == "in_progress":
        raise ConflictError("考试尚未交卷")
    return build_exam_result_payload(db, session)


def get_exam_review_payload_for_user(db: Session, *, user: User, session_id: int, scope: str) -> dict:
    session = resolve_session_or_404(db, session_id, user)
    if session.status == "in_progress":
        raise ConflictError("考试尚未交卷，暂不能复盘")

    items, summary = get_reviewable_exam_items(db, session, scope=scope)
    return {
        "session": serialize_exam_session(session),
        "summary": summary,
        "items": items,
    }
