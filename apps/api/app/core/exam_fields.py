from __future__ import annotations


ANSWER_TYPE_SINGLE_CHOICE = "single_choice"
ANSWER_TYPE_MULTIPLE_CHOICE = "multiple_choice"
ANSWER_TYPE_TEXT = "text"
ANSWER_TYPE_STRUCTURED_TEXT = "structured_text"
ANSWER_TYPE_FORMULA_TEXT = "formula_text"

ANSWER_TYPE_SET = {
    ANSWER_TYPE_SINGLE_CHOICE,
    ANSWER_TYPE_MULTIPLE_CHOICE,
    ANSWER_TYPE_TEXT,
    ANSWER_TYPE_STRUCTURED_TEXT,
    ANSWER_TYPE_FORMULA_TEXT,
}

OPTION_SELECTION_ANSWER_TYPES = {
    ANSWER_TYPE_SINGLE_CHOICE,
    ANSWER_TYPE_MULTIPLE_CHOICE,
}

TEXTUAL_ANSWER_TYPES = {
    ANSWER_TYPE_TEXT,
    ANSWER_TYPE_STRUCTURED_TEXT,
}

FORMULA_TEXT_ANSWER_TYPES = {
    ANSWER_TYPE_FORMULA_TEXT,
}

IMMEDIATE_SCORING_ANSWER_TYPES = OPTION_SELECTION_ANSWER_TYPES | FORMULA_TEXT_ANSWER_TYPES


def normalize_answer_type(value: object) -> str:
    normalized = str(value or "").strip().lower()
    return normalized if normalized in ANSWER_TYPE_SET else ""


def answer_type_uses_option_selection(answer_type: object) -> bool:
    return normalize_answer_type(answer_type) in OPTION_SELECTION_ANSWER_TYPES


def answer_type_uses_text_submission(answer_type: object) -> bool:
    return normalize_answer_type(answer_type) in TEXTUAL_ANSWER_TYPES


def answer_type_uses_formula_submission(answer_type: object) -> bool:
    return normalize_answer_type(answer_type) in FORMULA_TEXT_ANSWER_TYPES


def answer_type_uses_immediate_scoring(answer_type: object) -> bool:
    return normalize_answer_type(answer_type) in IMMEDIATE_SCORING_ANSWER_TYPES
