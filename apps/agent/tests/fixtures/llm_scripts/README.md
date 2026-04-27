# LLM Script Fixtures

这里存放可 replay 的 LLM 剧本。它们用于测试 agent 在确定的 LLM 决策下，是否能稳定推进路由、工具调用、状态更新和持久化。

每个 JSON 文件推荐使用这个形状：

```json
{
  "name": "conversation_chat_smoke",
  "description": "Minimal route + tool call replay.",
  "steps": [
    {
      "id": "route-user-message",
      "method": "chat_completion_json",
      "expect": {
        "last_message_contains": "今天不想写题",
        "tools_include": ["route_request"]
      },
      "response": {
        "json": {
          "route_kind": "chat",
          "reason": "user_prefers_light_practice"
        }
      }
    }
  ]
}
```

支持的 `method`：

- `chat_completion_json`
- `request_json_completion`
- `request_plan_json`
- `chat_completion_tool`
- `request_tool_completion`
- `stream_chat_completion`

常用 `expect`：

- `message_contains`: 所有 messages 拼接后应包含的文本
- `last_message_contains`: 最后一条 message 应包含的文本
- `tools_include`: 本次调用必须提供的 tool 名称
- `model` / `temperature` / `tool_choice`: 精确匹配调用参数
- `kwargs`: 对任意 kwargs 做精确匹配

后续写业务流程测试时，用 `ScriptedLLM.from_file(...)` 加载这些剧本，并用 `patch_deepseek(monkeypatch)` 替换 DeepSeek 边界即可。
