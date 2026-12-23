"""工具：围绕错题的多轮追问（流式，苏格拉底式引导）。"""

from __future__ import annotations

from collections.abc import AsyncIterator

from ..agent import prompts
from ..llm import fake as fake_llm
from ..llm.client import stream_text
from .explain_mistake import format_mistake_context


def tutor_system_prompt(context: dict) -> str:
    parts = [
        prompts.TUTOR_SYSTEM,
        "",
        "【当前错题】",
        format_mistake_context(context),
    ]
    if context.get("explanation"):
        parts += ["", "【此前生成的讲解（可参考）】", str(context["explanation"])[:2000]]
    return "\n".join(parts)


async def stream_tutor(
    context: dict,
    history: list[dict[str, str]],
    question: str,
) -> AsyncIterator[str]:
    fake_text = fake_llm.fake_tutor(context, question)
    async for chunk in stream_text(
        "tutor_chat",
        tutor_system_prompt(context),
        question,
        history=history,
        model_kind="main",
        temperature=0.5,
        fake_text=fake_text,
    ):
        yield chunk
