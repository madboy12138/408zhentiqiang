"""Central factory for :class:`~app.cards.contracts.CardOrigin` values.

Keeps the per-card-type origin semantics in one place so Generators stay
narrow and service layers only need to forward the upstream ids they already
hold. Follows decision A from the R3 kickoff: origin is a *data lineage*
breadcrumb (which upstream objects this card references), with a textual
``label`` as fallback for purely analytical triggers.
"""

from __future__ import annotations

from app.cards.contracts import CardOrigin, CardOriginRef


_REF_TYPE_DIAGNOSTIC = "diagnostic_test"
_REF_TYPE_STUDY_PLAN = "study_plan"
_REF_TYPE_PLAN_TASK = "plan_task"
_REF_TYPE_SESSION = "practice_session"
_REF_TYPE_WRONG_BOOK_ITEM = "wrong_book_item"
_REF_TYPE_SOURCE_CARD = "source_card"
_REF_TYPE_CONCEPT = "concept_point"


_MAX_REFS_BEFORE_ANALYTICAL = 3


def _ref(ref_type: str, ref_id: str | int | None, *, label: str | None = None, navigable: bool = False) -> CardOriginRef | None:
    if ref_id is None:
        return None
    resolved = str(ref_id).strip()
    if not resolved:
        return None
    return CardOriginRef(
        ref_type=ref_type,
        ref_id=resolved,
        label=label,
        navigable=navigable,
    )


def _collect(*refs: CardOriginRef | None) -> list[CardOriginRef]:
    return [ref for ref in refs if ref is not None]


class OriginAssembler:
    """Pure-function factory for CardOrigin values keyed by card type."""

    @staticmethod
    def for_plan(
        *,
        diagnostic_test_id: str | None = None,
        previous_plan_id: str | None = None,
        is_first_plan: bool = False,
    ) -> CardOrigin:
        refs = _collect(
            _ref(_REF_TYPE_DIAGNOSTIC, diagnostic_test_id, label="诊断结果", navigable=True),
            _ref(_REF_TYPE_STUDY_PLAN, previous_plan_id, label="上一版计划", navigable=True),
        )
        if refs:
            origin_type = "single" if len(refs) == 1 else "multi"
            return CardOrigin(type=origin_type, refs=refs, label=None)
        label = "首次学习计划" if is_first_plan else "Agent 推荐"
        return CardOrigin(type="analytical", refs=[], label=label)

    @staticmethod
    def for_question(
        *,
        session_id: str | None = None,
        plan_task_id: str | None = None,
        wrong_book_item_id: str | int | None = None,
        context: str | None = None,
    ) -> CardOrigin:
        if context == "review" and wrong_book_item_id is not None:
            ref = _ref(_REF_TYPE_WRONG_BOOK_ITEM, wrong_book_item_id, label="错题复习", navigable=True)
            if ref is not None:
                return CardOrigin(type="single", refs=[ref], label=None)
        refs = _collect(
            _ref(_REF_TYPE_SESSION, session_id, label="本次练习会话", navigable=True),
            _ref(_REF_TYPE_PLAN_TASK, plan_task_id, label="计划任务", navigable=True),
        )
        if refs:
            origin_type = "single" if len(refs) == 1 else "multi"
            return CardOrigin(type=origin_type, refs=refs, label=None)
        return CardOrigin(type="analytical", refs=[], label="Agent 推荐")

    @staticmethod
    def for_diagnostic() -> CardOrigin:
        return CardOrigin(type="analytical", refs=[], label="Onboarding 诊断")

    @staticmethod
    def for_session_summary(
        *,
        session_id: str | None = None,
        plan_task_id: str | None = None,
        mode: str | None = None,
    ) -> CardOrigin:
        refs = _collect(
            _ref(_REF_TYPE_SESSION, session_id, label="本次练习会话", navigable=True),
            _ref(_REF_TYPE_PLAN_TASK, plan_task_id, label="计划任务", navigable=True),
        )
        if refs:
            origin_type = "single" if len(refs) == 1 else "multi"
            return CardOrigin(type=origin_type, refs=refs, label=None)
        fallback_label = {
            "practice_summary": "练习回顾",
            "review_summary": "错题回顾",
        }.get(str(mode or ""), "会话回顾")
        return CardOrigin(type="analytical", refs=[], label=fallback_label)

    @staticmethod
    def for_concept_explanation(
        *,
        concept_point_id: str | None = None,
        source_card_id: str | None = None,
        trigger: str | None = None,
    ) -> CardOrigin:
        refs = _collect(
            _ref(_REF_TYPE_SOURCE_CARD, source_card_id, label="由另一张卡触发", navigable=True),
            _ref(_REF_TYPE_CONCEPT, concept_point_id, label="知识点", navigable=True),
        )
        if refs:
            origin_type = "single" if len(refs) == 1 else "multi"
            return CardOrigin(type=origin_type, refs=refs, label=None)
        label = {
            "inline_ask": "划选问 AI",
            "direct_request": "用户直接请求概念讲解",
            "related_practice": "Agent 推荐",
        }.get(str(trigger or ""), "用户直接请求概念讲解")
        return CardOrigin(type="analytical", refs=[], label=label)

    @staticmethod
    def for_wrong_book(
        *,
        due_item_ids: list[str | int] | None = None,
        due_today_count: int | None = None,
    ) -> CardOrigin:
        ids = [str(value) for value in (due_item_ids or []) if str(value).strip()]
        # due_today_count is the authoritative source; due_item_ids is only a refs
        # candidate that callers may truncate (e.g. LIMIT 3 query). Never infer the
        # branch from len(ids) alone.
        authoritative_count = int(due_today_count) if due_today_count is not None else len(ids)

        if authoritative_count <= 0:
            return CardOrigin(type="analytical", refs=[], label="错题本")

        if authoritative_count > _MAX_REFS_BEFORE_ANALYTICAL:
            return CardOrigin(
                type="analytical",
                refs=[],
                label=f"今日待复习 {authoritative_count} 条错题",
            )

        refs = _collect(
            *(
                _ref(_REF_TYPE_WRONG_BOOK_ITEM, item_id, label="错题", navigable=True)
                for item_id in ids[:authoritative_count]
            )
        )
        if not refs:
            return CardOrigin(
                type="analytical",
                refs=[],
                label=f"今日待复习 {authoritative_count} 条错题",
            )
        origin_type = "single" if len(refs) == 1 else "multi"
        return CardOrigin(type=origin_type, refs=refs, label=None)

    @staticmethod
    def for_retrospective(
        *,
        retrospective_id: str | None = None,
        session_ids: list[str | int] | None = None,
        plan_task_ids: list[str | int] | None = None,
    ) -> CardOrigin:
        session_refs = [
            _ref(_REF_TYPE_SESSION, sid, label="练习会话", navigable=True)
            for sid in (session_ids or [])
        ]
        task_refs = [
            _ref(_REF_TYPE_PLAN_TASK, tid, label="计划任务", navigable=True)
            for tid in (plan_task_ids or [])
        ]
        refs = _collect(*session_refs, *task_refs)
        if 0 < len(refs) <= _MAX_REFS_BEFORE_ANALYTICAL:
            origin_type = "single" if len(refs) == 1 else "multi"
            return CardOrigin(type=origin_type, refs=refs, label=None)
        if refs:
            return CardOrigin(
                type="analytical",
                refs=[],
                label=f"汇总今日 {len(refs)} 条学习记录",
            )
        return CardOrigin(type="analytical", refs=[], label="每日复盘")

    @staticmethod
    def for_self_assessment(*, source: str | None = None) -> CardOrigin:
        label = {
            "onboarding": "Onboarding 采集",
            "profile_update": "设置中主动更新",
        }.get(str(source or ""), "Onboarding 采集")
        return CardOrigin(type="analytical", refs=[], label=label)
