"""
Phase 0 POC: LangGraph + DeepSeek V4 + PostgresSaver

验证三件事：
1. LangGraph StateGraph 装配 + conditional routing 能跑
2. langchain-deepseek 的 ChatDeepSeek 能调用 V4 系列（flash / pro）
3. PostgresSaver checkpointer 能跨调用持久化 state

对应 docs/kaoyan-agent/implementation/agent_runtime_rebuild_plan.md v1.5 §4 Phase 0。

模型分级：
- Router = deepseek-v4-flash（快决策，thinking 关）
- Generator = deepseek-v4-pro（结构化输出，thinking 关）
- Conversation = deepseek-v4-pro（主对话，thinking 可选）

使用：
    export LLM_AGENT_DEFAULT_API_KEY=sk-...
    export POC_POSTGRES_URL=postgresql://user:pass@localhost:5432/kaoyan_agent_poc

    pip install langgraph langchain-deepseek langgraph-checkpoint-postgres pydantic "psycopg[binary]"

    python apps/agent/phase0_poc/langgraph_deepseek_poc.py

若 langchain-deepseek 的 ChatDeepSeek 不识别 v4 模型名，
改用 langchain-openai 的 ChatOpenAI 指向 DeepSeek endpoint（见脚本底部注释的 fallback）。
"""
from __future__ import annotations

import os
import sys
from typing import TypedDict, Literal
from typing_extensions import NotRequired

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.postgres import PostgresSaver
from langchain_deepseek import ChatDeepSeek
from pydantic import BaseModel

LLM_API_KEY_ENV = "LLM_AGENT_DEFAULT_API_KEY"


# ---------------------------------------------------------------
# 1. 状态定义（对应 rebuild_plan §2.6 AgentState 简化版）
# ---------------------------------------------------------------

class AgentState(TypedDict):
    user_id: str
    user_message: str
    router_decision: NotRequired[Literal["generate_plan", "chat", "noop"]]
    generated_payload: NotRequired[dict]
    chat_response: NotRequired[str]


# ---------------------------------------------------------------
# 2. Generator 输出 schema
# ---------------------------------------------------------------

class MinimalPlanPayload(BaseModel):
    plan_id: str
    tasks: list[str]
    rationale: str


# ---------------------------------------------------------------
# 3. Provider 分级配置
# ---------------------------------------------------------------

def get_router_llm():
    """deepseek-v4-flash - 快决策"""
    return ChatDeepSeek(model="deepseek-v4-flash", temperature=0, max_tokens=50)


def get_generator_llm():
    """deepseek-v4-pro - 结构化生成，thinking 关以保证输出稳定"""
    return ChatDeepSeek(model="deepseek-v4-pro", temperature=0.3)


def get_conversation_llm():
    """deepseek-v4-pro - 主对话，thinking 可按场景开"""
    return ChatDeepSeek(model="deepseek-v4-pro", temperature=0.7)


# ---------------------------------------------------------------
# 4. Graph 节点
# ---------------------------------------------------------------

def router_node(state: AgentState) -> dict:
    """v4-flash 判断用户请求需要什么响应"""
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
    """v4-pro + structured output 生成 plan payload"""
    llm = get_generator_llm().with_structured_output(MinimalPlanPayload, method="json_mode")

    prompt = f"""为用户 {state['user_id']} 生成一份最小学习计划，并只输出 JSON object。

用户诉求：{state['user_message']}

JSON 字段：
- plan_id：uuid 格式字符串
- tasks：3-5 条学习任务字符串
- rationale：说明为何这样安排

禁止输出 Markdown、代码块或 JSON 之外的解释。"""

    payload: MinimalPlanPayload = llm.invoke(prompt)
    print(f"[generator] plan_id={payload.plan_id}, tasks={len(payload.tasks)}")
    return {"generated_payload": payload.model_dump()}


def conversation_node(state: AgentState) -> dict:
    """v4-pro 回应对话"""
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
# 6. DeepSeek 单独冒烟（与 LangGraph 解耦，验证 provider 可用）
# ---------------------------------------------------------------

def smoke_deepseek():
    try:
        llm = get_router_llm()
        response = llm.invoke("说 'ok'")
        print(f"[deepseek-flash-smoke] response={response.content[:40]!r} ✅")
    except Exception as e:
        print(f"[deepseek-flash-smoke] 调用失败: {type(e).__name__}: {e} ❌")
        raise

    try:
        llm = get_generator_llm()
        response = llm.invoke("说 'ok'")
        print(f"[deepseek-pro-smoke] response={response.content[:40]!r} ✅")
    except Exception as e:
        print(f"[deepseek-pro-smoke] 调用失败: {type(e).__name__}: {e} ❌")
        raise


# ---------------------------------------------------------------
# 7. 运行入口
# ---------------------------------------------------------------

def main():
    api_key = os.getenv(LLM_API_KEY_ENV)
    if not api_key:
        print(f"❌ {LLM_API_KEY_ENV} 未设置", file=sys.stderr)
        sys.exit(1)
    os.environ["DEEPSEEK_API_KEY"] = api_key

    postgres_url = os.getenv("POC_POSTGRES_URL")
    if not postgres_url:
        print("❌ POC_POSTGRES_URL 未设置", file=sys.stderr)
        sys.exit(1)

    # DeepSeek 两个模型冒烟（独立，不进 graph）
    print("=" * 60)
    print("DeepSeek V4 Provider 冒烟测试")
    print("=" * 60)
    smoke_deepseek()

    graph = build_graph()

    with PostgresSaver.from_conn_string(postgres_url) as checkpointer:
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


# ---------------------------------------------------------------
# Fallback：langchain-deepseek 不识别 V4 模型时，用 langchain-openai
# ---------------------------------------------------------------
#
# from langchain_openai import ChatOpenAI
#
# def get_router_llm():
#     return ChatOpenAI(
#         model="deepseek-v4-flash",
#         base_url="https://api.deepseek.com",
#         api_key=os.environ["LLM_AGENT_DEFAULT_API_KEY"],
#         temperature=0,
#         max_tokens=50,
#     )
# # ... 其余 get_*_llm 同理
