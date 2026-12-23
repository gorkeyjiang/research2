"""讲解工作流：加载上下文 → 组装提示词（LangGraph）→ 流式输出。"""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from ..db.base import session_scope
from ..db.models import Mistake
from ..llm import fake as fake_llm
from ..llm.client import stream_text
from ..services.mistakes import build_context
from ..tools.explain_mistake import explain_prompt


class ExplainState(TypedDict, total=False):
    mistake_id: int
    mode: str
    context: dict[str, Any]
    system: str
    user: str


def load_context_node(state: ExplainState) -> dict[str, Any]:
    with session_scope() as session:
        mistake = session.get(Mistake, state["mistake_id"])
        if mistake is None:
            raise ValueError("错题不存在")
        context = build_context(session, mistake)
    return {"context": context}


def build_prompt_node(state: ExplainState) -> dict[str, Any]:
    system, user = explain_prompt(state.get("mode", "standard"), state["context"])
    return {"system": system, "user": user}


_graph = None


def get_explain_graph():
    global _graph
    if _graph is None:
        graph = StateGraph(ExplainState)
        graph.add_node("load_context", load_context_node)
        graph.add_node("build_prompt", build_prompt_node)
        graph.add_edge(START, "load_context")
        graph.add_edge("load_context", "build_prompt")
        graph.add_edge("build_prompt", END)
        _graph = graph.compile()
    return _graph


async def prepare_prompt(mistake_id: int, mode: str = "standard") -> ExplainState:
    return await get_explain_graph().ainvoke({"mistake_id": mistake_id, "mode": mode})


async def stream_explanation(mistake_id: int, mode: str = "standard") -> AsyncIterator[str]:
    state = await prepare_prompt(mistake_id, mode)
    async for chunk in stream_text(
        "explain_mistake",
        state["system"],
        state["user"],
        model_kind="main",
        temperature=0.4,
        fake_text=fake_llm.fake_explain(state["context"], mode),
    ):
        yield chunk
