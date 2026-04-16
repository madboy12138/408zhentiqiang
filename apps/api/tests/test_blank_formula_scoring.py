from types import SimpleNamespace
import unittest

from app.services.blank_scoring import (
    build_blank_scoring_result,
    normalize_formula_latex_v1,
)


class BlankFormulaScoringTestCase(unittest.TestCase):
    def test_normalize_formula_latex_v1_removes_delimiters_wrappers_and_trailing_zeros(self) -> None:
        self.assertEqual(normalize_formula_latex_v1(r"$\left(1.5000\right)$"), "(1.5)")
        self.assertEqual(normalize_formula_latex_v1(r"\dfrac{1.0}{2.00}"), r"\frac{1}{2}")

    def test_build_blank_scoring_result_matches_correct_answer_and_alias(self) -> None:
        question = SimpleNamespace(question_type="blank")
        rubric = {
            "extension": {
                "correctAnswer": r"\frac{1}{2}",
                "acceptedAliases": ["0.50", r"\tfrac{1}{2}"],
                "gradingNotes": "只做规则判分。",
            }
        }

        correct_result = build_blank_scoring_result(
            question=question,
            grading_rubric=rubric,
            answer_text=r"$\dfrac{1.0}{2.00}$",
            item_score=4,
        )
        alias_result = build_blank_scoring_result(
            question=question,
            grading_rubric=rubric,
            answer_text="0.500",
            item_score=4,
        )
        wrong_result = build_blank_scoring_result(
            question=question,
            grading_rubric=rubric,
            answer_text=r"\frac{2}{3}",
            item_score=4,
        )

        self.assertEqual(correct_result["awardedScore"], 4)
        self.assertEqual(correct_result["extension"]["matchStatus"], "matched")
        self.assertEqual(correct_result["extension"]["matchedAnswer"], r"\frac{1}{2}")

        self.assertEqual(alias_result["awardedScore"], 4)
        self.assertEqual(alias_result["extension"]["matchStatus"], "matched")
        self.assertEqual(alias_result["extension"]["matchedAnswer"], "0.50")

        self.assertEqual(wrong_result["awardedScore"], 0)
        self.assertEqual(wrong_result["extension"]["matchStatus"], "unmatched")
        self.assertEqual(
            wrong_result["extension"]["acceptedAnswers"],
            [r"\frac{1}{2}", "0.50", r"\tfrac{1}{2}"],
        )


if __name__ == "__main__":
    unittest.main()
