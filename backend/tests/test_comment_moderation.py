"""评论过滤规则测试。

这里覆盖评论规范化和内容违规检测，确保敏感词、广告和灌水规则稳定可回归。
"""

import unittest

from app.services.comment_moderation import detect_comment_violation, normalize_comment_content


class CommentModerationTestCase(unittest.TestCase):
    def test_normal_discussion_passes(self) -> None:
        normalized = normalize_comment_content("我觉得这题的关键是先看时间复杂度，再判断边界。")
        self.assertEqual(normalized.display_text, "我觉得这题的关键是先看时间复杂度，再判断边界。")
        self.assertIsNone(detect_comment_violation(normalized))

    def test_blocked_content_is_rejected(self) -> None:
        normalized = normalize_comment_content("这题不会就去找代考吧")
        self.assertEqual(detect_comment_violation(normalized), "评论内容不适合公开展示，请调整后再发送")

    def test_advertisement_variant_is_rejected(self) -> None:
        normalized = normalize_comment_content("不会的加 v x 123456，我可以包过")
        self.assertEqual(detect_comment_violation(normalized), "评论内容可能包含广告或引流信息，请调整后再发送")

    def test_multiple_links_are_rejected(self) -> None:
        normalized = normalize_comment_content("资料在 https://a.com 和 www.b.com 都有，快来")
        self.assertEqual(detect_comment_violation(normalized), "评论内容可能包含广告或引流信息，请调整后再发送")

    def test_repeated_characters_are_rejected(self) -> None:
        normalized = normalize_comment_content("啊啊啊啊啊啊啊啊这题太难了")
        self.assertEqual(detect_comment_violation(normalized), "评论内容重复度过高，请补充有效信息后再发送")

    def test_repeated_phrase_is_rejected(self) -> None:
        normalized = normalize_comment_content("求答案求答案求答案")
        self.assertEqual(detect_comment_violation(normalized), "评论内容重复度过高，请补充有效信息后再发送")


if __name__ == "__main__":
    unittest.main()
