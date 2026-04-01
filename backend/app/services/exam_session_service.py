"""Backward-compatible exam session service facade.

This module keeps the historical import path stable while the implementation
is organized under app.services.exams.
"""

from app.services.exams import (
    ExamSessionBundle,
    build_exam_detail_payload,
    create_exam_session,
    expire_session_if_needed,
    expire_user_in_progress_sessions,
    finalize_session,
    get_current_exam_session_payload,
    get_exam_session_detail_payload,
    list_exam_history_payload,
    load_session_bundle,
    normalize_choice_option_keys,
    resolve_session_item_or_404,
    resolve_session_or_404,
    save_exam_answer,
    score_question_item,
    submit_exam_session_payload,
)
