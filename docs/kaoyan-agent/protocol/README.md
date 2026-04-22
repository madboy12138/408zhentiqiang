# 协议契约索引

本目录收纳对话协议、卡片协议、集成模式与 card schema。

## 协议文档

| 文件 | 内容 |
| --- | --- |
| [agent_protocol_1_dialogue.md](./agent_protocol_1_dialogue.md) | D1-D6：消息包络、SSE、Session / Thread、Tool-calling、上下文窗口、错误处理 |
| [agent_protocol_2_cards.md](./agent_protocol_2_cards.md) | C1-C8：卡片包络、卡片注册表、Action、生命周期、更新机制、恢复规则 |
| [agent_protocol_3_integration.md](./agent_protocol_3_integration.md) | I1-I6：Pinned Cards、Suggestion Bubbles、内联子对话、证据回写、乐观 UI、通知通道 |
| [mvp_agent_protocol.md](./mvp_agent_protocol.md) | 对话协议 + 卡片协议的完整参考手册 |

## Card Schema

| 目录 | 内容 |
| --- | --- |
| [card_schemas/](./card_schemas/) | 14 份 MVP card payload JSON Schema（Slice 8 起含 `home_ask_agent_card`） |

## 关联入口

| 入口 | 内容 |
| --- | --- |
| [用户旅程](../journeys/README.md) | 协议对应的产品场景 |
| [实施设计](../implementation/README.md) | 协议在 Slice 1-8 中的实现计划 |
| [数据模型与映射](../architecture/data_model_and_mapping.md) | 协议事件对应的学习证据与映射 |
