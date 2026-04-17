import json
import os
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event, select
from sqlalchemy.orm import sessionmaker

from app.api.router import api_router
from app.core.config import settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.models import Question, User
from app.services.authoring import build_question_row_from_model, question_workflow
from app.services.authoring.markdown_codec import save_question_markdown as save_question_markdown_to_root
from tests.support import build_question


class AdminAuthoringApiTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="admin-authoring-tests-", suffix=".db", delete=False)
        self.temp_db.close()
        self.temp_source_root = Path(tempfile.mkdtemp(prefix="admin-authoring-source-"))
        self.engine = create_engine(f"sqlite:///{Path(self.temp_db.name).as_posix()}", connect_args={"check_same_thread": False})

        @event.listens_for(self.engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        self.SessionLocal = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        Base.metadata.create_all(bind=self.engine)
        self._seed_admin_and_question()
        self._patch_question_source_root()
        self._seed_markdown_file()

        self.app = FastAPI()
        self.app.include_router(api_router, prefix=settings.api_v1_prefix)

        def override_get_db():
            db = self.SessionLocal()
            try:
                yield db
            finally:
                db.close()

        self.app.dependency_overrides[get_db] = override_get_db
        self.client = TestClient(self.app)

    def tearDown(self) -> None:
        self.client.close()
        self.engine.dispose()
        self._restore_question_source_root()
        shutil.rmtree(self.temp_source_root, ignore_errors=True)
        if os.path.exists(self.temp_db.name):
            os.unlink(self.temp_db.name)

    def _patch_question_source_root(self) -> None:
        self._original_get_question_source_path = question_workflow.get_question_source_path
        self._original_build_question_target_path = question_workflow.build_question_target_path
        self._original_save_question_markdown = question_workflow.save_question_markdown

        def get_question_source_path(exam_code: str, year: int, question_id: int):
            return self.temp_source_root / str(exam_code) / str(year) / f"{question_id}.md"

        def build_question_target_path(row: dict, source_root=None):
            return str((self.temp_source_root / str(row["exam_code"]) / str(row["year"]) / f'{row["question_id"]}.md').resolve())

        def save_question_markdown(row: dict, *, overwrite: bool = True):
            return save_question_markdown_to_root(
                row,
                overwrite=overwrite,
                source_root=self.temp_source_root,
            )

        question_workflow.get_question_source_path = get_question_source_path
        question_workflow.build_question_target_path = build_question_target_path
        question_workflow.save_question_markdown = save_question_markdown

    def _restore_question_source_root(self) -> None:
        question_workflow.get_question_source_path = self._original_get_question_source_path
        question_workflow.build_question_target_path = self._original_build_question_target_path
        question_workflow.save_question_markdown = self._original_save_question_markdown

    def _seed_admin_and_question(self) -> None:
        with self.SessionLocal() as db:
            db.add(
                User(
                    account="admin_authoring_user",
                    name="录题管理员",
                    password_hash=hash_password("admin123456"),
                    role="admin",
                )
            )
            db.add(
                build_question(
                    question_uid="q_admin_authoring_1",
                    exam_code="408",
                    year=2025,
                    question_id=8,
                    type="choice",
                    subject="ds",
                    title="录题加载测试题",
                    stem="原始题干",
                    analysis="原始解析",
                    point_ids=["408-DS-1-1"],
                    options=[
                        {"key": "A", "text": "选项 A"},
                        {"key": "B", "text": "选项 B"},
                    ],
                    answer="A",
                    sub_questions=[],
                )
            )
            db.commit()

    def _seed_markdown_file(self) -> None:
        with self.SessionLocal() as db:
            question = db.scalar(select(Question).where(Question.question_uid == "q_admin_authoring_1"))
            row = build_question_row_from_model(question)
            save_question_markdown_to_root(row, source_root=self.temp_source_root)

    def _admin_headers(self) -> dict[str, str]:
        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/auth/login",
            json={"account": "admin_authoring_user", "password": "admin123456"},
        )
        self.assertEqual(response.status_code, 200)
        token = response.json()["accessToken"]
        return {"Authorization": f"Bearer {token}"}

    def assert_not_contains_legacy_keys(self, payload: object, *keys: str) -> None:
        encoded = json.dumps(payload, ensure_ascii=False)
        for key in keys:
            self.assertNotIn(f'"{key}"', encoded)

    def _build_payload(self, **overrides) -> dict:
        payload = {
            "questionUid": "q_admin_authoring_1",
            "examCode": "408",
            "year": 2025,
            "questionId": 8,
            "answerType": "single_choice",
            "questionType": "choice",
            "section": "ds",
            "score": 2,
            "title": "录题加载测试题",
            "pointIds": ["408-DS-1-1"],
            "options": [
                {"key": "A", "text": "选项 A"},
                {"key": "B", "text": "选项 B"},
            ],
            "answer": "A",
            "stem": "原始题干",
            "analysis": "原始解析",
            "subQuestions": [],
            "gradingRubric": {},
            "gradingRubricDraft": {},
            "overwrite": True,
        }
        payload.update(overrides)
        return payload

    def test_search_existing_questions_returns_question_uid_items(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/search",
            params={"examCode": "408", "year": 2025, "section": "ds"},
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["total"], 1)
        self.assertEqual(payload["items"][0]["questionUid"], "q_admin_authoring_1")
        self.assertEqual(payload["items"][0]["relationSummary"], {
            "commentCount": 0,
            "tagCount": 0,
            "wrongBookCount": 0,
            "submissionCount": 0,
        })

    def test_search_existing_questions_supports_question_id_filter(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/search",
            params={"examCode": "408", "questionId": 8},
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["filters"]["questionId"], 8)
        self.assertEqual(payload["total"], 1)
        self.assertEqual(payload["items"][0]["questionUid"], "q_admin_authoring_1")

        empty_response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/search",
            params={"examCode": "408", "questionId": 99},
            headers=self._admin_headers(),
        )
        self.assertEqual(empty_response.status_code, 200)
        self.assertEqual(empty_response.json()["total"], 0)

    def test_load_existing_question_draft_uses_question_uid_contract(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/q_admin_authoring_1",
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assert_not_contains_legacy_keys(
            payload,
            "question_uid",
            "question_id",
            "point_ids",
            "sub_questions",
            "grading_rubric",
            "grading_rubric_draft",
        )
        self.assertEqual(payload["question"]["questionUid"], "q_admin_authoring_1")
        self.assertEqual(payload["question"]["questionId"], 8)
        self.assertEqual(payload["relationSummary"], {
            "commentCount": 0,
            "tagCount": 0,
            "wrongBookCount": 0,
            "submissionCount": 0,
        })

    def test_metadata_includes_333_comprehensive_binding(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/metadata",
            params={"examCode": "333", "section": "principles"},
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["examCode"], "333")
        self.assertEqual(payload["sectionCode"], "principles")
        self.assertEqual([item["code"] for item in payload["items"]], ["choice", "comprehensive"])
        self.assertEqual([item["sectionLabel"] for item in payload["items"]], ["教育学原理", "教育学原理"])
        self.assertEqual(payload["items"][1]["rubricTemplateKey"], "subjective_rubric")
        self.assertEqual(payload["items"][1]["resultViewKey"], "subjective")

    def test_metadata_includes_199_writing_essay_binding(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/metadata",
            params={"examCode": "199", "section": "writing"},
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["examCode"], "199")
        self.assertEqual(payload["sectionCode"], "writing")
        self.assertEqual([item["code"] for item in payload["items"]], ["essay"])
        self.assertEqual(payload["items"][0]["sectionLabel"], "写作")
        self.assertEqual(payload["items"][0]["rubricTemplateKey"], "essay_rubric")
        self.assertEqual(payload["items"][0]["resultViewKey"], "essay")

    def test_metadata_includes_blank_for_301_advanced_math(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/metadata",
            params={"examCode": "301", "section": "advanced_math"},
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["examCode"], "301")
        self.assertEqual(payload["sectionCode"], "advanced_math")
        self.assertEqual([item["code"] for item in payload["items"]], ["blank", "choice", "comprehensive"])
        self.assertEqual(payload["items"][0]["allowedAnswerTypes"], ["formula_text"])
        self.assertEqual(payload["items"][0]["rubricTemplateKey"], "blank_formula_rubric")
        self.assertEqual(payload["items"][0]["resultViewKey"], "blank")

    def test_metadata_excludes_blank_for_199_logic_and_408_ds(self) -> None:
        logic_response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/metadata",
            params={"examCode": "199", "section": "logic"},
            headers=self._admin_headers(),
        )
        ds_response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/metadata",
            params={"examCode": "408", "section": "ds"},
            headers=self._admin_headers(),
        )

        self.assertEqual(logic_response.status_code, 200)
        self.assertEqual(logic_response.json()["items"][0]["code"], "choice")
        self.assertEqual([item["code"] for item in logic_response.json()["items"]], ["choice"])

        self.assertEqual(ds_response.status_code, 200)
        self.assertEqual([item["code"] for item in ds_response.json()["items"]], ["choice", "comprehensive"])

    def test_legacy_load_endpoint_is_no_longer_available(self) -> None:
        response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/load",
            params={"year": 2025, "questionId": 8},
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 404)

    def test_save_markdown_keeps_question_uid_for_existing_question(self) -> None:
        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/authoring/save-markdown",
            json=self._build_payload(title="录题加载测试题 - 草稿更新"),
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["question"]["questionUid"], "q_admin_authoring_1")
        self.assertEqual(payload["sourceSummary"]["syncStatus"], "mismatch")
        self.assertTrue(payload["sourceSummary"]["hasDatabase"])

    def test_publish_existing_question_keeps_question_uid_when_coordinates_change(self) -> None:
        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/authoring/publish",
            json=self._build_payload(year=2026, questionId=18, title="录题加载测试题 - 已迁移"),
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["question"]["questionUid"], "q_admin_authoring_1")
        self.assertEqual(payload["question"]["year"], 2026)
        self.assertEqual(payload["question"]["questionId"], 18)
        self.assertEqual(payload["sourceSummary"]["syncStatus"], "synced")

        reload_response = self.client.get(
            f"{settings.api_v1_prefix}/admin/authoring/q_admin_authoring_1",
            headers=self._admin_headers(),
        )
        self.assertEqual(reload_response.status_code, 200)
        reloaded = reload_response.json()["question"]
        self.assertEqual(reloaded["questionUid"], "q_admin_authoring_1")
        self.assertEqual(reloaded["year"], 2026)
        self.assertEqual(reloaded["questionId"], 18)

    def test_preview_supports_333_comprehensive_draft(self) -> None:
        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/authoring/preview",
            json={
                "questionUid": "",
                "examCode": "333",
                "year": 2026,
                "questionId": 31,
                "answerType": "structured_text",
                "questionType": "comprehensive",
                "section": "principles",
                "score": 30,
                "title": "333 综合题预览测试",
                "pointIds": ["333-EP-4-1"],
                "options": [],
                "answer": "参考答案",
                "stem": "论述启发性教学原则的基本要求，并结合课堂教学说明如何落实。",
                "analysis": "关注原理、要求与运用。",
                "subQuestions": [{"id": 1, "stem": "论述启发性教学原则"}],
                "gradingRubric": {},
                "gradingRubricDraft": {},
                "overwrite": True,
            },
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["question"]["examCode"], "333")
        self.assertEqual(payload["question"]["questionType"], "comprehensive")
        self.assertEqual(payload["question"]["section"], "principles")
        self.assertEqual(payload["question"]["rubricTemplateKey"], "subjective_rubric")
        self.assertIn("examCode: '333'", payload["markdown"])
        self.assertIn("questionType: comprehensive", payload["markdown"])

    def test_preview_supports_199_choice_draft(self) -> None:
        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/authoring/preview",
            json={
                "questionUid": "",
                "examCode": "199",
                "year": 2026,
                "questionId": 1,
                "answerType": "single_choice",
                "questionType": "choice",
                "section": "math",
                "score": 18,
                "title": "199 数学题预览测试",
                "pointIds": ["199-MATH-1-1"],
                "options": [
                    {"key": "A", "text": "12"},
                    {"key": "B", "text": "14"},
                    {"key": "C", "text": "16"},
                    {"key": "D", "text": "18"},
                ],
                "answer": "B",
                "stem": "已知 f(x)=2x+4，则 f(5)=（ ）。",
                "analysis": "代入 x=5 可得 f(5)=14。",
                "subQuestions": [],
                "gradingRubric": {},
                "gradingRubricDraft": {},
                "overwrite": True,
            },
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["question"]["examCode"], "199")
        self.assertEqual(payload["question"]["questionType"], "choice")
        self.assertEqual(payload["question"]["section"], "math")
        self.assertEqual(payload["question"]["resultViewKey"], "choice")
        self.assertIn("examCode: '199'", payload["markdown"])
        self.assertIn("questionType: choice", payload["markdown"])

    def test_preview_supports_301_blank_draft(self) -> None:
        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/authoring/preview",
            json={
                "questionUid": "",
                "examCode": "301",
                "year": 2026,
                "questionId": 12,
                "answerType": "formula_text",
                "questionType": "blank",
                "section": "advanced_math",
                "score": 4,
                "title": "301 填空题预览测试",
                "pointIds": ["301-AM-1-1"],
                "options": [],
                "answer": "",
                "stem": "已知极限值为 __ 。",
                "analysis": "关注分式与小数写法。",
                "subQuestions": [],
                "gradingRubric": {
                    "templateKey": "blank_formula_rubric",
                    "templateVersion": "v1",
                    "status": "published",
                    "extension": {
                        "correctAnswer": r"$\frac{1}{2}$",
                        "acceptedAliases": ["0.5", r"\dfrac{1}{2}"],
                        "gradingNotes": "只做规则判分。"
                    },
                },
                "gradingRubricDraft": {
                    "templateKey": "blank_formula_rubric",
                    "templateVersion": "v1",
                    "status": "draft",
                    "extension": {
                        "correctAnswer": r"$\frac{1}{2}$",
                        "acceptedAliases": ["0.5"],
                        "gradingNotes": "草稿说明。"
                    },
                },
                "overwrite": True,
            },
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["question"]["examCode"], "301")
        self.assertEqual(payload["question"]["questionType"], "blank")
        self.assertEqual(payload["question"]["answerType"], "formula_text")
        self.assertEqual(payload["question"]["answer"], "")
        self.assertEqual(payload["question"]["subQuestions"], [])
        self.assertEqual(payload["question"]["gradingRubric"]["templateKey"], "blank_formula_rubric")
        self.assertEqual(payload["question"]["gradingRubric"]["extension"]["correctAnswer"], r"$\frac{1}{2}$")
        self.assertIn("answerType: formula_text", payload["markdown"])
        self.assertIn("questionType: blank", payload["markdown"])
        self.assertIn("rubricTemplateKey: blank_formula_rubric", payload["markdown"])
        self.assertIn(r"correctAnswer: $\frac{1}{2}$", payload["markdown"])

    def test_preview_rejects_blank_without_correct_answer(self) -> None:
        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/authoring/preview",
            json={
                "questionUid": "",
                "examCode": "301",
                "year": 2026,
                "questionId": 12,
                "answerType": "formula_text",
                "questionType": "blank",
                "section": "advanced_math",
                "score": 4,
                "title": "301 填空题预览测试",
                "pointIds": ["301-AM-1-1"],
                "options": [],
                "answer": "",
                "stem": "已知极限值为 __ 。",
                "analysis": "关注分式与小数写法。",
                "subQuestions": [],
                "gradingRubric": {
                    "templateKey": "blank_formula_rubric",
                    "templateVersion": "v1",
                    "status": "published",
                    "extension": {
                        "correctAnswer": "",
                        "acceptedAliases": ["0.5"],
                        "gradingNotes": "只做规则判分。"
                    },
                },
                "gradingRubricDraft": {
                    "templateKey": "blank_formula_rubric",
                    "templateVersion": "v1",
                    "status": "draft",
                    "extension": {
                        "correctAnswer": "",
                        "acceptedAliases": ["0.5"],
                        "gradingNotes": "草稿说明。"
                    },
                },
                "overwrite": True,
            },
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 422)
        self.assertIn("blank 填空题缺少标准答案", response.json()["detail"])

    def test_generate_grading_rubric_rejects_blank(self) -> None:
        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/authoring/generate-grading-rubric",
            json={
                "examCode": "301",
                "title": "301 填空题",
                "answerType": "formula_text",
                "questionType": "blank",
                "section": "advanced_math",
                "score": 4,
                "answer": "",
                "stem": "已知极限值为 __ 。",
                "analysis": "关注分式与小数写法。",
                "subQuestions": [],
            },
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 422)
        self.assertEqual(response.json()["detail"], "填空题不支持 AI 生成评分依据。")

    def test_generate_grading_rubric_supports_396_essay_context(self) -> None:
        with patch("app.api.v1.endpoints.admin_authoring.generate_grading_rubric") as mock_generate:
            mock_generate.return_value = (
                [{"id": "1", "stem": "完成写作"}],
                {
                    "version": "v1",
                    "status": "draft",
                    "updatedBy": "ai",
                    "updatedAt": "",
                    "totalScore": 20,
                    "subQuestions": [
                        {
                            "label": "(1)",
                            "prompt": "观点明确",
                            "questionType": "reasoning",
                            "maxScore": 20,
                            "sourceQuestionLabels": ["(1)"],
                            "sourceQuestionIndexes": [1],
                            "requires": [],
                            "blocking": False,
                            "partialPolicy": "allow_partial",
                            "resultAnswer": "",
                            "resultAliases": [],
                            "resultGradingNotes": "",
                            "scoringPoints": [
                                {
                                    "title": "中心观点",
                                    "maxScore": 20,
                                    "description": "观点明确且切题",
                                    "acceptableAliases": [],
                                    "deductionNotes": "",
                                    "strictness": "normal",
                                    "requires": [],
                                    "blocking": False,
                                    "partialPolicy": "allow_partial",
                                }
                            ],
                        }
                    ],
                },
                [],
                {"model": "mock"},
            )

            response = self.client.post(
                f"{settings.api_v1_prefix}/admin/authoring/generate-grading-rubric",
                json={
                    "examCode": "396",
                    "title": "396 写作题",
                    "answerType": "structured_text",
                    "questionType": "essay",
                    "section": "writing",
                    "score": 20,
                    "answer": "参考范文",
                    "stem": "请围绕效率与公平写一篇短文。",
                    "analysis": "关注立意、论证和结构。",
                    "subQuestions": [],
                },
                headers=self._admin_headers(),
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["gradingRubricDraft"]["status"], "draft")
        self.assertEqual(payload["subQuestions"][0]["stem"], "完成写作")
        mock_generate.assert_called_once_with(
            exam_code="396",
            section="writing",
            question_type="essay",
            title="396 写作题",
            stem="请围绕效率与公平写一篇短文。",
            answer="参考范文",
            analysis="关注立意、论证和结构。",
        )

    def test_generate_grading_rubric_supports_333_comprehensive_context(self) -> None:
        with patch("app.api.v1.endpoints.admin_authoring.generate_grading_rubric") as mock_generate:
            mock_generate.return_value = (
                [{"id": 1, "stem": "论述启发性教学原则"}],
                {
                    "version": "v1",
                    "status": "draft",
                    "updatedBy": "ai",
                    "updatedAt": "",
                    "templateKey": "subjective_rubric",
                    "templateVersion": "v1",
                    "totalScore": 30,
                    "subQuestions": [
                        {
                            "label": "(1)",
                            "prompt": "论述启发性教学原则",
                            "questionType": "reasoning",
                            "maxScore": 30,
                            "sourceQuestionLabels": ["(1)"],
                            "sourceQuestionIndexes": [1],
                            "requires": [],
                            "blocking": False,
                            "partialPolicy": "allow_partial",
                            "resultAnswer": "",
                            "resultAliases": [],
                            "resultGradingNotes": "",
                            "scoringPoints": [
                                {
                                    "title": "原理界定",
                                    "maxScore": 30,
                                    "description": "准确说明启发性教学原则",
                                    "acceptableAliases": [],
                                    "deductionNotes": "",
                                    "strictness": "normal",
                                    "requires": [],
                                    "blocking": False,
                                    "partialPolicy": "allow_partial",
                                }
                            ],
                        }
                    ],
                },
                [],
                {"model": "mock"},
            )

            response = self.client.post(
                f"{settings.api_v1_prefix}/admin/authoring/generate-grading-rubric",
                json={
                    "examCode": "333",
                    "title": "333 综合题",
                    "answerType": "structured_text",
                    "questionType": "comprehensive",
                    "section": "principles",
                    "score": 30,
                    "answer": "参考答案",
                    "stem": "论述启发性教学原则的基本要求，并结合课堂教学说明如何落实。",
                    "analysis": "关注原理、要求与运用。",
                    "subQuestions": [],
                },
                headers=self._admin_headers(),
            )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["gradingRubricDraft"]["status"], "draft")
        self.assertEqual(payload["gradingRubricDraft"]["templateKey"], "subjective_rubric")
        self.assertEqual(payload["subQuestions"][0]["stem"], "论述启发性教学原则")
        mock_generate.assert_called_once_with(
            exam_code="333",
            section="principles",
            question_type="comprehensive",
            title="333 综合题",
            stem="论述启发性教学原则的基本要求，并结合课堂教学说明如何落实。",
            answer="参考答案",
            analysis="关注原理、要求与运用。",
        )

    def test_publish_supports_396_essay_with_existing_rubric_structure(self) -> None:
        payload = {
            "questionUid": "",
            "examCode": "396",
            "year": 2025,
            "questionId": 31,
            "answerType": "structured_text",
            "questionType": "essay",
            "section": "writing",
            "score": 20,
            "title": "396 写作题发布测试",
            "pointIds": ["396-WR-1-1"],
            "options": [],
            "answer": "参考范文",
            "stem": "请围绕效率与公平写一篇短文。",
            "analysis": "关注立意、论证和结构。",
            "subQuestions": [{"id": 1, "stem": "完成写作"}],
            "gradingRubric": {
                "version": "v1",
                "status": "published",
                "updatedBy": "admin",
                "updatedAt": "",
                "totalScore": 20,
                "subQuestions": [
                    {
                        "label": "(1)",
                        "prompt": "观点明确并切题",
                        "questionType": "reasoning",
                        "maxScore": 20,
                        "sourceQuestionLabels": ["(1)"],
                        "sourceQuestionIndexes": [1],
                        "requires": [],
                        "blocking": False,
                        "partialPolicy": "allow_partial",
                        "resultAnswer": "",
                        "resultAliases": [],
                        "resultGradingNotes": "",
                        "scoringPoints": [
                            {
                                "title": "中心观点",
                                "maxScore": 20,
                                "description": "观点明确且切题",
                                "acceptableAliases": [],
                                "deductionNotes": "",
                                "strictness": "normal",
                                "requires": [],
                                "blocking": False,
                                "partialPolicy": "allow_partial",
                            }
                        ],
                    }
                ],
            },
            "gradingRubricDraft": {
                "version": "v1",
                "status": "draft",
                "updatedBy": "ai",
                "updatedAt": "",
                "totalScore": 20,
                "subQuestions": [
                    {
                        "label": "(1)",
                        "prompt": "观点明确并切题",
                        "questionType": "reasoning",
                        "maxScore": 20,
                        "sourceQuestionLabels": ["(1)"],
                        "sourceQuestionIndexes": [1],
                        "requires": [],
                        "blocking": False,
                        "partialPolicy": "allow_partial",
                        "resultAnswer": "",
                        "resultAliases": [],
                        "resultGradingNotes": "",
                        "scoringPoints": [
                            {
                                "title": "中心观点",
                                "maxScore": 20,
                                "description": "观点明确且切题",
                                "acceptableAliases": [],
                                "deductionNotes": "",
                                "strictness": "normal",
                                "requires": [],
                                "blocking": False,
                                "partialPolicy": "allow_partial",
                            }
                        ],
                    }
                ],
            },
            "overwrite": True,
        }

        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/authoring/publish",
            json=payload,
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        published = response.json()
        self.assertEqual(published["question"]["examCode"], "396")
        self.assertEqual(published["question"]["questionType"], "essay")
        self.assertEqual(published["question"]["section"], "writing")
        self.assertEqual(published["question"]["gradingRubric"]["status"], "published")
        self.assertEqual(published["question"]["gradingRubricDraft"]["status"], "draft")
        self.assertEqual(published["question"]["gradingRubric"]["templateKey"], "essay_rubric")
        self.assertEqual(
            [item["label"] for item in published["question"]["gradingRubric"]["subQuestions"]],
            ["审题立意", "结构组织", "论证内容", "语言表达"],
        )
        self.assertEqual(len(published["question"]["gradingRubric"]["extension"]["dimensions"]), 4)

    def test_publish_supports_333_comprehensive_with_subjective_rubric(self) -> None:
        payload = {
            "questionUid": "",
            "examCode": "333",
            "year": 2026,
            "questionId": 31,
            "answerType": "structured_text",
            "questionType": "comprehensive",
            "section": "principles",
            "score": 30,
            "title": "333 综合题发布测试",
            "pointIds": ["333-EP-4-1"],
            "options": [],
            "answer": "参考答案",
            "stem": "论述启发性教学原则的基本要求，并结合课堂教学说明如何落实。",
            "analysis": "关注原理、要求与运用。",
            "subQuestions": [{"id": 1, "stem": "论述启发性教学原则"}],
            "gradingRubric": {
                "templateKey": "subjective_rubric",
                "templateVersion": "v1",
                "version": "v1",
                "status": "published",
                "updatedBy": "admin",
                "updatedAt": "",
                "totalScore": 30,
                "subQuestions": [
                    {
                        "label": "(1)",
                        "prompt": "论述启发性教学原则",
                        "questionType": "reasoning",
                        "maxScore": 30,
                        "sourceQuestionLabels": ["(1)"],
                        "sourceQuestionIndexes": [1],
                        "requires": [],
                        "blocking": False,
                        "partialPolicy": "allow_partial",
                        "resultAnswer": "",
                        "resultAliases": [],
                        "resultGradingNotes": "",
                        "scoringPoints": [
                            {
                                "title": "原理界定",
                                "maxScore": 10,
                                "description": "准确说明启发性教学原则",
                                "acceptableAliases": [],
                                "deductionNotes": "",
                                "strictness": "normal",
                                "requires": [],
                                "blocking": False,
                                "partialPolicy": "allow_partial",
                            },
                            {
                                "title": "基本要求",
                                "maxScore": 10,
                                "description": "概括贯彻该原则的主要要求",
                                "acceptableAliases": [],
                                "deductionNotes": "",
                                "strictness": "normal",
                                "requires": [],
                                "blocking": False,
                                "partialPolicy": "allow_partial",
                            },
                            {
                                "title": "教学运用",
                                "maxScore": 10,
                                "description": "结合课堂教学说明落实方式",
                                "acceptableAliases": [],
                                "deductionNotes": "",
                                "strictness": "normal",
                                "requires": [],
                                "blocking": False,
                                "partialPolicy": "allow_partial",
                            },
                        ],
                    }
                ],
            },
            "gradingRubricDraft": {
                "templateKey": "subjective_rubric",
                "templateVersion": "v1",
                "version": "v1",
                "status": "draft",
                "updatedBy": "ai",
                "updatedAt": "",
                "totalScore": 30,
                "subQuestions": [
                    {
                        "label": "(1)",
                        "prompt": "论述启发性教学原则",
                        "questionType": "reasoning",
                        "maxScore": 30,
                        "sourceQuestionLabels": ["(1)"],
                        "sourceQuestionIndexes": [1],
                        "requires": [],
                        "blocking": False,
                        "partialPolicy": "allow_partial",
                        "resultAnswer": "",
                        "resultAliases": [],
                        "resultGradingNotes": "",
                        "scoringPoints": [
                            {
                                "title": "原理界定",
                                "maxScore": 30,
                                "description": "准确说明启发性教学原则",
                                "acceptableAliases": [],
                                "deductionNotes": "",
                                "strictness": "normal",
                                "requires": [],
                                "blocking": False,
                                "partialPolicy": "allow_partial",
                            }
                        ],
                    }
                ],
            },
            "overwrite": True,
        }

        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/authoring/publish",
            json=payload,
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        published = response.json()
        self.assertEqual(published["question"]["examCode"], "333")
        self.assertEqual(published["question"]["questionType"], "comprehensive")
        self.assertEqual(published["question"]["section"], "principles")
        self.assertEqual(published["question"]["gradingRubric"]["status"], "published")
        self.assertEqual(published["question"]["gradingRubricDraft"]["status"], "draft")
        self.assertEqual(published["question"]["gradingRubric"]["templateKey"], "subjective_rubric")
        self.assertEqual(published["question"]["gradingRubric"]["totalScore"], 30)
        self.assertEqual(published["question"]["resultViewKey"], "subjective")

    def test_publish_supports_199_essay_with_essay_rubric(self) -> None:
        payload = {
            "questionUid": "",
            "examCode": "199",
            "year": 2026,
            "questionId": 31,
            "answerType": "structured_text",
            "questionType": "essay",
            "section": "writing",
            "score": 30,
            "title": "199 写作题发布测试",
            "pointIds": ["199-WR-1-1"],
            "options": [],
            "answer": "需先概括原文结论和论据，再识别主要漏洞并给出针对性分析。",
            "stem": "分析下述论证中存在的主要漏洞，并说明理由。",
            "analysis": "重点看是否准确识别漏洞，并用清楚的因果或概念分析展开。",
            "subQuestions": [{"id": 1, "stem": "完成论证有效性分析"}],
            "gradingRubric": {
                "templateKey": "essay_rubric",
                "templateVersion": "v1",
                "version": "v2",
                "status": "published",
                "updatedBy": "admin",
                "updatedAt": "",
                "totalScore": 30,
                "subQuestions": [
                    {
                        "label": "审题立意",
                        "prompt": "能准确识别原论证的核心结论和关键漏洞。",
                        "questionType": "reasoning",
                        "maxScore": 8,
                        "sourceQuestionLabels": ["(1)"],
                        "sourceQuestionIndexes": [1],
                        "scoringPoints": [
                            {
                                "title": "识别漏洞",
                                "maxScore": 8,
                                "description": "指出关键漏洞，且不混淆论题。"
                            }
                        ]
                    },
                    {
                        "label": "结构组织",
                        "prompt": "分析顺序清楚，段落层次稳定。",
                        "questionType": "reasoning",
                        "maxScore": 7,
                        "sourceQuestionLabels": ["(1)"],
                        "sourceQuestionIndexes": [1],
                        "scoringPoints": [
                            {
                                "title": "层次安排",
                                "maxScore": 7,
                                "description": "按漏洞逐层展开，不堆叠判断。"
                            }
                        ]
                    },
                    {
                        "label": "论证内容",
                        "prompt": "理由充分，能解释漏洞为何削弱结论。",
                        "questionType": "reasoning",
                        "maxScore": 10,
                        "sourceQuestionLabels": ["(1)"],
                        "sourceQuestionIndexes": [1],
                        "scoringPoints": [
                            {
                                "title": "分析充分",
                                "maxScore": 10,
                                "description": "能说明漏洞与结论之间的削弱关系。"
                            }
                        ]
                    },
                    {
                        "label": "语言表达",
                        "prompt": "表述简洁、清楚，符合分析短文文体。",
                        "questionType": "reasoning",
                        "maxScore": 5,
                        "sourceQuestionLabels": ["(1)"],
                        "sourceQuestionIndexes": [1],
                        "scoringPoints": [
                            {
                                "title": "表达清楚",
                                "maxScore": 5,
                                "description": "语句通顺，分析表达明确。"
                            }
                        ]
                    }
                ],
                "extension": {
                    "dimensions": [
                        {"key": "task_response", "label": "审题立意", "maxScore": 8},
                        {"key": "organization", "label": "结构组织", "maxScore": 7},
                        {"key": "argumentation", "label": "论证内容", "maxScore": 10},
                        {"key": "language", "label": "语言表达", "maxScore": 5}
                    ],
                    "styleNotes": ["先概括原论证，再分析漏洞。"],
                    "outline": {
                        "expectedSections": ["概括原论证", "识别并分析漏洞", "总结削弱理由"]
                    }
                }
            },
            "gradingRubricDraft": {
                "templateKey": "essay_rubric",
                "templateVersion": "v1",
                "version": "v2",
                "status": "draft",
                "updatedBy": "ai",
                "updatedAt": "",
                "totalScore": 30,
                "subQuestions": [],
                "extension": {
                    "styleNotes": ["分析应针对漏洞本身，不展开价值判断。"]
                }
            },
            "overwrite": True,
        }

        response = self.client.post(
            f"{settings.api_v1_prefix}/admin/authoring/publish",
            json=payload,
            headers=self._admin_headers(),
        )

        self.assertEqual(response.status_code, 200)
        published = response.json()
        self.assertEqual(published["question"]["examCode"], "199")
        self.assertEqual(published["question"]["questionType"], "essay")
        self.assertEqual(published["question"]["section"], "writing")
        self.assertEqual(published["question"]["resultViewKey"], "essay")
        self.assertEqual(published["question"]["gradingRubric"]["templateKey"], "essay_rubric")
        self.assertEqual(published["question"]["gradingRubric"]["totalScore"], 30)
        self.assertEqual(len(published["question"]["gradingRubric"]["extension"]["dimensions"]), 4)


if __name__ == "__main__":
    unittest.main()
