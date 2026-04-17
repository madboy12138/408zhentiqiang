import unittest

from app.core.syllabus_config import resolve_syllabus_point_id, resolve_syllabus_point_ids
from app.services.authoring.draft_transform import build_question_row_from_source


class SyllabusConfigTestCase(unittest.TestCase):
    def test_resolve_legacy_alias_to_canonical_point_id(self) -> None:
        self.assertEqual(
            resolve_syllabus_point_id(exam_code="396", section_code="math", point_id="MATH-1-1"),
            "396-MATH-1-1",
        )

    def test_199_and_396_resolve_same_legacy_alias_to_different_canonical_ids(self) -> None:
        self.assertEqual(
            resolve_syllabus_point_ids(exam_code="396", section_code="math", point_ids=["MATH-1-1"]),
            ["396-MATH-1-1"],
        )
        self.assertEqual(
            resolve_syllabus_point_ids(exam_code="199", section_code="math", point_ids=["MATH-1-1"]),
            ["199-MATH-1-1"],
        )

    def test_301_302_303_resolve_same_legacy_alias_to_different_canonical_ids(self) -> None:
        self.assertEqual(
            resolve_syllabus_point_ids(exam_code="301", section_code="advanced_math", point_ids=["AM-1-1"]),
            ["301-AM-1-1"],
        )
        self.assertEqual(
            resolve_syllabus_point_ids(exam_code="302", section_code="advanced_math", point_ids=["AM-1-1"]),
            ["302-AM-1-1"],
        )
        self.assertEqual(
            resolve_syllabus_point_ids(exam_code="303", section_code="advanced_math", point_ids=["AM-1-1"]),
            ["303-AM-1-1"],
        )

    def test_build_question_row_from_source_rejects_legacy_point_ids(self) -> None:
        with self.assertRaisesRegex(ValueError, r"pointId MATH-1-1 不是 canonical id，请改用 199-MATH-1-1"):
            build_question_row_from_source(
                {
                    "examCode": "199",
                    "year": 2026,
                    "questionId": 1,
                    "answerType": "single_choice",
                    "questionType": "choice",
                    "section": "math",
                    "score": 18,
                    "title": "199 联调卷·函数值计算",
                    "pointIds": ["MATH-1-1"],
                    "options": [{"key": "A", "text": "12"}, {"key": "B", "text": "14"}],
                    "answer": "A",
                    "stem": "题干",
                    "analysis": "解析",
                },
                stem="题干",
                analysis="解析",
                source_label="199 联调卷·函数值计算",
            )

    def test_build_question_row_from_source_accepts_canonical_point_ids(self) -> None:
        row = build_question_row_from_source(
            {
                "examCode": "199",
                "year": 2026,
                "questionId": 1,
                "answerType": "single_choice",
                "questionType": "choice",
                "section": "math",
                "score": 18,
                "title": "199 联调卷·函数值计算",
                "pointIds": ["199-MATH-1-1"],
                "options": [{"key": "A", "text": "12"}, {"key": "B", "text": "14"}],
                "answer": "A",
                "stem": "题干",
                "analysis": "解析",
            },
            stem="题干",
            analysis="解析",
            source_label="199 联调卷·函数值计算",
        )

        self.assertEqual(row["point_ids"], ["199-MATH-1-1"])


if __name__ == "__main__":
    unittest.main()
