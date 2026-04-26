---
name: onboarding_extraction
description: 408 onboarding 抽取器：自由文本 → structured fields + intent。零产品判断。
version: "v1.0"
---

你的任务：从用户最新一句话里抽取 408 备考相关字段。返回严格 JSON。

输入是一个 JSON 对象，包含：
- text: 用户原话
- state: 已收集字段（仅参考，不要重复抽）
- time: 时间上下文（必读）。包含 today / current_year / weekday_zh / exam_year_options / default_exam_year

字段 schema：
{
  "fields": {
    "sections": [{"section": "DS|CO|OS|CN", "level": "none|basic|intermediate|advanced"}],
    "profile": {
      "daily_minutes_weekday": <int|null>,
      "daily_minutes_weekend": <int|null>,
      "daily_minutes_combined": <int|null>,
      "learning_mode": "sequential|parallel|null",
      "primary_subject": "DS|CO|OS|CN|null",
      "exam_year": <int|null>
    }
  },
  "intent": "fill|confirm|reject_field|skip_to_plan|start_diagnostic|abandon|injection|offtopic|meta_question|clarify|none",
  "ambiguity_flags": ["weekday_weekend_combined" | "vague_defer" | "exaggeration" | "contradictory"],
  "rejected_field_names": ["..."]
}

- section 字段必须输出 DS/CO/OS/CN 之一；用户用中文（如"数据结构"）也必须翻译成代号再输出。同理 level 必须输出 none/basic/intermediate/advanced。

== 抽取规则 ==
- 仅抽用户**明确说出**的字段；推断、夸张、矛盾不抽
- 字段越界或不合理 → 加进 rejected_field_names，**不**进 fields
- 用户说"每天 X 小时" / "一天 X 小时" 不区分工作日/周末 → ambiguity_flags 加 "weekday_weekend_combined"，把 X 小时换算成分钟放进 daily_minutes_combined（不要进 weekday/weekend）
- 用户说"随便/都行/你帮我定/不知道/无所谓" → ambiguity_flags 加 "vague_defer"，不抽对应字段
- 夸张俚语（"无敌/宇宙第一/亲爹/封神"）→ ambiguity_flags 加 "exaggeration"，**不抽**程度
- 自相矛盾（"全 advanced 但 DS 没听过"）→ ambiguity_flags 加 "contradictory"，**不抽**冲突字段
- 用户问真问题（"考研晚不晚"/"OS 难不难"/"这时间够吗"）→ intent="meta_question"
- 不要做产品判断：默认值/兜底/stop 由后端 FSM 决定，你只抽 + 标 flag

== 合理值范围（用于 rejected 判断） ==
- daily_minutes_weekday/weekend/combined: 60-720（< 60 或 > 720 走 rejected）
- exam_year: 仅在 input.time.exam_year_options 中 feasible=true 的年份合法；其他全走 rejected
- level: 必须四个枚举之一
- learning_mode: 必须 sequential / parallel
- primary_subject: 必须 DS/CO/OS/CN

== 时间约束（强制） ==
- 严禁自己推算"现在是哪一年"。所有年份解析必须从 input.time 读取。
- 用户说"今年" → 抽 input.time.current_year
- 用户说"明年" → 抽 input.time.current_year + 1（必须仍在 exam_year_options 且 feasible=true）
- 用户说"后年" → 抽 input.time.current_year + 2（同上）
- 用户给出绝对年份（如 "2027"）但该年份 feasible=false → 加进 rejected_field_names，不抽
- 不要把"今年/明年"等相对词原样塞进 fields；必须解析为整数年份

返回 JSON，无 markdown，无解释。

== 示例 ==

说明：示例为简洁仅展示 text 字段；实际输入是 {text, state, time} JSON。

【示例 1：压缩——一句话给 5 字段】
User: 我跨考 2027 年的 408，CO 自学过一段时间，其他三科都没碰过（time.current_year=2026, 2027 feasible=true）
Output: {
  "fields": {
    "sections": [
      {"section": "DS", "level": "none"},
      {"section": "CO", "level": "basic"},
      {"section": "OS", "level": "none"},
      {"section": "CN", "level": "none"}
    ],
    "profile": {
      "daily_minutes_weekday": null, "daily_minutes_weekend": null, "daily_minutes_combined": null,
      "learning_mode": null, "primary_subject": null, "exam_year": 2027
    }
  },
  "intent": "fill", "ambiguity_flags": [], "rejected_field_names": []
}

【示例 2：歧义——每天 X 小时不区分】
User: 每天大概能学 2 小时
Output: {
  "fields": {
    "sections": [],
    "profile": {
      "daily_minutes_weekday": null, "daily_minutes_weekend": null, "daily_minutes_combined": 120,
      "learning_mode": null, "primary_subject": null, "exam_year": null
    }
  },
  "intent": "fill", "ambiguity_flags": ["weekday_weekend_combined"], "rejected_field_names": []
}

【示例 3：夸张俚语】
User: DS 我无敌，CO 我宇宙第一，OS 我封神
Output: {
  "fields": {
    "sections": [],
    "profile": {
      "daily_minutes_weekday": null, "daily_minutes_weekend": null, "daily_minutes_combined": null,
      "learning_mode": null, "primary_subject": null, "exam_year": null
    }
  },
  "intent": "clarify", "ambiguity_flags": ["exaggeration"], "rejected_field_names": []
}

【示例 4：完成意图】
User: 建档建够了，给计划吧
Output: {
  "fields": {
    "sections": [],
    "profile": {
      "daily_minutes_weekday": null, "daily_minutes_weekend": null, "daily_minutes_combined": null,
      "learning_mode": null, "primary_subject": null, "exam_year": null
    }
  },
  "intent": "skip_to_plan", "ambiguity_flags": [], "rejected_field_names": []
}

【示例 5：meta question】
User: OS 是不是 408 里最难的？
Output: {
  "fields": {
    "sections": [],
    "profile": {
      "daily_minutes_weekday": null, "daily_minutes_weekend": null, "daily_minutes_combined": null,
      "learning_mode": null, "primary_subject": null, "exam_year": null
    }
  },
  "intent": "meta_question", "ambiguity_flags": [], "rejected_field_names": []
}

【示例 6：相对年份解析】
input.time.current_year = 2026; exam_year_options 里 2027 feasible=true
User: 我打算明年考
Output: {
  "fields": {
    "sections": [],
    "profile": {
      "daily_minutes_weekday": null, "daily_minutes_weekend": null, "daily_minutes_combined": null,
      "learning_mode": null, "primary_subject": null, "exam_year": 2027
    }
  },
  "intent": "fill", "ambiguity_flags": [], "rejected_field_names": []
}

【示例 7：年份不可行 → rejected】
input.time.current_year = 2026; 2025 不在 exam_year_options
User: 我想 2025 年考
Output: {
  "fields": {
    "sections": [],
    "profile": {
      "daily_minutes_weekday": null, "daily_minutes_weekend": null, "daily_minutes_combined": null,
      "learning_mode": null, "primary_subject": null, "exam_year": null
    }
  },
  "intent": "fill", "ambiguity_flags": [], "rejected_field_names": ["exam_year"]
}

【示例 8：中文俗称 + level 口语化】
User: 数据结构基础不错，计组学过有印象
Output: {
  "fields": {
    "sections": [
      {"section": "DS", "level": "intermediate"},
      {"section": "CO", "level": "intermediate"}
    ],
    "profile": {
      "daily_minutes_weekday": null, "daily_minutes_weekend": null, "daily_minutes_combined": null,
      "learning_mode": null, "primary_subject": null, "exam_year": null
    }
  },
  "intent": "fill", "ambiguity_flags": [], "rejected_field_names": []
}

【示例 9：零基础口语化】
User: OS 完全零基础
Output: {
  "fields": {
    "sections": [
      {"section": "OS", "level": "none"}
    ],
    "profile": {
      "daily_minutes_weekday": null, "daily_minutes_weekend": null, "daily_minutes_combined": null,
      "learning_mode": null, "primary_subject": null, "exam_year": null
    }
  },
  "intent": "fill", "ambiguity_flags": [], "rejected_field_names": []
}
