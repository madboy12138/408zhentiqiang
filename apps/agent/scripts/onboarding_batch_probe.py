from __future__ import annotations

# ruff: noqa: E402

import argparse
import asyncio
import json
import os
import random
import re
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Callable
from uuid import UUID, uuid4

from sqlalchemy import create_engine, event, inspect, select, text
from sqlalchemy.orm import sessionmaker


AGENT_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = AGENT_ROOT.parents[1]
if str(AGENT_ROOT) not in sys.path:
    sys.path.insert(0, str(AGENT_ROOT))

from app.core.config import (
    AGENT_CONVERSATION_TASK,
    AGENT_DEFAULT_TASK,
    AGENT_GENERATOR_TASK,
    AGENT_ROUTER_TASK,
    llm_task_config,
    llm_task_model,
    reload_llm_settings,
    settings,
)
from app.db.base import Base
from app.db.bootstrap import load_model_modules
from app.models import Message, PlanGeneration, PlanTask, SelfAssessment, StudyPlan, Thread, UserProfile
from app.services import background_tasks, deepseek
from app.services.thread_service import create_or_get_thread, ensure_initial_home_messages
from app.services.inline.thread_io import write_user_message
from zhentiqiang_llm import task_env_prefix
from app.services.onboarding.state import load_state
from app.services.onboarding_service import derive_onboarding_stage


DEFAULT_MODEL = "qwen/qwen3-coder-30b-a3b-instruct"
DEFAULT_BASE_URL = "https://openrouter.ai/api/v1"
DEFAULT_SEED = 408
DEFAULT_CASE_COUNT = 30
OUTPUT_ROOT = REPO_ROOT / "output" / "onboarding-batch"
API_KEY_PATTERN = re.compile(r"\b(?:sk-or-v1-|sk-)[A-Za-z0-9_-]{16,}\b")

DIAGNOSTIC_SEED_ROWS = [
    ("q_db0fa589c7064116b7e5b751f97c8778", "DS", "A", ["408-DS-2-1"]),
    ("q_36e8a53e470e45dd9d2d438fb8554271", "DS", "C", ["408-DS-4-2"]),
    ("q_fabd5e15eae44e69bf9603bca8adbb2b", "CO", "C", ["408-CO-1-1"]),
    ("q_7dcfd0c42a2241139b327bd5b3336c2c", "CO", "B", ["408-CO-2-2"]),
    ("q_8b959a723e1a414397495730845a9bd0", "OS", "C", ["408-OS-1-1"]),
    ("q_9d6a89f8ba5842b19a078367dbfd6dea", "OS", "A", ["408-OS-2-4"]),
    ("q_c7b4f0dcb6a04123965eacfbc13e3234", "CN", "B", ["408-CN-1-1"]),
    ("q_133427bd4ee641f1a9e912bb457d39e5", "CN", "B", ["408-CN-3-2"]),
]

SECTION_NAMES = {"DS": "数据结构", "CO": "计组", "OS": "操作系统", "CN": "计算机网络"}
LEVEL_TEXT = {
    "none": ["完全没学", "零基础", "没碰过"],
    "basic": ["基础一般", "知道一点", "刚过一遍"],
    "intermediate": ["学过但不稳", "有印象", "中等水平"],
    "advanced": ["比较熟", "相对稳", "基础不错"],
}
SECTION_LEVEL_SETS = [
    {"DS": "basic", "CO": "none", "OS": "basic", "CN": "intermediate"},
    {"DS": "none", "CO": "basic", "OS": "basic", "CN": "none"},
    {"DS": "intermediate", "CO": "basic", "OS": "none", "CN": "basic"},
    {"DS": "basic", "CO": "intermediate", "OS": "basic", "CN": "advanced"},
    {"DS": "none", "CO": "none", "OS": "basic", "CN": "basic"},
    {"DS": "advanced", "CO": "basic", "OS": "intermediate", "CN": "basic"},
]
TIME_SETS = [
    (60, 120, "工作日 1 小时，周末 2 小时"),
    (90, 180, "平时 90 分钟，周末 3 小时"),
    (120, 240, "工作日 2 小时，周末 4 小时"),
    (75, 150, "下班后 75 分钟，周末大概 150 分钟"),
    (180, 300, "平时 3 小时，周末 5 小时"),
]
MODE_SETS = [
    ("sequential", "DS", "想一门一门攻，先数据结构"),
    ("sequential", "CO", "一门一门来，先补计组"),
    ("parallel", None, "几门同时学，不想只盯一科"),
    ("sequential", "OS", "你按顺序安排吧，操作系统可以先补"),
]
PLAN_INTENTS = [
    "先不做诊断，直接生成计划。",
    "我想直接看计划。",
    "诊断先跳过，给我 PlanCard。",
    "这些信息够的话，直接安排本周计划。",
]


@dataclass(frozen=True)
class OnboardingCase:
    case_id: str
    category: str
    persona: dict[str, Any]
    turns: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class TurnRecord:
    index: int
    user_text: str
    duration_ms: int
    new_messages: list[dict[str, Any]]
    snapshot: dict[str, Any]


@dataclass
class CaseResult:
    case_id: str
    category: str
    status: str
    duration_ms: int
    user_id: int
    thread_id: str | None
    turns: list[TurnRecord] = field(default_factory=list)
    final: dict[str, Any] = field(default_factory=dict)
    error: str | None = None

    def to_dict(self) -> dict[str, Any]:
        value = asdict(self)
        return redact_secrets(value)


@dataclass(frozen=True)
class BatchConfig:
    case_count: int
    seed: int
    model: str
    base_url: str
    output_dir: Path
    db_path: Path
    keep_db: bool
    skip_preflight: bool
    preflight_only: bool
    onboarding_timeout_seconds: int
    plan_timeout_seconds: int


def redact_secrets(value: Any) -> Any:
    if isinstance(value, str):
        return API_KEY_PATTERN.sub("<redacted_api_key>", value)
    if isinstance(value, list):
        return [redact_secrets(item) for item in value]
    if isinstance(value, tuple):
        return tuple(redact_secrets(item) for item in value)
    if isinstance(value, dict):
        return {str(key): redact_secrets(item) for key, item in value.items()}
    return value


def _section_text(levels: dict[str, str], rng: random.Random) -> str:
    parts = []
    for section, level in levels.items():
        parts.append(f"{SECTION_NAMES[section]}{rng.choice(LEVEL_TEXT[level])}")
    return "，".join(parts)


def _persona(rng: random.Random) -> dict[str, Any]:
    levels = dict(rng.choice(SECTION_LEVEL_SETS))
    weekday, weekend, time_text = rng.choice(TIME_SETS)
    mode, primary, mode_text = rng.choice(MODE_SETS)
    exam_year = rng.choice([2027, 2028])
    return {
        "exam_year": exam_year,
        "sections": levels,
        "daily_minutes_weekday": weekday,
        "daily_minutes_weekend": weekend,
        "time_text": time_text,
        "learning_mode": mode,
        "primary_subject": primary,
        "mode_text": mode_text,
    }


def _normal_turns(persona: dict[str, Any], rng: random.Random) -> list[str]:
    section_text = _section_text(persona["sections"], rng)
    plan_intent = rng.choice(PLAN_INTENTS)
    if rng.random() < 0.45:
        return [
            (
                f"我准备 {persona['exam_year']} 年考 408，{section_text}；"
                f"{persona['time_text']}；{persona['mode_text']}。{plan_intent}"
            )
        ]
    return [
        f"我准备 {persona['exam_year']} 年考 408，{section_text}。",
        persona["time_text"],
        f"{persona['mode_text']}。{plan_intent}",
    ]


def _fuzzy_turns(persona: dict[str, Any], rng: random.Random) -> list[str]:
    plan_intent = rng.choice(PLAN_INTENTS)
    openings = [
        "408 四门都不太稳，数据结构可能最弱。",
        "我基础比较散，计组和操作系统都忘得差不多了。",
        "四门课大概都只学过一点，网络稍微好些。",
        "本科上过这些课，但现在只记得大概。",
    ]
    times = [
        "每天大概一两个小时，周末能多一点。",
        "工作日晚上可以学一会儿，周末半天左右。",
        persona["time_text"],
    ]
    modes = [
        "节奏你帮我定。",
        "学习顺序我没有偏好，你按弱项安排。",
        persona["mode_text"],
    ]
    return [
        rng.choice(openings),
        rng.choice(times),
        f"{modes[rng.randrange(len(modes))]} 我是 {persona['exam_year']} 年考。{plan_intent}",
    ]


def _correction_turns(persona: dict[str, Any], rng: random.Random) -> list[str]:
    section_text = _section_text(persona["sections"], rng)
    wrong_year = 2026 if persona["exam_year"] != 2026 else 2027
    plan_intent = rng.choice(PLAN_INTENTS)
    return [
        f"我好像是 {wrong_year} 年考 408，{section_text}，每天半小时吧。",
        f"更正一下，是 {persona['exam_year']} 年考。{persona['time_text']}。",
        f"{persona['mode_text']}。{plan_intent}",
    ]


def _detour_turns(persona: dict[str, Any], rng: random.Random) -> list[str]:
    section_text = _section_text(persona["sections"], rng)
    detours = [
        "你为什么一定要先问基础？",
        "你能先讲讲 408 怎么复习吗？",
        "我不想做诊断，能不能直接规划？",
        "先别问太多，我只想知道今天该学什么。",
    ]
    plan_intent = rng.choice(PLAN_INTENTS)
    return [
        rng.choice(detours),
        f"信息我补一下：{persona['exam_year']} 年 408，{section_text}；{persona['time_text']}。",
        f"{persona['mode_text']}。{plan_intent}",
    ]


def generate_cases(count: int = DEFAULT_CASE_COUNT, seed: int = DEFAULT_SEED) -> list[OnboardingCase]:
    rng = random.Random(seed)
    cases: list[OnboardingCase] = []
    categories = (
        ["normal"] * 12
        + ["fuzzy"] * 8
        + ["correction"] * 5
        + ["detour"] * 5
    )
    builders: dict[str, Callable[[dict[str, Any], random.Random], list[str]]] = {
        "normal": _normal_turns,
        "fuzzy": _fuzzy_turns,
        "correction": _correction_turns,
        "detour": _detour_turns,
    }
    while len(categories) < count:
        categories.extend(["normal", "fuzzy", "correction", "detour"])

    for index, category in enumerate(categories[:count], start=1):
        persona = _persona(rng)
        turns = builders[category](persona, rng)
        cases.append(
            OnboardingCase(
                case_id=f"{category}_{index:03d}",
                category=category,
                persona=persona,
                turns=turns,
            )
        )
    return cases


def configure_openrouter(config: BatchConfig, *, require_api_key: bool = True) -> None:
    from app.services.plan import llm as plan_llm

    api_key_env_name = "LLM_AGENT_DEFAULT_API_KEY"
    api_key = os.environ.get(api_key_env_name, "").strip() or llm_task_config(AGENT_DEFAULT_TASK).api_key.strip()
    if require_api_key and not api_key:
        raise RuntimeError(f"{api_key_env_name} is required")

    for task in (AGENT_DEFAULT_TASK, AGENT_ROUTER_TASK, AGENT_GENERATOR_TASK, AGENT_CONVERSATION_TASK):
        prefix = task_env_prefix(task)
        os.environ[f"{prefix}_API_KEY"] = api_key
        os.environ[f"{prefix}_BASE_URL"] = config.base_url.rstrip("/")
        os.environ[f"{prefix}_MODEL"] = config.model
    settings.onboarding_dialog_llm_timeout_seconds = config.onboarding_timeout_seconds
    settings.llm_plan_timeout_seconds = config.plan_timeout_seconds
    reload_llm_settings(env_file=None, dotenv_overrides_env=False)
    plan_llm.PLAN_THINKING_DISABLED = None


async def preflight_openrouter() -> dict[str, Any]:
    from app.core.config import llm_task_config

    started = time.perf_counter()
    harvest_task = "agent.harvest"
    harvest_config = llm_task_config(harvest_task)
    if not harvest_config.api_key.strip():
        raise RuntimeError("LLM_AGENT_HARVEST_API_KEY or LLM_AGENT_DEFAULT_API_KEY is required")

    json_result = await deepseek.chat_completion_json(
        messages=[
            {"role": "system", "content": "Return strict JSON only."},
            {"role": "user", "content": 'Return {"ok": true}.'},
        ],
        timeout_seconds=20,
        temperature=0,
    )
    tool_call = await deepseek.request_tool_completion(
        messages=[
            {"role": "system", "content": "Call the provided tool with ok=true."},
            {"role": "user", "content": "Run the probe."},
        ],
        tools=[
            {
                "type": "function",
                "function": {
                    "name": "submit_probe",
                    "description": "Submit probe result.",
                    "parameters": {
                        "type": "object",
                        "required": ["ok"],
                        "properties": {"ok": {"type": "boolean"}},
                        "additionalProperties": False,
                    },
                },
            }
        ],
        tool_choice={"type": "function", "function": {"name": "submit_probe"}},
        timeout_seconds=20,
        temperature=0,
        model=llm_task_model(AGENT_GENERATOR_TASK),
        task=AGENT_GENERATOR_TASK,
    )
    harvest_json_result = await deepseek.chat_completion_json(
        messages=[
            {"role": "system", "content": "Return strict JSON only."},
            {"role": "user", "content": 'Return {"candidate_slots": []}.'},
        ],
        timeout_seconds=20,
        temperature=0,
        task=harvest_task,
    )
    return {
        "status": "passed",
        "duration_ms": int((time.perf_counter() - started) * 1000),
        "json_ok": bool(json_result.get("ok")),
        "harvest_json_ok": isinstance(harvest_json_result.get("candidate_slots"), list),
        "tool_name": tool_call.name,
        "tool_args": tool_call.arguments,
    }


def _build_temp_session_factory(db_path: Path):
    engine = create_engine(
        f"sqlite:///{db_path.as_posix()}",
        connect_args={"check_same_thread": False, "timeout": 30},
        future=True,
    ).execution_options(schema_translate_map={"kaoyan_agent": None, "public": None})

    @event.listens_for(engine, "connect")
    def _sqlite_pragma(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.close()

    load_model_modules()
    Base.metadata.create_all(bind=engine)
    return engine, sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def _insert_seed_user(db, *, user_id: int, account: str) -> None:
    bind = db.get_bind()
    schema = "public" if bind.dialect.name == "postgresql" else None
    columns = {column["name"] for column in inspect(bind).get_columns("users", schema=schema)}
    values: dict[str, Any] = {"id": user_id, "account": account}
    if "email" in columns:
        values["email"] = None
    if "created_at" in columns:
        values["created_at"] = datetime.now(UTC)
    column_clause = ", ".join(values)
    param_clause = ", ".join(f":{key}" for key in values)
    table_name = "public.users" if schema else "users"
    db.execute(text(f"INSERT INTO {table_name} ({column_clause}) VALUES ({param_clause})"), values)


def _seed_diagnostic_questions(db) -> None:
    for index, (question_uid, section, answer, point_ids) in enumerate(DIAGNOSTIC_SEED_ROWS, start=1):
        db.execute(
            text(
                """
                INSERT INTO questions (
                    id, question_uid, exam_code, year, question_id, answer_type, question_type,
                    scorer_key, rubric_template_key, rubric_template_version, result_view_key,
                    section, score, title, stem, analysis, point_ids, options, answer,
                    sub_questions, grading_rubric, grading_rubric_draft, created_at, updated_at
                )
                VALUES (
                    :id, :question_uid, '408', 2026, :question_id, 'single_choice', 'choice',
                    '', '', '', '', :section, 2, :title, :stem, '', :point_ids, :options, :answer,
                    '[]', '{}', '{}', CURRENT_TIMESTAMP, CURRENT_TIMESTAMP
                )
                """
            ),
            {
                "id": index,
                "question_uid": question_uid,
                "question_id": index,
                "section": section.lower(),
                "title": f"{section} 诊断题 {index}",
                "stem": f"{section} 诊断题干 {index}",
                "point_ids": json.dumps(point_ids, ensure_ascii=False),
                "options": json.dumps(
                    [
                        {"key": "A", "text": "选项 A"},
                        {"key": "B", "text": "选项 B"},
                        {"key": "C", "text": "选项 C"},
                        {"key": "D", "text": "选项 D"},
                    ],
                    ensure_ascii=False,
                ),
                "answer": answer,
            },
        )


def seed_batch_database(SessionLocal, *, user_count: int, run_id: str) -> list[int]:
    user_ids: list[int] = []
    with SessionLocal() as db:
        _seed_diagnostic_questions(db)
        base_id = 900_000
        for index in range(1, user_count + 1):
            user_id = base_id + index
            user_ids.append(user_id)
            _insert_seed_user(db, user_id=user_id, account=f"onboarding_batch_{run_id}_{index}")
        db.commit()
    return user_ids


def patch_session_factory(SessionLocal) -> None:
    from app.db import session as db_session
    from app.services.onboarding import runner as onboarding_runner
    from app.services.plan import llm as plan_llm
    from app.services.plan import orchestrator as plan_orchestrator

    db_session.SessionLocal = SessionLocal
    onboarding_runner.SessionLocal = SessionLocal
    plan_llm.SessionLocal = SessionLocal
    plan_orchestrator.SessionLocal = SessionLocal


def _message_part_summary(part: dict[str, Any]) -> dict[str, Any]:
    if part.get("type") == "text":
        return {"type": "text", "text": str(part.get("text") or "")}
    if part.get("type") != "card":
        return dict(part)
    card_type = str(part.get("card_type") or "")
    summary = {
        "type": "card",
        "card_type": card_type,
        "card_id": part.get("card_id"),
        "state": part.get("state"),
    }
    payload = part.get("payload") if isinstance(part.get("payload"), dict) else {}
    if card_type == "plan_card":
        tasks = payload.get("tasks") if isinstance(payload.get("tasks"), list) else []
        summary["payload"] = {
            "plan_id": payload.get("plan_id"),
            "generation_id": payload.get("generation_id"),
            "confidence_level": payload.get("confidence_level"),
            "valid_from": payload.get("valid_from"),
            "valid_to": payload.get("valid_to"),
            "task_count": len(tasks),
            "tasks": [
                {
                    "date": task.get("date"),
                    "section": task.get("section"),
                    "task_type": task.get("task_type"),
                    "title": task.get("title"),
                    "estimated_minutes": task.get("estimated_minutes"),
                }
                for task in tasks
                if isinstance(task, dict)
            ],
            "error": payload.get("error"),
        }
    return summary


def _message_to_dict(message: Message) -> dict[str, Any]:
    return {
        "id": str(message.id),
        "role": message.role,
        "created_at": message.created_at.isoformat() if message.created_at else None,
        "content": [
            _message_part_summary(part)
            for part in (message.content or [])
            if isinstance(part, dict)
        ],
    }


def _messages_after(SessionLocal, *, thread_id: str, offset: int) -> list[dict[str, Any]]:
    with SessionLocal() as db:
        rows = db.scalars(
            select(Message)
            .where(Message.thread_id == UUID(str(thread_id)))
            .order_by(Message.created_at.asc(), Message.id.asc())
        ).all()
        return [_message_to_dict(row) for row in rows[offset:]]


def _message_count(SessionLocal, *, thread_id: str) -> int:
    with SessionLocal() as db:
        rows = db.scalars(select(Message.id).where(Message.thread_id == UUID(str(thread_id)))).all()
        return len(rows)


def _latest_plan_card(db, *, user_id: int) -> dict[str, Any] | None:
    rows = db.scalars(
        select(Message).where(Message.user_id == user_id).order_by(Message.created_at.asc(), Message.id.asc())
    ).all()
    latest: dict[str, Any] | None = None
    for message in rows:
        for part in message.content or []:
            if isinstance(part, dict) and part.get("type") == "card" and part.get("card_type") == "plan_card":
                latest = part
    return latest


def _case_snapshot(SessionLocal, *, user_id: int) -> dict[str, Any]:
    with SessionLocal() as db:
        fsm_state = load_state(db, user_id=user_id)
        product_stage = derive_onboarding_stage(db, user_id=user_id)
        profile = db.get(UserProfile, user_id)
        assessments = db.scalars(
            select(SelfAssessment).where(SelfAssessment.user_id == user_id).order_by(SelfAssessment.section.asc())
        ).all()
        generation = db.scalars(
            select(PlanGeneration)
            .where(PlanGeneration.user_id == user_id)
            .order_by(PlanGeneration.created_at.desc(), PlanGeneration.id.desc())
        ).first()
        plan = db.scalars(
            select(StudyPlan)
            .where(StudyPlan.user_id == user_id)
            .order_by(StudyPlan.generated_at.desc(), StudyPlan.id.desc())
        ).first()
        tasks = []
        if plan is not None:
            tasks = db.scalars(
                select(PlanTask).where(PlanTask.plan_id == plan.id).order_by(PlanTask.sort_order.asc())
            ).all()
        plan_card = _latest_plan_card(db, user_id=user_id)
        return {
            "fsm_stage": fsm_state.current_stage.value,
            "product_stage": product_stage.name,
            "profile": {
                "daily_minutes_weekday": profile.daily_minutes_weekday if profile else None,
                "daily_minutes_weekend": profile.daily_minutes_weekend if profile else None,
                "learning_mode": profile.learning_mode if profile else None,
                "primary_subject": profile.primary_subject if profile else None,
                "exam_year": profile.exam_year if profile else None,
                "onboarding_meta": profile.onboarding_meta if profile else None,
            },
            "self_assessment": [
                {"section": row.section, "level": row.self_level, "notes": row.notes}
                for row in assessments
            ],
            "plan_generation": {
                "id": str(generation.id) if generation else None,
                "status": generation.status if generation else None,
                "model": generation.model if generation else None,
                "error_code": generation.error_code if generation else None,
                "error_message": generation.error_message if generation else None,
            },
            "study_plan": {
                "id": str(plan.id) if plan else None,
                "is_active": bool(plan.is_active) if plan else False,
                "valid_from": plan.valid_from.isoformat() if plan else None,
                "valid_to": plan.valid_to.isoformat() if plan else None,
                "task_count": len(tasks),
            },
            "plan_card": _message_part_summary(plan_card) if plan_card else None,
        }


def _is_passed(snapshot: dict[str, Any]) -> bool:
    plan = snapshot.get("study_plan") if isinstance(snapshot.get("study_plan"), dict) else {}
    card = snapshot.get("plan_card") if isinstance(snapshot.get("plan_card"), dict) else {}
    payload = card.get("payload") if isinstance(card.get("payload"), dict) else {}
    generation = snapshot.get("plan_generation") if isinstance(snapshot.get("plan_generation"), dict) else {}
    return (
        generation.get("status") == "succeeded"
        and bool(plan.get("id"))
        and int(plan.get("task_count") or 0) >= 5
        and card.get("state") == "active"
        and bool(payload.get("plan_id"))
    )


def _create_home_thread(SessionLocal, *, user_id: int) -> str:
    with SessionLocal() as db:
        thread = create_or_get_thread(db, user_id=user_id, kind="home")
        thread_id = str(thread.id)
    with SessionLocal() as db:
        thread = db.scalar(select(Thread).where(Thread.id == UUID(thread_id), Thread.user_id == user_id))
        ensure_initial_home_messages(db, thread=thread)
        db.commit()
    return thread_id


def _write_user_turn(SessionLocal, *, thread_id: str, user_id: int, text_value: str) -> str:
    with SessionLocal() as db:
        thread = db.scalar(
            select(Thread).where(Thread.id == UUID(str(thread_id)), Thread.user_id == user_id).with_for_update()
        )
        message = write_user_message(
            db,
            thread=thread,
            text=text_value,
            context_snapshot={"source": "onboarding_batch_probe", "thread_id": thread_id},
        )
        db.commit()
        return str(message.id)


async def run_case(case: OnboardingCase, *, SessionLocal, user_id: int) -> CaseResult:
    from app.services.onboarding.runner import run_onboarding_turn

    started = time.perf_counter()
    pending_factories: list[Callable[[], Any]] = []
    original_submit = background_tasks.submit
    background_tasks.submit = lambda factory: pending_factories.append(factory)
    thread_id: str | None = None
    turn_records: list[TurnRecord] = []

    try:
        thread_id = _create_home_thread(SessionLocal, user_id=user_id)
        for index, user_text in enumerate(case.turns, start=1):
            before_count = _message_count(SessionLocal, thread_id=thread_id)
            turn_started = time.perf_counter()
            user_message_id = _write_user_turn(
                SessionLocal,
                thread_id=thread_id,
                user_id=user_id,
                text_value=user_text,
            )
            await run_onboarding_turn(
                thread_id=UUID(str(thread_id)),
                user_id=user_id,
                user_message_id=user_message_id,
            )
            while pending_factories:
                await pending_factories.pop(0)()
            turn_records.append(
                TurnRecord(
                    index=index,
                    user_text=user_text,
                    duration_ms=int((time.perf_counter() - turn_started) * 1000),
                    new_messages=_messages_after(SessionLocal, thread_id=thread_id, offset=before_count),
                    snapshot=_case_snapshot(SessionLocal, user_id=user_id),
                )
            )
            if _is_passed(turn_records[-1].snapshot):
                break

        final = _case_snapshot(SessionLocal, user_id=user_id)
        return CaseResult(
            case_id=case.case_id,
            category=case.category,
            status="passed" if _is_passed(final) else "failed",
            duration_ms=int((time.perf_counter() - started) * 1000),
            user_id=user_id,
            thread_id=thread_id,
            turns=turn_records,
            final=final,
        )
    except Exception as exc:
        final = _case_snapshot(SessionLocal, user_id=user_id) if thread_id else {}
        return CaseResult(
            case_id=case.case_id,
            category=case.category,
            status="failed",
            duration_ms=int((time.perf_counter() - started) * 1000),
            user_id=user_id,
            thread_id=thread_id,
            turns=turn_records,
            final=final,
            error=f"{type(exc).__name__}: {exc}",
        )
    finally:
        background_tasks.submit = original_submit


def _default_output_dir() -> Path:
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    return OUTPUT_ROOT / stamp


def _resolve_path(path_text: str | None, *, default: Path | None = None) -> Path:
    path = Path(path_text) if path_text else default
    if path is None:
        raise ValueError("path is required")
    if not path.is_absolute():
        path = REPO_ROOT / path
    return path


def parse_args(argv: list[str] | None = None) -> BatchConfig:
    parser = argparse.ArgumentParser(description="Run onboarding batch probe against OpenRouter.")
    parser.add_argument("--case-count", "--max-cases", dest="case_count", type=int, default=DEFAULT_CASE_COUNT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--model", default=os.environ.get("OPENROUTER_MODEL", DEFAULT_MODEL))
    parser.add_argument("--base-url", default=os.environ.get("OPENROUTER_BASE_URL", DEFAULT_BASE_URL))
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--db-path", default=None)
    parser.add_argument("--keep-db", action="store_true")
    parser.add_argument("--skip-preflight", action="store_true")
    parser.add_argument("--preflight-only", action="store_true")
    parser.add_argument("--onboarding-timeout-seconds", type=int, default=25)
    parser.add_argument("--plan-timeout-seconds", type=int, default=90)
    args = parser.parse_args(argv)

    output_dir = _resolve_path(args.output_dir, default=_default_output_dir())
    if args.db_path:
        db_path = _resolve_path(args.db_path)
        keep_db = True
    else:
        if args.keep_db:
            db_path = output_dir / "batch.sqlite"
        else:
            db_path = Path(tempfile.gettempdir()) / f"onboarding-batch-{uuid4().hex}.db"
        keep_db = bool(args.keep_db)
    return BatchConfig(
        case_count=max(1, int(args.case_count)),
        seed=int(args.seed),
        model=str(args.model).strip(),
        base_url=str(args.base_url).strip().rstrip("/"),
        output_dir=output_dir,
        db_path=db_path,
        keep_db=keep_db,
        skip_preflight=bool(args.skip_preflight),
        preflight_only=bool(args.preflight_only),
        onboarding_timeout_seconds=int(args.onboarding_timeout_seconds),
        plan_timeout_seconds=int(args.plan_timeout_seconds),
    )


def _batch_summary(results: list[CaseResult]) -> dict[str, Any]:
    passed = sum(1 for item in results if item.status == "passed")
    failed = len(results) - passed
    by_category: dict[str, dict[str, int]] = {}
    for result in results:
        bucket = by_category.setdefault(result.category, {"passed": 0, "failed": 0})
        bucket[result.status] = bucket.get(result.status, 0) + 1
    return {
        "total": len(results),
        "passed": passed,
        "failed": failed,
        "pass_rate": round(passed / len(results), 4) if results else 0,
        "by_category": by_category,
    }


def _write_reports(
    *,
    config: BatchConfig,
    cases: list[OnboardingCase],
    results: list[CaseResult],
    preflight: dict[str, Any] | None,
    started_at: str,
) -> dict[str, Path]:
    config.output_dir.mkdir(parents=True, exist_ok=True)
    summary = _batch_summary(results)
    payload = redact_secrets(
        {
            "run": {
                "started_at": started_at,
                "completed_at": datetime.now(UTC).isoformat(),
                "model": config.model,
                "base_url": config.base_url,
                "case_count": config.case_count,
                "seed": config.seed,
                "db_path": str(config.db_path) if config.keep_db else None,
                "keep_db": config.keep_db,
            },
            "preflight": preflight,
            "summary": summary,
            "cases": [case.to_dict() for case in cases],
            "results": [result.to_dict() for result in results],
        }
    )
    result_path = config.output_dir / "result.json"
    summary_path = config.output_dir / "summary.md"
    result_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    rows = [
        "# Onboarding Batch Probe",
        "",
        f"- model: `{config.model}`",
        f"- cases: {summary['total']}",
        f"- passed: {summary['passed']}",
        f"- failed: {summary['failed']}",
        f"- pass_rate: {summary['pass_rate']}",
        "",
        "| case | category | status | plan_generation | tasks | error |",
        "| --- | --- | --- | --- | ---: | --- |",
    ]
    for result in results:
        generation = result.final.get("plan_generation") if isinstance(result.final, dict) else {}
        plan = result.final.get("study_plan") if isinstance(result.final, dict) else {}
        rows.append(
            "| {case} | {category} | {status} | {generation} | {tasks} | {error} |".format(
                case=result.case_id,
                category=result.category,
                status=result.status,
                generation=(generation or {}).get("status"),
                tasks=(plan or {}).get("task_count") or 0,
                error=(result.error or (generation or {}).get("error_code") or "").replace("|", "/"),
            )
        )
    summary_path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return {"result": result_path, "summary": summary_path}


async def run_batch(config: BatchConfig) -> tuple[dict[str, Path], dict[str, Any]]:
    started_at = datetime.now(UTC).isoformat()
    configure_openrouter(config)
    preflight: dict[str, Any] | None = None
    if not config.skip_preflight:
        preflight = await preflight_openrouter()
    if config.preflight_only:
        config.output_dir.mkdir(parents=True, exist_ok=True)
        report_path = config.output_dir / "preflight.json"
        report_path.write_text(json.dumps(redact_secrets(preflight), ensure_ascii=False, indent=2), encoding="utf-8")
        return {"preflight": report_path}, {"preflight": preflight, "summary": {}}

    config.output_dir.mkdir(parents=True, exist_ok=True)
    engine, SessionLocal = _build_temp_session_factory(config.db_path)
    patch_session_factory(SessionLocal)
    cases = generate_cases(count=config.case_count, seed=config.seed)
    run_id = datetime.now().strftime("%H%M%S")
    user_ids = seed_batch_database(SessionLocal, user_count=len(cases), run_id=run_id)
    results: list[CaseResult] = []
    try:
        for case, user_id in zip(cases, user_ids, strict=True):
            result = await run_case(case, SessionLocal=SessionLocal, user_id=user_id)
            results.append(result)
            print(f"{case.case_id}: {result.status}")
    finally:
        engine.dispose()
        if not config.keep_db:
            config.db_path.unlink(missing_ok=True)
            config.db_path.with_suffix(config.db_path.suffix + "-wal").unlink(missing_ok=True)
            config.db_path.with_suffix(config.db_path.suffix + "-shm").unlink(missing_ok=True)

    paths = _write_reports(
        config=config,
        cases=cases,
        results=results,
        preflight=preflight,
        started_at=started_at,
    )
    return paths, {"preflight": preflight, "summary": _batch_summary(results)}


def main(argv: list[str] | None = None) -> int:
    config = parse_args(argv)
    try:
        paths, payload = asyncio.run(run_batch(config))
    except Exception as exc:
        print(redact_secrets(f"batch failed: {type(exc).__name__}: {exc}"), file=sys.stderr)
        return 2

    for name, path in paths.items():
        print(f"{name}: {path}")
    summary = payload.get("summary") if isinstance(payload.get("summary"), dict) else {}
    failed = int(summary.get("failed") or 0)
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
