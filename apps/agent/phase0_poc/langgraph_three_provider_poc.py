"""
Phase 0 POC: LangGraph + Anthropic + DeepSeek + PostgresSaver

验证四件事：
1. LangGraph StateGraph 装配 + conditional routing
2. langchain-anthropic 能调用 Haiku (Router) / Sonnet (Generator) / Opus (Conversation)
3. langchain-deepseek 能作为 fallback provider 实例化和调用
4. PostgresSaver checkpointer 能跨调用持久化 state

对应 docs/kaoyan-agent/implementation/agent_runtime_rebuild_plan.md §4 Phase 0。

使用：
    # 环境变量
    export ANTHROPIC_API_KEY=sk-ant-...
    export DEEPSEEK_API_KEY=sk-...
    export POC_POSTGRES_URL=postgresql://user:pass@localhost:5432/kaoyan_agent_poc

    # 安装依赖（建议单独 venv）
    pip install langgraph langchain-anthropic langchain-deepseek pydantic psycopg[binary]

    python apps/agent/phase0_poc/langgraph_three_provider_poc.py
"""
from __future__ import annotations

import os
import sys
from typing import TypedDict, Literal
from typing_extensions import NotRequired

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.postgres import PostgresSaver
from langchain_anthropic import ChatAnthropic
from langchain_deepseek import ChatDeepSeek
from pydantic import BaseModel


# ---------------------------------------------------------------
# 1. 状态定义（对应 rebuild_plan §2.6 AgentState 的简化版）
# ---------------------------------------------------------------

class AgentState(TypedDict):
    user_id: str
    user_message: str
    router_decision: NotRequired[Literal["generate_plan", "chat", "noop"]]
    generated_payload: NotRequired[dict]
    chat_response: NotRequired[str]


# ---------------------------------------------------------------
# 2. Generator 输出 schema（Pydantic 风格）
# ---------------------------------------------------------------

class MinimalPlanPayload(BaseModel):
    plan_id: str
    tasks: list[str]
    rationale: str


# ---------------------------------------------------------------
# 3. Provider 分级配置（对应 rebuild_plan §2.1）
# ---------------------------------------------------------------

def get_router_llm():
    """Haiku 4.5 - 快决策"""
    return ChatAnthropic(
        model="claude-haiku-4-5-20251001",
        temperature=0,
        max_tokens=50,
    )


def get_generator_llm():
    """Sonnet 4.6 - 结构化生成"""
    return ChatAnthropic(
        model="claude-sonnet-4-6",
        temperature=0.3,
    )


def get_conversation_llm():
    """Opus 4.7 - 主对话"""
    return ChatAnthropic(
        model="claude-opus-4-7",
        temperature=0.7,
    )


def get_deepseek_fallback():
    """DeepSeek - 成本敏感 fallback"""
    return ChatDeepSeek(model="deepseek-chat", temperature=0.3)


# ---------------------------------------------------------------
# 4. Graph 节点
# ---------------------------------------------------------------

def router_node(state: AgentState) -> dict:
    """用 Haiku 判断用户请求需要什么响应"""
    llm = get_router_llm()
    prompt = f"""判断用户意图，仅输出下列之一：generate_plan / chat / noop

用户：{state['user_message']}

判断规则：
- generate_plan：用户想要学习计划 / 备考规划
- chat：其他对话
- noop：无需响应"""

    response = llm.invoke(prompt)
    raw = response.content.strip().lower()

    if "generate_plan" in raw:
        decision = "generate_plan"
    elif "chat" in raw:
        decision = "chat"
    else:
        decision = "noop"

    print(f"[router] raw={raw!r} → decision={decision}")
    return {"router_decision": decision}


def plan_generator_node(state: AgentState) -> dict:
    """用 Sonnet 4.6 + structured output 生成 plan payload"""
    llm = get_generator_llm().with_structured_output(MinimalPlanPayload)

    prompt = f"""为用户 {state['user_id']} 生成一份最小学习计划。

用户诉求：{state['user_message']}

要求：plan_id 用 uuid 格式；tasks 给 3-5 条；rationale 说明为何这样安排。"""

    payload: MinimalPlanPayload = llm.invoke(prompt)
    print(f"[generator] plan_id={payload.plan_id}, tasks={len(payload.tasks)}")
    return {"generated_payload": payload.model_dump()}


def conversation_node(state: AgentState) -> dict:
    """用 Opus 4.7 回应对话"""
    llm = get_conversation_llm()
    response = llm.invoke(state["user_message"])
    preview = response.content[:80] if response.content else ""
    print(f"[conversation] response={preview!r}...")
    return {"chat_response": response.content}


def persist_node(state: AgentState) -> dict:
    """模拟持久化 + SSE emit"""
    if state.get("generated_payload"):
        print(f"[persist] would write card to DB, plan_id={state['generated_payload']['plan_id']}")
    if state.get("chat_response"):
        print(f"[persist] would emit chat message via SSE")
    return state


# ---------------------------------------------------------------
# 5. Graph 装配
# ---------------------------------------------------------------

def route_after_router(state: AgentState) -> str:
    decision = state.get("router_decision", "noop")
    if decision == "generate_plan":
        return "generate"
    if decision == "chat":
        return "chat"
    return "end"


def build_graph():
    graph = StateGraph(AgentState)
    graph.add_node("router", router_node)
    graph.add_node("generate", plan_generator_node)
    graph.add_node("chat", conversation_node)
    graph.add_node("persist", persist_node)

    graph.set_entry_point("router")
    graph.add_conditional_edges(
        "router",
        route_after_router,
        {"generate": "generate", "chat": "chat", "end": END},
    )
    graph.add_edge("generate", "persist")
    graph.add_edge("chat", "persist")
    graph.add_edge("persist", END)
    return graph


# ---------------------------------------------------------------
# 6. DeepSeek 独立冒烟（与 LangGraph 解耦，只验证 provider 可用）
# ---------------------------------------------------------------

def smoke_deepseek():
    if not os.getenv("DEEPSEEK_API_KEY"):
        print("⚠️  DEEPSEEK_API_KEY 未设置，跳过 DeepSeek 冒烟")
        return
    try:
        llm = get_deepseek_fallback()
        response = llm.invoke("说'ok'")
        print(f"[deepseek-smoke] response={response.content[:40]!r} ✅")
    except Exception as e:
        print(f"[deepseek-smoke] 调用失败: {type(e).__name__}: {e} ❌")


# ---------------------------------------------------------------
# 7. 运行入口
# ---------------------------------------------------------------

def main():
    # 环境变量检查
    if not os.getenv("ANTHROPIC_API_KEY"):
        print("❌ ANTHROPIC_API_KEY 未设置", file=sys.stderr)
        sys.exit(1)

    postgres_url = os.getenv("POC_POSTGRES_URL")
    if not postgres_url:
        print("❌ POC_POSTGRES_URL 未设置", file=sys.stderr)
        sys.exit(1)

    # DeepSeek 冒烟（独立，不进 graph）
    print("=" * 60)
    print("DeepSeek Provider 冒烟测试")
    print("=" * 60)
    smoke_deepseek()

    graph = build_graph()

    with PostgresSaver.from_conn_string(postgres_url) as checkpointer:
        # 首次使用需 setup（创建 checkpoints 表）
        checkpointer.setup()
        app = graph.compile(checkpointer=checkpointer)

        # Test 1: 用户想要学习计划
        print("\n" + "=" * 60)
        print("Test 1: 生成计划（Router → Generator → Persist）")
        print("=" * 60)
        config = {"configurable": {"thread_id": "poc-user-1"}}
        result = app.invoke(
            {
                "user_id": "poc-user-1",
                "user_message": "我要考研 408，请给我做一份 30 天学习计划",
            },
            config=config,
        )
        payload = result.get("generated_payload", {})
        print(f"✅ 最终 state: decision={result.get('router_decision')}, "
              f"plan_id={payload.get('plan_id', 'N/A')}, tasks={len(payload.get('tasks', []))}")

        # Test 2: 纯对话
        print("\n" + "=" * 60)
        print("Test 2: 纯对话（Router → Conversation → Persist）")
        print("=" * 60)
        config = {"configurable": {"thread_id": "poc-user-2"}}
        result = app.invoke(
            {
                "user_id": "poc-user-2",
                "user_message": "你觉得考研数据结构难吗",
            },
            config=config,
        )
        chat_resp = result.get("chat_response", "") or ""
        print(f"✅ 最终 state: decision={result.get('router_decision')}, "
              f"response_len={len(chat_resp)}")

        # Test 3: Checkpoint 恢复
        print("\n" + "=" * 60)
        print("Test 3: Checkpoint 持久化验证")
        print("=" * 60)
        config = {"configurable": {"thread_id": "poc-user-1"}}
        checkpoint_tuple = checkpointer.get_tuple(config)
        if checkpoint_tuple:
            values = checkpoint_tuple.checkpoint.get("channel_values", {})
            print(f"✅ thread_id=poc-user-1 的 checkpoint 已保存")
            print(f"   user_id={values.get('user_id')}")
            print(f"   router_decision={values.get('router_decision')}")
        else:
            print("❌ checkpoint 未找到，持久化失败")

    print("\n" + "=" * 60)
    print("Phase 0 POC 完成")
    print("=" * 60)


if __name__ == "__main__":
    main()
