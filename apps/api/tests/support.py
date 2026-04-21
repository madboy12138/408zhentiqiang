from __future__ import annotations

from copy import deepcopy
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from app.models import Question
from app.services.scoring_metadata_service import (
    default_result_view_key_for_question_type,
    default_rubric_template_key_for_question_type,
    default_scorer_key_for_question_type,
)

DEFAULT_EXAM_CODE = "408"


def build_question(
    *,
    question_uid: str,
    year: int,
    question_id: int,
    type: str,
    subject: str,
    title: str,
    stem: str,
    analysis: str,
    point_ids: list[str],
    options: list[dict],
    answer: str,
    sub_questions: list[dict],
    exam_code: str = DEFAULT_EXAM_CODE,
    score: int | None = None,
    grading_rubric: dict | None = None,
    grading_rubric_draft: dict | None = None,
    answer_type: str | None = None,
    question_type: str | None = None,
    scorer_key: str | None = None,
    rubric_template_key: str | None = None,
    rubric_template_version: str | None = None,
    result_view_key: str | None = None,
) -> Question:
    normalized_type = str(type or "").strip().lower()
    derived_score = score
    if derived_score is None:
        if normalized_type == "choice":
            derived_score = 2
        elif grading_rubric and grading_rubric.get("totalScore") not in (None, ""):
            derived_score = int(round(float(grading_rubric["totalScore"])))
        else:
            derived_score = 10

    resolved_answer_type = answer_type or ("single_choice" if normalized_type == "choice" else "structured_text")
    resolved_question_type = question_type or ("choice" if normalized_type == "choice" else "comprehensive")
    return Question(
        question_uid=question_uid,
        exam_code=exam_code,
        year=year,
        question_id=question_id,
        answer_type=resolved_answer_type,
        question_type=resolved_question_type,
        scorer_key=scorer_key or default_scorer_key_for_question_type(
            question_type_code=resolved_question_type,
            allowed_answer_types=[resolved_answer_type],
        ),
        rubric_template_key=rubric_template_key or default_rubric_template_key_for_question_type(
            question_type_code=resolved_question_type,
            allowed_answer_types=[resolved_answer_type],
        ),
        rubric_template_version=rubric_template_version or (
            "v1"
            if default_rubric_template_key_for_question_type(
                question_type_code=resolved_question_type,
                allowed_answer_types=[resolved_answer_type],
            )
            else ""
        ),
        result_view_key=result_view_key or default_result_view_key_for_question_type(
            question_type_code=resolved_question_type,
            allowed_answer_types=[resolved_answer_type],
        ),
        section=subject,
        score=int(derived_score),
        title=title,
        stem=stem,
        analysis=analysis,
        point_ids=point_ids,
        options=options,
        answer=answer,
        sub_questions=sub_questions,
        grading_rubric=grading_rubric or {},
        grading_rubric_draft=grading_rubric_draft or {},
    )


class ExamAwareClient:
    def __init__(self, client, *, exam_code: str = DEFAULT_EXAM_CODE) -> None:
        self._client = client
        self._exam_code = exam_code

    def close(self) -> None:
        self._client.close()

    def __getattr__(self, name):
        return getattr(self._client, name)

    def get(self, url: str, **kwargs):
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs):
        return self.request("POST", url, **kwargs)

    def put(self, url: str, **kwargs):
        return self.request("PUT", url, **kwargs)

    def delete(self, url: str, **kwargs):
        return self.request("DELETE", url, **kwargs)

    def request(self, method: str, url: str, **kwargs):
        resolved_url, resolved_kwargs = self._inject_exam_code(method.upper(), url, kwargs)
        return self._client.request(method, resolved_url, **resolved_kwargs)

    def _inject_exam_code(self, method: str, url: str, kwargs: dict) -> tuple[str, dict]:
        resolved_kwargs = deepcopy(kwargs)
        split_result = urlsplit(url)
        path = split_result.path

        should_add_query = False
        should_add_json_exam_code = False

        if "/questions" in path:
            should_add_query = True
            if path.endswith("/batch"):
                should_add_json_exam_code = True
        elif "/answers/submit" in path:
            should_add_json_exam_code = True
        elif "/answers/" in path:
            should_add_query = True
        elif "/stats/overview" in path:
            should_add_query = True
        elif "/wrong-book" in path:
            should_add_query = True
        elif "/errors" in path:
            should_add_query = True
        elif "/notes/upload-image" in path:
            should_add_query = False
        elif "/notes/search" in path:
            should_add_query = True
        elif path.rstrip("/").endswith("/notes"):
            should_add_query = True
        elif "/exams/streams/token" in path:
            should_add_json_exam_code = True
        elif "/exams/" in path:
            should_add_query = True
            if method == "POST" and path.endswith("/exams/sessions"):
                should_add_json_exam_code = True

        if should_add_query:
            params = dict(parse_qsl(split_result.query, keep_blank_values=True))
            params.update(dict(resolved_kwargs.get("params") or {}))
            params.setdefault("examCode", self._exam_code)
            resolved_kwargs["params"] = params
            url = urlunsplit((split_result.scheme, split_result.netloc, split_result.path, "", split_result.fragment))

        if should_add_json_exam_code:
            payload = dict(resolved_kwargs.get("json") or {})
            payload.setdefault("examCode", self._exam_code)
            resolved_kwargs["json"] = payload

        return url, resolved_kwargs
