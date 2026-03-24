"""学习端累计统计服务。

这里把题库、用户标记、错题本和作答记录汇总成总览与分科统计。
统计口径的关键区别是：覆盖率看“每题最新状态”，尝试率看“全部客观题提交记录”。
"""

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Question, User, UserAnswerSubmission, UserQuestionTag, WrongBookItem


SUBJECT_ITEMS = [
    ("ds", "数据结构"),
    ("co", "计算机组成原理"),
    ("os", "操作系统"),
    ("cn", "计算机网络"),
]


def build_stats_bucket(subject: str | None = None, label: str = "") -> dict:
    """构造单个统计桶的基础结构，overview 和 subjects 共用这一份 schema。"""
    return {
        "subject": subject,
        "label": label,
        "totalQuestions": 0,
        "submittedQuestions": 0,
        "coverageRate": 0,
        "objectiveSubmittedQuestions": 0,
        "subjectiveSubmittedQuestions": 0,
        "correctQuestions": 0,
        "wrongQuestions": 0,
        "objectiveAccuracy": 0,
        "objectiveErrorRate": 0,
        "objectiveAttemptCount": 0,
        "correctAttempts": 0,
        "wrongAttempts": 0,
        "attemptAccuracy": 0,
        "attemptErrorRate": 0,
        "wrongCollected": 0,
        "statuses": {
            "mastered": 0,
            "fuzzy": 0,
            "unknown": 0,
            "unmarked": 0,
        },
    }


def with_rates(bucket: dict) -> dict:
    # 各类比率统一在最后一步补齐，避免中间聚合时重复做除法和四舍五入。
    total_questions = int(bucket["totalQuestions"] or 0)
    submitted_questions = int(bucket["submittedQuestions"] or 0)
    objective_submitted = int(bucket["objectiveSubmittedQuestions"] or 0)
    objective_attempts = int(bucket["objectiveAttemptCount"] or 0)
    correct_questions = int(bucket["correctQuestions"] or 0)
    wrong_questions = int(bucket["wrongQuestions"] or 0)
    correct_attempts = int(bucket["correctAttempts"] or 0)
    wrong_attempts = int(bucket["wrongAttempts"] or 0)

    bucket["coverageRate"] = round((submitted_questions / total_questions) * 100, 1) if total_questions else 0
    bucket["objectiveAccuracy"] = round((correct_questions / objective_submitted) * 100, 1) if objective_submitted else 0
    bucket["objectiveErrorRate"] = round((wrong_questions / objective_submitted) * 100, 1) if objective_submitted else 0
    bucket["attemptAccuracy"] = round((correct_attempts / objective_attempts) * 100, 1) if objective_attempts else 0
    bucket["attemptErrorRate"] = round((wrong_attempts / objective_attempts) * 100, 1) if objective_attempts else 0

    statuses = bucket["statuses"]
    statuses["unmarked"] = max(
        0,
        total_questions - int(statuses["mastered"]) - int(statuses["fuzzy"]) - int(statuses["unknown"]),
    )
    return bucket


def build_overview_stats(db: Session, *, user: User, year: int | None = None) -> dict:
    question_stmt = select(Question)
    if year is not None:
        question_stmt = question_stmt.where(Question.year == year)

    questions = db.scalars(question_stmt.order_by(Question.year.desc(), Question.question_id.asc())).all()
    question_map_by_uid = {str(item.question_uid or "").strip(): item for item in questions if str(item.question_uid or "").strip()}
    question_map_by_legacy = {(item.year, item.question_id): item for item in questions}

    # overview 是全量总览，subject_buckets 是按科目分桶；
    # 两者在后续聚合时同步累加，保证口径一致。
    overview = build_stats_bucket(label="累计总览")
    subject_buckets = {code: build_stats_bucket(subject=code, label=label) for code, label in SUBJECT_ITEMS}

    for question in questions:
        bucket = subject_buckets.setdefault(
            question.subject,
            build_stats_bucket(subject=question.subject, label=question.subject.upper()),
        )
        overview["totalQuestions"] += 1
        bucket["totalQuestions"] += 1

    tag_stmt = select(UserQuestionTag).where(UserQuestionTag.user_id == user.id)
    wrong_stmt = select(WrongBookItem).where(WrongBookItem.user_id == user.id)
    submission_stmt = select(UserAnswerSubmission).where(UserAnswerSubmission.user_id == user.id)
    if year is not None:
        tag_stmt = tag_stmt.where(UserQuestionTag.year == year)
        wrong_stmt = wrong_stmt.where(WrongBookItem.year == year)
        submission_stmt = submission_stmt.where(UserAnswerSubmission.year == year)

    tags = db.scalars(tag_stmt).all()
    wrong_items = db.scalars(wrong_stmt).all()
    submissions = db.scalars(
        submission_stmt.order_by(UserAnswerSubmission.submitted_at.desc(), UserAnswerSubmission.id.desc())
    ).all()

    for item in tags:
        # 标签统计看的是“当前标签分布”，因此直接按标签表逐条计入即可。
        question = question_map_by_uid.get(str(item.question_uid or "").strip()) or question_map_by_legacy.get((item.year, item.question_id))
        if not question:
            continue

        if item.tag == "熟练":
            status_field = "mastered"
        elif item.tag == "模糊":
            status_field = "fuzzy"
        elif item.tag == "不会":
            status_field = "unknown"
        else:
            continue

        overview["statuses"][status_field] += 1
        subject_buckets[question.subject]["statuses"][status_field] += 1

    for item in wrong_items:
        question = question_map_by_uid.get(str(item.question_uid or "").strip()) or question_map_by_legacy.get((item.year, item.question_id))
        if not question:
            continue
        overview["wrongCollected"] += 1
        subject_buckets[question.subject]["wrongCollected"] += 1

    latest_by_key: dict[str, UserAnswerSubmission] = {}
    for item in submissions:
        key = str(item.question_uid or "").strip() or f"{item.year}-{item.question_id}"
        question = question_map_by_uid.get(str(item.question_uid or "").strip()) or question_map_by_legacy.get((item.year, item.question_id))
        if not question:
            continue

        bucket = subject_buckets[question.subject]
        # “尝试次数相关指标”按全部客观题提交累计，
        # 因此每一条 submission 都要参与统计。
        if question.type == "choice":
            overview["objectiveAttemptCount"] += 1
            bucket["objectiveAttemptCount"] += 1
            if item.is_correct is True:
                overview["correctAttempts"] += 1
                bucket["correctAttempts"] += 1
            elif item.is_correct is False:
                overview["wrongAttempts"] += 1
                bucket["wrongAttempts"] += 1

        if key not in latest_by_key:
            latest_by_key[key] = item

    for item in latest_by_key.values():
        # “题目覆盖与当前正确率”按每题最新一次提交口径统计，
        # 防止同一题多次作答把已提交题数重复计算。
        question = question_map_by_uid.get(str(item.question_uid or "").strip()) or question_map_by_legacy.get((item.year, item.question_id))
        if not question:
            continue

        bucket = subject_buckets[question.subject]
        overview["submittedQuestions"] += 1
        bucket["submittedQuestions"] += 1

        if question.type == "choice":
            overview["objectiveSubmittedQuestions"] += 1
            bucket["objectiveSubmittedQuestions"] += 1
            if item.is_correct is True:
                overview["correctQuestions"] += 1
                bucket["correctQuestions"] += 1
            elif item.is_correct is False:
                overview["wrongQuestions"] += 1
                bucket["wrongQuestions"] += 1
        else:
            overview["subjectiveSubmittedQuestions"] += 1
            bucket["subjectiveSubmittedQuestions"] += 1

    subject_items = [with_rates(subject_buckets[code]) for code, _label in SUBJECT_ITEMS]
    extra_subjects = [
        with_rates(bucket)
        for code, bucket in subject_buckets.items()
        if code not in {subject_code for subject_code, _label in SUBJECT_ITEMS}
    ]

    return {
        "filters": {"year": year},
        "overview": with_rates(overview),
        "subjects": subject_items + extra_subjects,
    }
