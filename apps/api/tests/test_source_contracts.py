import unittest
from pathlib import Path
import tempfile

import yaml

from app.services.authoring.draft_transform import (
    build_question_row_from_source,
    validate_and_transform_file,
    validate_and_transform_payload,
)
from app.services.authoring.rubric_schema import parse_grading_rubric


REPO_ROOT = Path(__file__).resolve().parents[3]
LEGACY_SOURCE_KEYS = {
    "acceptable_aliases",
    "chapter_number",
    "content_markdown",
    "deduction_notes",
    "grading_rubric",
    "grading_rubric_draft",
    "max_score",
    "partial_policy",
    "point_id",
    "point_ids",
    "question_type",
    "question_uid",
    "result_aliases",
    "result_answer",
    "result_grading_notes",
    "scoring_points",
    "source_question_indexes",
    "source_question_labels",
    "sub_questions",
    "total_score",
    "updated_at",
    "updated_by",
}


def iter_front_matter_payloads(root: Path):
    if not root.exists():
        return
    for file_path in root.rglob("*.md"):
        raw_text = file_path.read_text(encoding="utf-8")
        normalized = raw_text.replace("\r\n", "\n")
        if not normalized.startswith("---\n"):
            continue
        end_index = normalized.find("\n---\n", 4)
        if end_index < 0:
            continue
        payload = yaml.safe_load(normalized[4:end_index]) or {}
        yield file_path, payload


def collect_legacy_keys(value, *, path: str = "") -> list[str]:
    found: list[str] = []
    if isinstance(value, dict):
        for key, nested in value.items():
            key_path = f"{path}.{key}" if path else str(key)
            if str(key) in LEGACY_SOURCE_KEYS:
                found.append(key_path)
            found.extend(collect_legacy_keys(nested, path=key_path))
    elif isinstance(value, list):
        for index, nested in enumerate(value):
            found.extend(collect_legacy_keys(nested, path=f"{path}[{index}]"))
    return found


class SourceContractTestCase(unittest.TestCase):
    def build_choice_payload(self, **overrides) -> dict:
        payload = {
            "examCode": "396",
            "year": 2025,
            "questionId": 1,
            "answerType": "single_choice",
            "questionType": "choice",
            "section": "math",
            "score": 2,
            "title": "公式校验测试题",
            "pointIds": ["396-MATH-1-1"],
            "options": [{"key": "A", "text": "A"}, {"key": "B", "text": "B"}],
            "answer": "A",
            "stem": "题干",
            "analysis": "解析",
        }
        payload.update(overrides)
        return payload

    def build_comprehensive_payload(self, **overrides) -> dict:
        payload = {
            "examCode": "396",
            "year": 2025,
            "questionId": 31,
            "answerType": "structured_text",
            "questionType": "comprehensive",
            "section": "math",
            "score": 5,
            "title": "综合题校验测试",
            "pointIds": ["396-MATH-1-1"],
            "answer": "先化简，再代入计算。",
            "stem": "题干",
            "analysis": "解析",
            "subQuestions": [{"id": "1", "stem": "第一问"}],
            "gradingRubric": {},
            "gradingRubricDraft": {},
        }
        payload.update(overrides)
        return payload

    def build_blank_payload(self, **overrides) -> dict:
        payload = {
            "examCode": "301",
            "year": 2026,
            "questionId": 12,
            "answerType": "formula_text",
            "questionType": "blank",
            "section": "advanced_math",
            "score": 4,
            "title": "blank 公式校验测试",
            "pointIds": ["301-AM-1-1"],
            "options": [],
            "answer": "",
            "stem": "已知极限值为 __ 。",
            "analysis": "关注分式写法。",
            "subQuestions": [],
            "gradingRubric": {
                "templateKey": "blank_formula_rubric",
                "templateVersion": "v1",
                "status": "published",
                "extension": {
                    "correctAnswer": r"$\frac{1}{2}$",
                    "acceptedAliases": ["0.5"],
                    "gradingNotes": "只做规则判分。",
                },
            },
            "gradingRubricDraft": {},
        }
        payload.update(overrides)
        return payload

    def test_question_source_requires_camel_case_metadata_keys(self) -> None:
        with self.assertRaisesRegex(ValueError, "pointIds"):
            build_question_row_from_source(
                {
                    "examCode": "408",
                    "questionId": 1,
                    "year": 2025,
                    "answerType": "single_choice",
                    "questionType": "choice",
                    "section": "ds",
                    "score": 2,
                    "title": "旧字段题",
                    "point_ids": ["DS-1-1"],
                    "options": [{"key": "A", "text": "A"}, {"key": "B", "text": "B"}],
                    "answer": "A",
                },
                stem="题干",
                analysis="解析",
                source_label="旧字段题",
            )

    def test_grading_rubric_ignores_legacy_snake_case_keys(self) -> None:
        rubric = parse_grading_rubric(
            {
                "total_score": 10,
                "updated_by": "legacy",
                "sub_questions": [
                    {
                        "label": "(1)",
                        "question_type": "result",
                        "max_score": 10,
                        "result_answer": "A",
                    }
                ],
            }
        )

        self.assertEqual(rubric["totalScore"], 0)
        self.assertEqual(rubric["updatedBy"], "")
        self.assertEqual(rubric["subQuestions"], [])

    def test_essay_grading_rubric_normalizes_to_fixed_dimensions(self) -> None:
        rubric = parse_grading_rubric(
            {
                "totalScore": 20,
                "subQuestions": [
                    {
                        "label": "(1)",
                        "questionType": "reasoning",
                        "maxScore": 8,
                        "prompt": "观点明确并切题",
                        "scoringPoints": [{"title": "中心观点", "maxScore": 8, "description": "观点明确"}],
                    },
                    {
                        "label": "(2)",
                        "questionType": "result",
                        "maxScore": 12,
                        "prompt": "结构完整",
                        "resultAnswer": "不应保留",
                    },
                ],
            },
            template_key="essay_rubric",
            question_type="essay",
        )

        self.assertEqual(rubric["templateKey"], "essay_rubric")
        self.assertEqual(rubric["totalScore"], 20)
        self.assertEqual([item["label"] for item in rubric["subQuestions"]], ["审题立意", "结构组织", "论证内容", "语言表达"])
        self.assertTrue(all(item["questionType"] == "reasoning" for item in rubric["subQuestions"]))
        self.assertEqual(rubric["subQuestions"][0]["sourceQuestionIndexes"], [1])
        self.assertEqual(rubric["extension"]["dimensions"][0]["key"], "task_response")
        self.assertEqual(rubric["extension"]["dimensions"][3]["label"], "语言表达")

    def test_396_2022_argument_analysis_rubric_keeps_full_score(self) -> None:
        row = build_question_row_from_source(
            {
                "examCode": "396",
                "year": 2022,
                "questionId": 56,
                "answerType": "structured_text",
                "questionType": "essay",
                "section": "writing",
                "score": 20,
                "title": "396 论述题",
                "pointIds": ["396-WR-1-1"],
                "answer": "参考答案",
                "stem": "请围绕效率与公平写一篇短文。",
                "analysis": "关注立意、结构和论证。",
                "subQuestions": [],
                "gradingRubric": {
                    "totalScore": 20,
                    "subQuestions": [
                        {
                            "label": "(1)",
                            "questionType": "reasoning",
                            "maxScore": 6,
                            "prompt": "审题立意",
                            "scoringPoints": [{"title": "中心观点", "maxScore": 6, "description": "观点明确"}],
                        },
                        {
                            "label": "(2)",
                            "questionType": "reasoning",
                            "maxScore": 4,
                            "prompt": "结构组织",
                            "scoringPoints": [{"title": "结构完整", "maxScore": 4, "description": "层次分明"}],
                        },
                        {
                            "label": "(3)",
                            "questionType": "reasoning",
                            "maxScore": 6,
                            "prompt": "论证内容",
                            "scoringPoints": [{"title": "论证充分", "maxScore": 6, "description": "论证有力"}],
                        },
                        {
                            "label": "(4)",
                            "questionType": "reasoning",
                            "maxScore": 4,
                            "prompt": "语言表达",
                            "scoringPoints": [{"title": "表达流畅", "maxScore": 4, "description": "语言通顺"}],
                        },
                    ],
                },
            },
            stem="请围绕效率与公平写一篇短文。",
            analysis="关注立意、结构和论证。",
            source_label="396 论述题",
        )
        rubric = row["grading_rubric"]

        self.assertEqual(rubric["totalScore"], 20)
        self.assertEqual(
            [item["label"] for item in rubric["subQuestions"]],
            ["审题立意", "结构组织", "论证内容", "语言表达"],
        )
        self.assertEqual([item["maxScore"] for item in rubric["subQuestions"]], [6, 4, 6, 4])
        self.assertEqual(
            [item["maxScore"] for item in rubric["extension"]["dimensions"]],
            [6, 4, 6, 4],
        )

    def test_question_payload_rejects_bare_latex_in_choice_option_text(self) -> None:
        with self.assertRaisesRegex(ValueError, r"options\[0\]\.text 检测到未包裹的 LaTeX 公式"):
            validate_and_transform_payload(
                self.build_choice_payload(
                    options=[{"key": "A", "text": r"\frac{1}{14}"}, {"key": "B", "text": "B"}],
                )
            )

    def test_question_payload_accepts_wrapped_latex_in_choice_option_text(self) -> None:
        row = validate_and_transform_payload(
            self.build_choice_payload(
                options=[{"key": "A", "text": r"$\frac{1}{14}$"}, {"key": "B", "text": "B"}],
            )
        )

        self.assertEqual(row["options"][0]["text"], r"$\frac{1}{14}$")

    def test_question_payload_accepts_inline_formula_in_stem(self) -> None:
        row = validate_and_transform_payload(
            self.build_choice_payload(
                stem=r"已知 $P(B\mid A)=\frac{1}{2}$，则正确结论是（ ）。",
            )
        )

        self.assertIn(r"$P(B\mid A)=\frac{1}{2}$", row["stem"])

    def test_question_payload_accepts_latex_commands_starting_with_n(self) -> None:
        row = validate_and_transform_payload(
            self.build_choice_payload(
                stem=r"已知 $a \neq b$，则正确结论是（ ）。",
            )
        )

        self.assertIn(r"\neq", row["stem"])

    def test_question_payload_rejects_unsupported_formula_delimiters(self) -> None:
        with self.assertRaisesRegex(ValueError, r"stem 使用了不支持的公式定界符 \\\( \\\)，请改为 \$\.\.\.\$"):
            validate_and_transform_payload(
                self.build_choice_payload(
                    stem=r"已知 \(\frac{1}{2}\) 为概率值，则结论是（ ）。",
                )
            )

    def test_question_payload_rejects_unclosed_math_delimiter(self) -> None:
        with self.assertRaisesRegex(ValueError, r"analysis 数学定界符未闭合"):
            validate_and_transform_payload(
                self.build_choice_payload(
                    analysis=r"根据题意可得 $\frac{1}{2}。",
                )
            )

    def test_question_payload_ignores_code_and_images_during_formula_validation(self) -> None:
        row = validate_and_transform_payload(
            self.build_choice_payload(
                analysis="```tex\n\\frac{1}{14}\\n\\frac{1}{7}\n```\n\n`literal\\nvalue`\n\n![题图](/question-assets/396/2025/1/demo.png)",
            )
        )

        self.assertIn("```tex", row["analysis"])

    def test_question_payload_rejects_literal_escaped_newlines_in_stem(self) -> None:
        with self.assertRaisesRegex(ValueError, r"stem 检测到字面量 \\n 残留"):
            validate_and_transform_payload(
                self.build_choice_payload(
                    stem=r"题干\n\n$$\n\int_0^1 x\,dx\n$$",
                )
            )

    def test_question_payload_rejects_literal_escaped_newlines_in_analysis(self) -> None:
        with self.assertRaisesRegex(ValueError, r"analysis 检测到字面量 \\n 残留"):
            validate_and_transform_payload(
                self.build_choice_payload(
                    analysis=r"解析第一行\n解析第二行",
                )
            )

    def test_question_payload_rejects_literal_escaped_newlines_in_choice_option_text(self) -> None:
        with self.assertRaisesRegex(ValueError, r"options\[0\]\.text 检测到字面量 \\n 残留"):
            validate_and_transform_payload(
                self.build_choice_payload(
                    options=[{"key": "A", "text": r"第一行\n第二行"}, {"key": "B", "text": "B"}],
                )
            )

    def test_question_payload_rejects_literal_escaped_newlines_in_subquestion_stem(self) -> None:
        with self.assertRaisesRegex(ValueError, r"subQuestions\[0\]\.stem 检测到字面量 \\n 残留"):
            validate_and_transform_payload(
                self.build_comprehensive_payload(
                    subQuestions=[{"id": "1", "stem": r"第一问\n第二行"}],
                )
            )

    def test_single_subjective_answer_must_use_root_answer(self) -> None:
        with self.assertRaisesRegex(ValueError, r"单题主观题答案必须写入 answer"):
            validate_and_transform_payload(
                self.build_comprehensive_payload(
                    answer="",
                    subQuestions=[{"id": "1", "stem": "第一问", "answer": "写在了小问里"}],
                )
            )

    def test_single_subjective_answer_rejects_placeholder_root_answer(self) -> None:
        with self.assertRaisesRegex(ValueError, r"answer 不能使用“见解析”或“见参考立意”这类占位文本"):
            validate_and_transform_payload(
                self.build_comprehensive_payload(
                    answer="见解析",
                    subQuestions=[{"id": "1", "stem": "第一问"}],
                )
            )

    def test_single_subjective_answer_requires_root_answer(self) -> None:
        with self.assertRaisesRegex(ValueError, r"单题主观题必须填写 answer"):
            validate_and_transform_payload(
                self.build_comprehensive_payload(
                    answer="",
                    subQuestions=[{"id": "1", "stem": "第一问"}],
                )
            )

    def test_multi_subjective_answer_must_use_subquestion_answers(self) -> None:
        with self.assertRaisesRegex(ValueError, r"多小问主观题答案必须写入 subQuestions.answer"):
            validate_and_transform_payload(
                self.build_comprehensive_payload(
                    answer="整题答案",
                    subQuestions=[
                        {"id": "1", "stem": "第一问", "answer": "答案一"},
                        {"id": "2", "stem": "第二问", "answer": "答案二"},
                    ],
                )
            )

    def test_multi_subjective_answer_requires_every_subquestion_answer(self) -> None:
        with self.assertRaisesRegex(ValueError, r"subQuestions\[1\]\.answer 不能为空"):
            validate_and_transform_payload(
                self.build_comprehensive_payload(
                    answer="",
                    subQuestions=[
                        {"id": "1", "stem": "第一问", "answer": "答案一"},
                        {"id": "2", "stem": "第二问"},
                    ],
                )
            )

    def test_multi_subjective_answer_rejects_placeholder_subquestion_answer(self) -> None:
        with self.assertRaisesRegex(ValueError, r"subQuestions\[0\]\.answer 不能使用“见解析”或“见参考立意”这类占位文本"):
            validate_and_transform_payload(
                self.build_comprehensive_payload(
                    answer="",
                    subQuestions=[
                        {"id": "1", "stem": "第一问", "answer": "见参考立意"},
                        {"id": "2", "stem": "第二问", "answer": "答案二"},
                    ],
                )
            )

    def test_blank_payload_rejects_bare_latex_in_correct_answer(self) -> None:
        with self.assertRaisesRegex(
            ValueError,
            r"gradingRubric\.extension\.correctAnswer 检测到未包裹的 LaTeX 公式",
        ):
            validate_and_transform_payload(
                self.build_blank_payload(
                    gradingRubric={
                        "templateKey": "blank_formula_rubric",
                        "templateVersion": "v1",
                        "status": "published",
                        "extension": {
                            "correctAnswer": r"\frac{1}{2}",
                            "acceptedAliases": ["0.5"],
                            "gradingNotes": "只做规则判分。",
                        },
                    }
                )
            )

    def test_blank_payload_rejects_literal_escaped_newlines_in_correct_answer(self) -> None:
        with self.assertRaisesRegex(
            ValueError,
            r"gradingRubric\.extension\.correctAnswer 检测到字面量 \\n 残留",
        ):
            validate_and_transform_payload(
                self.build_blank_payload(
                    gradingRubric={
                        "templateKey": "blank_formula_rubric",
                        "templateVersion": "v1",
                        "status": "published",
                        "extension": {
                            "correctAnswer": r"$x\n=1$",
                            "acceptedAliases": ["1"],
                            "gradingNotes": "只做规则判分。",
                        },
                    }
                )
            )

    def test_question_payload_ignores_legacy_question_uid_key(self) -> None:
        row = validate_and_transform_payload(
            {
                "examCode": "408",
                "question_uid": "legacy-uid",
                "year": 2025,
                "questionId": 1,
                "answerType": "single_choice",
                "questionType": "choice",
                "section": "ds",
                "score": 2,
                "title": "payload 题",
                "pointIds": ["408-DS-1-1"],
                "options": [{"key": "A", "text": "A"}, {"key": "B", "text": "B"}],
                "answer": "A",
                "stem": "题干",
                "analysis": "解析",
            }
        )

        self.assertNotIn("question_uid", row)

    def test_canonical_front_matter_has_no_legacy_source_keys(self) -> None:
        payload = {
            "examCode": "396",
            "year": 2025,
            "questionId": 1,
            "answerType": "single_choice",
            "questionType": "choice",
            "section": "math",
            "score": 2,
            "title": "公式校验测试题",
            "pointIds": ["396-MATH-1-1"],
        }

        self.assertEqual(collect_legacy_keys(payload), [])

    def test_question_payload_accepts_canonical_point_ids(self) -> None:
        row = validate_and_transform_payload(self.build_choice_payload())

        self.assertEqual(row["point_ids"], ["396-MATH-1-1"])

    def test_question_payload_rejects_legacy_point_ids(self) -> None:
        with self.assertRaisesRegex(ValueError, r"pointId MATH-1-1 不是 canonical id，请改用 396-MATH-1-1"):
            validate_and_transform_payload(self.build_choice_payload(pointIds=["MATH-1-1"]))

    def test_question_source_file_rejects_legacy_point_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            file_path = Path(tmp_dir) / "legacy.md"
            file_path.write_text(
                "---\n"
                "examCode: '396'\n"
                "year: 2025\n"
                "questionId: 1\n"
                "answerType: single_choice\n"
                "questionType: choice\n"
                "section: math\n"
                "score: 2\n"
                "title: 旧题源\n"
                "pointIds:\n"
                "- MATH-1-1\n"
                "options:\n"
                "- key: A\n"
                "  text: A\n"
                "- key: B\n"
                "  text: B\n"
                "answer: A\n"
                "---\n"
                "\n"
                "# 题干\n",
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, r"pointId MATH-1-1 不是 canonical id，请改用 396-MATH-1-1"):
                validate_and_transform_file(file_path, 2025, "396")

    def test_199_2026_sample_pack_exists(self) -> None:
        exam_root = REPO_ROOT / "content" / "questions" / "199" / "2026"
        self.assertTrue(exam_root.exists())
        self.assertEqual(
            sorted(int(file_path.stem) for file_path in exam_root.glob("*.md")),
            [1, 2, 3, 4, 5, 6, 7, 8, 31, 32],
        )

    def test_301_2026_sample_pack_exists(self) -> None:
        exam_root = REPO_ROOT / "content" / "questions" / "301" / "2026"
        self.assertTrue(exam_root.exists())
        self.assertEqual(
            sorted(int(file_path.stem) for file_path in exam_root.glob("*.md")),
            [1, 2, 3, 4, 5, 6, 21, 22, 23],
        )

    def test_302_and_303_have_smoke_question_sources(self) -> None:
        for exam_code in ("302", "303"):
            exam_root = REPO_ROOT / "content" / "questions" / exam_code / "2026"
            self.assertTrue(exam_root.exists())
            self.assertEqual(sorted(int(file_path.stem) for file_path in exam_root.glob("*.md")), [1])

    def test_all_question_sources_pass_contract_validation(self) -> None:
        question_root = REPO_ROOT / "content" / "questions"
        checked = 0
        for file_path in question_root.glob("*/*/*.md"):
            validate_and_transform_file(file_path, int(file_path.parent.name), file_path.parent.parent.name)
            checked += 1
        self.assertGreater(checked, 0)


if __name__ == "__main__":
    unittest.main()
