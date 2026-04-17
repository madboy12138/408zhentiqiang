import unittest

from app.services.grading_rubric_generation import (
    build_exam_rubric_context,
    generation_system_prompt,
    generation_user_prompt,
)
from app.services.subjective_ocr_service import ocr_system_prompt, ocr_user_prompt
from app.services.subjective_grading_service import (
    build_exam_grading_context,
    grading_system_prompt,
    grading_user_prompt,
)
from tests.support import build_question


class GradingAiContextTestCase(unittest.TestCase):
    def test_408_grading_prompt_contains_exam_context(self) -> None:
        question = build_question(
            question_uid="q_prompt_408",
            exam_code="408",
            year=2025,
            question_id=41,
            type="subjective",
            subject="os",
            title="408 主观题",
            stem="说明进程切换的关键步骤。",
            analysis="需要覆盖保存现场和恢复现场。",
            point_ids=["408-OS-1-1"],
            options=[],
            answer="保存现场并恢复现场。",
            sub_questions=[{"id": 1, "stem": "说明关键步骤"}],
        )

        exam_context = build_exam_grading_context(question=question)
        prompt = grading_system_prompt(exam_context)
        user_prompt = grading_user_prompt(
            question=question,
            exam_context=exam_context,
            grading_rubric={"status": "published", "totalScore": 10, "subQuestions": []},
            answer_text="先保存现场，再恢复现场。",
        )

        self.assertIn("examCode=408", prompt)
        self.assertIn("计算机学科专业基础 / 操作系统 / 综合题", prompt)
        self.assertIn('"examCode": "408"', user_prompt)

    def test_396_grading_prompt_contains_exam_context_without_fixed_408_role(self) -> None:
        question = build_question(
            question_uid="q_prompt_396",
            exam_code="396",
            year=2025,
            question_id=31,
            type="subjective",
            subject="writing",
            title="396 写作题",
            stem="围绕效率与公平写一篇短文。",
            analysis="需要有明确立意、论证和结论。",
            point_ids=["396-WR-1-1"],
            options=[],
            answer="效率与公平需要平衡。",
            sub_questions=[{"id": 1, "stem": "完成写作"}],
            question_type="essay",
        )

        exam_context = build_exam_grading_context(question=question)
        prompt = grading_system_prompt(exam_context)
        user_prompt = grading_user_prompt(
            question=question,
            exam_context=exam_context,
            grading_rubric={"status": "published", "totalScore": 20, "subQuestions": []},
            answer_text="文章正文",
        )

        self.assertIn("examCode=396", prompt)
        self.assertIn("经济类综合能力 / 写作 / 写作题", prompt)
        self.assertNotIn("严谨的 408", prompt)
        self.assertIn('"questionTypeLabel": "写作题"', user_prompt)

    def test_396_rubric_generation_prompt_contains_exam_context_without_fixed_408_role(self) -> None:
        exam_context = build_exam_rubric_context(exam_code="396", section="writing", question_type="essay")
        prompt = generation_system_prompt(exam_context)
        user_prompt = generation_user_prompt(
            "396 写作题",
            "请围绕效率与公平写作。",
            {"referenceAnswer": "参考范文", "analysis": "关注论证结构。"},
            exam_context,
        )

        self.assertIn("examCode=396", prompt)
        self.assertIn("经济类综合能力 / 写作 / 写作题", prompt)
        self.assertNotIn("严谨的 408", prompt)
        self.assertIn('"sectionLabel": "写作"', user_prompt)
        self.assertIn("固定输出四个评分维度", user_prompt)
        self.assertIn('"templateKey": "essay_rubric"', user_prompt)

    def test_396_ocr_prompt_contains_exam_context_without_fixed_408_role(self) -> None:
        exam_context = build_exam_rubric_context(exam_code="396", section="writing", question_type="essay")
        prompt = ocr_system_prompt(exam_context)
        user_prompt = ocr_user_prompt("396 写作题", "请围绕效率与公平写作。", exam_context)

        self.assertIn("examCode=396", prompt)
        self.assertIn("经济类综合能力 / 写作 / 写作题", prompt)
        self.assertNotIn("严谨的 408", prompt)
        self.assertIn('"examCode": "396"', user_prompt)

    def test_333_grading_prompt_contains_exam_context(self) -> None:
        question = build_question(
            question_uid="q_prompt_333",
            exam_code="333",
            year=2026,
            question_id=31,
            type="subjective",
            subject="principles",
            title="333 综合题",
            stem="论述启发性教学原则的基本要求。",
            analysis="需要说明原理、要求与课堂落实。",
            point_ids=["333-EP-4-1"],
            options=[],
            answer="参考答案",
            sub_questions=[{"id": 1, "stem": "论述启发性教学原则"}],
            question_type="comprehensive",
        )

        exam_context = build_exam_grading_context(question=question)
        prompt = grading_system_prompt(exam_context)
        user_prompt = grading_user_prompt(
            question=question,
            exam_context=exam_context,
            grading_rubric={"status": "published", "totalScore": 30, "subQuestions": []},
            answer_text="学生作答",
        )

        self.assertIn("examCode=333", prompt)
        self.assertIn("教育综合 / 教育学原理 / 综合题", prompt)
        self.assertIn('"examCode": "333"', user_prompt)
        self.assertIn('"questionTypeLabel": "综合题"', user_prompt)

    def test_333_rubric_generation_prompt_uses_subjective_template(self) -> None:
        exam_context = build_exam_rubric_context(exam_code="333", section="principles", question_type="comprehensive")
        prompt = generation_system_prompt(exam_context)
        user_prompt = generation_user_prompt(
            "333 综合题",
            "论述启发性教学原则的基本要求。",
            {"referenceAnswer": "参考答案", "analysis": "关注原理与运用。"},
            exam_context,
        )

        self.assertIn("examCode=333", prompt)
        self.assertIn("教育综合 / 教育学原理 / 综合题", prompt)
        self.assertNotIn("固定输出四个评分维度", user_prompt)
        self.assertIn('"rubricTemplateKey": "subjective_rubric"', user_prompt)
        self.assertIn('"sectionLabel": "教育学原理"', user_prompt)


if __name__ == "__main__":
    unittest.main()
