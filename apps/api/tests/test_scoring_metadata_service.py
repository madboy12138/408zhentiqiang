import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.db.base import Base
from app.services.authoring.draft_transform import build_question_row_from_source
from app.services.scoring_metadata_service import (
    list_exam_question_type_metadata,
    resolve_question_type_semantics,
)


class ScoringMetadataServiceTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_db = tempfile.NamedTemporaryFile(prefix="scoring-metadata-tests-", suffix=".db", delete=False)
        self.temp_db.close()
        self.engine = create_engine(f"sqlite:///{Path(self.temp_db.name).as_posix()}", connect_args={"check_same_thread": False})

        @event.listens_for(self.engine, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        self.SessionLocal = sessionmaker(bind=self.engine, autocommit=False, autoflush=False)
        Base.metadata.create_all(bind=self.engine)

    def tearDown(self) -> None:
        self.engine.dispose()
        if os.path.exists(self.temp_db.name):
            os.unlink(self.temp_db.name)

    def test_resolve_question_type_semantics_for_396_comprehensive(self) -> None:
        with self.SessionLocal() as db:
            semantics = resolve_question_type_semantics(
                db,
                exam_code="396",
                section_code="math",
                answer_type="structured_text",
                question_type_code="comprehensive",
            )
            metadata_items = list_exam_question_type_metadata(db, exam_code="396", section_code="math")

        self.assertEqual(semantics["scorerKey"], "subjective_rubric")
        self.assertEqual(semantics["rubricTemplateKey"], "subjective_rubric")
        self.assertEqual(semantics["rubricVersion"], "v1")
        self.assertEqual(semantics["resultViewKey"], "subjective")
        self.assertEqual([item["code"] for item in metadata_items], ["blank", "choice", "comprehensive"])

    def test_resolve_question_type_semantics_for_333_comprehensive(self) -> None:
        with self.SessionLocal() as db:
            semantics = resolve_question_type_semantics(
                db,
                exam_code="333",
                section_code="principles",
                answer_type="structured_text",
                question_type_code="comprehensive",
            )
            metadata_items = list_exam_question_type_metadata(db, exam_code="333", section_code="principles")

        self.assertEqual(semantics["examName"], "教育综合")
        self.assertEqual(semantics["sectionLabel"], "教育学原理")
        self.assertEqual(semantics["questionTypeLabel"], "综合题")
        self.assertEqual(semantics["scorerKey"], "subjective_rubric")
        self.assertEqual(semantics["rubricTemplateKey"], "subjective_rubric")
        self.assertEqual(semantics["rubricVersion"], "v1")
        self.assertEqual(semantics["resultViewKey"], "subjective")
        self.assertEqual([item["code"] for item in metadata_items], ["choice", "comprehensive"])

    def test_resolve_question_type_semantics_for_396_essay(self) -> None:
        with self.SessionLocal() as db:
            semantics = resolve_question_type_semantics(
                db,
                exam_code="396",
                section_code="writing",
                answer_type="structured_text",
                question_type_code="essay",
            )
            metadata_items = list_exam_question_type_metadata(db, exam_code="396", section_code="writing")

        self.assertEqual(semantics["scorerKey"], "essay")
        self.assertEqual(semantics["rubricTemplateKey"], "essay_rubric")
        self.assertEqual(semantics["rubricVersion"], "v1")
        self.assertEqual(semantics["resultViewKey"], "essay")
        self.assertEqual(len(metadata_items), 1)
        self.assertEqual(metadata_items[0]["code"], "essay")

    def test_resolve_question_type_semantics_uses_config_fallback_without_runtime_seed(self) -> None:
        with (
            self.SessionLocal() as db,
            patch(
                "app.services.scoring_metadata_service.ensure_scoring_metadata_seeded",
                side_effect=AssertionError("runtime resolve should stay read-only"),
            ),
        ):
            semantics = resolve_question_type_semantics(
                db,
                exam_code="396",
                section_code="writing",
                answer_type="structured_text",
                question_type_code="essay",
            )

        self.assertEqual(semantics["scorerKey"], "essay")
        self.assertEqual(semantics["rubricTemplateKey"], "essay_rubric")
        self.assertEqual(semantics["rubricVersion"], "v1")
        self.assertEqual(semantics["resultViewKey"], "essay")

    def test_resolve_question_type_semantics_for_199_choice(self) -> None:
        with self.SessionLocal() as db:
            semantics = resolve_question_type_semantics(
                db,
                exam_code="199",
                section_code="math",
                answer_type="single_choice",
                question_type_code="choice",
            )
            metadata_items = list_exam_question_type_metadata(db, exam_code="199", section_code="math")

        self.assertEqual(semantics["examName"], "管理类综合能力")
        self.assertEqual(semantics["sectionLabel"], "数学基础")
        self.assertEqual(semantics["scorerKey"], "rule_based_objective")
        self.assertEqual(semantics["rubricTemplateKey"], "")
        self.assertEqual(semantics["resultViewKey"], "choice")
        self.assertEqual([item["code"] for item in metadata_items], ["blank", "choice"])

    def test_resolve_question_type_semantics_for_199_essay(self) -> None:
        with self.SessionLocal() as db:
            semantics = resolve_question_type_semantics(
                db,
                exam_code="199",
                section_code="writing",
                answer_type="structured_text",
                question_type_code="essay",
            )
            metadata_items = list_exam_question_type_metadata(db, exam_code="199", section_code="writing")

        self.assertEqual(semantics["examName"], "管理类综合能力")
        self.assertEqual(semantics["sectionLabel"], "写作")
        self.assertEqual(semantics["scorerKey"], "essay")
        self.assertEqual(semantics["rubricTemplateKey"], "essay_rubric")
        self.assertEqual(semantics["rubricVersion"], "v1")
        self.assertEqual(semantics["resultViewKey"], "essay")
        self.assertEqual([item["code"] for item in metadata_items], ["essay"])

    def test_resolve_question_type_semantics_for_301_blank(self) -> None:
        with self.SessionLocal() as db:
            semantics = resolve_question_type_semantics(
                db,
                exam_code="301",
                section_code="advanced_math",
                answer_type="formula_text",
                question_type_code="blank",
            )
            metadata_items = list_exam_question_type_metadata(db, exam_code="301", section_code="advanced_math")

        self.assertEqual(semantics["examName"], "数学一")
        self.assertEqual(semantics["sectionLabel"], "高等数学")
        self.assertEqual(semantics["questionTypeLabel"], "填空题")
        self.assertEqual(semantics["scorerKey"], "rule_based_blank")
        self.assertEqual(semantics["rubricTemplateKey"], "blank_formula_rubric")
        self.assertEqual(semantics["rubricVersion"], "v1")
        self.assertEqual(semantics["resultViewKey"], "blank")
        self.assertEqual([item["code"] for item in metadata_items], ["blank", "choice", "comprehensive"])

    def test_metadata_includes_blank_for_199_math_only(self) -> None:
        with self.SessionLocal() as db:
            math_items = list_exam_question_type_metadata(db, exam_code="199", section_code="math")
            logic_items = list_exam_question_type_metadata(db, exam_code="199", section_code="logic")
            ds_items = list_exam_question_type_metadata(db, exam_code="408", section_code="ds")

        self.assertEqual([item["code"] for item in math_items], ["blank", "choice"])
        self.assertEqual(math_items[0]["allowedAnswerTypes"], ["formula_text"])
        self.assertEqual(math_items[0]["rubricTemplateKey"], "blank_formula_rubric")
        self.assertEqual(math_items[0]["resultViewKey"], "blank")
        self.assertEqual([item["code"] for item in logic_items], ["choice"])
        self.assertEqual([item["code"] for item in ds_items], ["choice", "comprehensive"])

    def test_build_question_row_from_source_adds_scoring_metadata_fields(self) -> None:
        row = build_question_row_from_source(
            {
                "examCode": "396",
                "year": 2025,
                "questionId": 31,
                "answerType": "structured_text",
                "questionType": "essay",
                "section": "writing",
                "score": 20,
                "title": "396 写作题",
                "pointIds": ["396-WR-1-1"],
                "answer": "参考范文",
                "subQuestions": [{"id": 1, "stem": "完成写作"}],
                "gradingRubric": {
                    "version": "v1",
                    "status": "published",
                    "totalScore": 20,
                    "subQuestions": [],
                },
            },
            stem="请围绕效率与公平写一篇短文。",
            analysis="关注立意、结构和论证。",
            source_label="396 写作题",
        )

        self.assertEqual(row["scorer_key"], "essay")
        self.assertEqual(row["rubric_template_key"], "essay_rubric")
        self.assertEqual(row["rubric_template_version"], "v1")
        self.assertEqual(row["result_view_key"], "essay")
        self.assertEqual(row["grading_rubric"]["templateKey"], "essay_rubric")
        self.assertEqual(row["grading_rubric"]["templateVersion"], "v1")
        self.assertEqual(row["point_ids"], ["396-WR-1-1"])

    def test_build_question_row_from_source_supports_333_comprehensive(self) -> None:
        row = build_question_row_from_source(
            {
                "examCode": "333",
                "year": 2026,
                "questionId": 31,
                "answerType": "structured_text",
                "questionType": "comprehensive",
                "section": "principles",
                "score": 30,
                "title": "333 教育综合综合题",
                "pointIds": ["333-EP-4-1"],
                "answer": "参考答案",
                "subQuestions": [{"id": 1, "stem": "论述启发性教学原则"}],
                "gradingRubric": {
                    "version": "v1",
                    "status": "published",
                    "totalScore": 30,
                    "subQuestions": [
                        {
                            "label": "(1)",
                            "prompt": "论述启发性教学原则",
                            "questionType": "reasoning",
                            "maxScore": 30,
                            "sourceQuestionLabels": ["(1)"],
                            "sourceQuestionIndexes": [1],
                            "scoringPoints": [
                                {
                                    "title": "原理界定",
                                    "maxScore": 30,
                                    "description": "准确说明启发性教学原则",
                                }
                            ],
                        }
                    ],
                },
            },
            stem="论述启发性教学原则的基本要求，并结合课堂教学说明如何落实。",
            analysis="关注原理、要求与课堂运用。",
            source_label="333 综合题",
        )

        self.assertEqual(row["scorer_key"], "subjective_rubric")
        self.assertEqual(row["rubric_template_key"], "subjective_rubric")
        self.assertEqual(row["rubric_template_version"], "v1")
        self.assertEqual(row["result_view_key"], "subjective")
        self.assertEqual(row["section"], "principles")
        self.assertEqual(row["grading_rubric"]["templateKey"], "subjective_rubric")
        self.assertEqual(row["grading_rubric"]["templateVersion"], "v1")

    def test_build_question_row_from_source_supports_blank_formula(self) -> None:
        row = build_question_row_from_source(
            {
                "examCode": "301",
                "year": 2026,
                "questionId": 12,
                "answerType": "formula_text",
                "questionType": "blank",
                "section": "advanced_math",
                "score": 4,
                "title": "301 填空题",
                "pointIds": ["301-AM-1-1"],
                "answer": "",
                "subQuestions": [],
                "gradingRubric": {
                    "templateKey": "blank_formula_rubric",
                    "templateVersion": "v1",
                    "status": "published",
                    "extension": {
                        "correctAnswer": r"$\frac{1}{2}$",
                        "acceptedAliases": ["0.5"],
                        "gradingNotes": "只做规则判分。"
                    },
                },
            },
            stem="已知极限值为 __ 。",
            analysis="关注分式与小数写法。",
            source_label="301 填空题",
        )

        self.assertEqual(row["scorer_key"], "rule_based_blank")
        self.assertEqual(row["rubric_template_key"], "blank_formula_rubric")
        self.assertEqual(row["rubric_template_version"], "v1")
        self.assertEqual(row["result_view_key"], "blank")
        self.assertEqual(row["answer"], "")
        self.assertEqual(row["sub_questions"], [])
        self.assertEqual(row["grading_rubric"]["extension"]["correctAnswer"], r"$\frac{1}{2}$")
        self.assertEqual(row["point_ids"], ["301-AM-1-1"])


if __name__ == "__main__":
    unittest.main()
