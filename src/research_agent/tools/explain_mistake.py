"""工具：生成错题讲解（流式）。"""

from __future__ import annotations

from collections.abc import AsyncIterator

from ..agent import prompts
from ..constants import ERROR_REASONS, EXPLAIN_MODES, QUESTION_FORMATS, SUBJECTS
from ..llm import fake as fake_llm
from ..llm.client import stream_text


def format_mistake_context(context: dict) -> str:
    lines = [
        f"学科：{SUBJECTS.get(context.get('subject', ''), context.get('subject', ''))}",
    ]
    if context.get("domain"):
        lines.append(f"细分领域：{context['domain']}")
    lines.append(f"题型：{QUESTION_FORMATS.get(context.get('question_format', ''), context.get('question_format', ''))}")
    lines.append("")
    lines.append("【题目】")
    lines.append(context.get("question_text") or "（无题目文本，仅有图片）")
    options = context.get("options") or []
    if options:
        lines.append("")
        lines.append("【选项】")
        lines.extend(str(o) for o in options)
    lines.append("")
    lines.append("【我的答案】" + (context.get("student_answer") or "（未填写）"))
    lines.append("【正确答案】" + (context.get("correct_answer") or "（未提供，请自行推导并说明）"))
    lines.append("【错因分类】" + ERROR_REASONS.get(context.get("error_reason", ""), context.get("error_reason", "")))
    lines.append("【知识点】" + ("、".join(context.get("kp_names") or []) or "（未标注）"))
    attempts = context.get("attempts") or []
    if attempts:
        recent = "，".join(f"{a.get('answered_at', '')[:10]} {a.get('result', '')}" for a in attempts[-5:])
        lines.append(f"【最近重做记录】{recent}")
    return "\n".join(lines)


def explain_prompt(mode: str, context: dict) -> tuple[str, str]:
    mode_label = EXPLAIN_MODES.get(mode, EXPLAIN_MODES["standard"])
    system = prompts.EXPLAIN_SYSTEM
    if mode == "socratic":
        system += "\n" + prompts.EXPLAIN_SOCRATIC_EXTRA
    elif mode == "simple":
        system += "\n" + prompts.EXPLAIN_SIMPLE_EXTRA
    user = f"请用「{mode_label}」风格讲解下面这道错题：\n\n{format_mistake_context(context)}"
    return system, user


async def stream_explanation(context: dict, mode: str = "standard") -> AsyncIterator[str]:
    system, user = explain_prompt(mode, context)
    fake_text = fake_llm.fake_explain(context, mode)
    async for chunk in stream_text(
        "explain_mistake",
        system,
        user,
        model_kind="main",
        temperature=0.4,
        fake_text=fake_text,
    ):
        yield chunk
