"""评论内容规范化与违规检测。

该模块只负责把评论文本整理成可检测形式，并返回可直接展示给用户的违规文案；
它不处理数据库、接口层异常映射，也不关心具体限流存储后端。
"""

from __future__ import annotations

from dataclasses import dataclass
import re
import unicodedata

from app.services.comment_blocklist import (
    AD_KEYWORDS,
    BLOCKED_CONTENT_KEYWORDS,
    CONTACT_DIGITS_PATTERN,
    LINK_PATTERN,
    NON_WORD_PATTERN,
    QQ_PATTERN,
    REPEATED_CHAR_PATTERN,
    REPEATED_PHRASE_PATTERN,
    WECHAT_PATTERN,
)


SPACE_PATTERN = re.compile(r"\s+")
SEPARATOR_PATTERN = re.compile(r"[\s\-_.:：/\\|·~]+")


@dataclass(frozen=True)
class NormalizedCommentContent:
    display_text: str
    detection_text: str


def normalize_comment_content(content: str) -> NormalizedCommentContent:
    raw_text = str(content or "")
    display_text = SPACE_PATTERN.sub(" ", raw_text).strip()
    normalized = unicodedata.normalize("NFKC", display_text)
    lowered = normalized.lower()
    detection_text = SEPARATOR_PATTERN.sub("", lowered)
    return NormalizedCommentContent(display_text=display_text, detection_text=detection_text)


def detect_comment_violation(normalized: NormalizedCommentContent) -> str | None:
    content = normalized.display_text
    detection_text = normalized.detection_text

    if _contains_blocked_content(content, detection_text):
        return "评论内容不适合公开展示，请调整后再发送"
    if _contains_advertisement(content, detection_text):
        return "评论内容可能包含广告或引流信息，请调整后再发送"
    if _is_low_quality_spam(content, detection_text):
        return "评论内容重复度过高，请补充有效信息后再发送"
    return None


def _contains_blocked_content(content: str, detection_text: str) -> bool:
    haystacks = (content.lower(), detection_text)
    for keyword in BLOCKED_CONTENT_KEYWORDS:
        if any(keyword in haystack for haystack in haystacks):
            return True
    return False


def _contains_advertisement(content: str, detection_text: str) -> bool:
    lowered = content.lower()
    link_matches = LINK_PATTERN.findall(lowered)
    if len(link_matches) >= 2:
        return True

    has_ad_keyword = any(keyword in lowered or keyword in detection_text for keyword in AD_KEYWORDS)
    has_contact_pattern = bool(WECHAT_PATTERN.search(lowered) or QQ_PATTERN.search(lowered))
    has_long_digits = bool(CONTACT_DIGITS_PATTERN.search(detection_text))

    if has_ad_keyword and (has_contact_pattern or has_long_digits or link_matches):
        return True

    if (has_contact_pattern or has_long_digits) and link_matches:
        return True

    return False


def _is_low_quality_spam(content: str, detection_text: str) -> bool:
    if REPEATED_CHAR_PATTERN.search(content):
        return True
    if REPEATED_PHRASE_PATTERN.search(detection_text):
        return True

    effective_text = NON_WORD_PATTERN.sub("", detection_text)
    if len(content) >= 8 and len(effective_text) <= 2:
        return True
    if len(content) >= 10 and len(set(detection_text)) <= 2:
        return True
    return False
