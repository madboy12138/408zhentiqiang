"""评论过滤词表与规则常量。

该模块只维护评论过滤用到的静态词表、正则和阈值，不承载业务流程。
后续如果要扩展规则或替换为更复杂的审核方案，优先在这里追加常量定义。
"""

import re


BLOCKED_CONTENT_KEYWORDS = (
    "嫖娼",
    "约炮",
    "招嫖",
    "色情",
    "黄色网站",
    "赌博",
    "博彩",
    "赌钱",
    "赌场",
    "代考",
    "枪手",
    "买答案",
    "卖答案",
    "违法交易",
)


AD_KEYWORDS = (
    "加v",
    "加微",
    "v信",
    "微信",
    "vx",
    "私聊我",
    "联系我",
    "联系方式",
    "qq群",
    "群号",
    "qq",
    "扣扣",
    "低价",
    "代做",
    "包过",
    "接单",
    "出售",
    "兼职日结",
    "返现",
)


LINK_PATTERN = re.compile(r"(https?://|www\.|[a-z0-9-]+\.(com|cn|net|org|cc|io|vip|top|xyz)\b)", re.IGNORECASE)
WECHAT_PATTERN = re.compile(r"(微信|v信|vx|加v|加微)", re.IGNORECASE)
QQ_PATTERN = re.compile(r"(qq|扣扣|群号|qq群)", re.IGNORECASE)
CONTACT_DIGITS_PATTERN = re.compile(r"\d{6,}")
REPEATED_CHAR_PATTERN = re.compile(r"(.)\1{7,}", re.DOTALL)
REPEATED_PHRASE_PATTERN = re.compile(r"(.{1,8}?)\1{2,}", re.DOTALL)
NON_WORD_PATTERN = re.compile(r"[\W_]+", re.UNICODE)


MAX_REPEATED_CHAR_COUNT = 8
MAX_COMMENTS_PER_WINDOW = 3
RATE_LIMIT_WINDOW_SECONDS = 30
DEDUPE_WINDOW_SECONDS = 15
