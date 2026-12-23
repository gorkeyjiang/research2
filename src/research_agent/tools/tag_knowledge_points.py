"""工具：给错题标注知识点（优先从已有知识点树中选择，保证薄弱点统计口径一致）。"""

from __future__ import annotations

from ..agent import prompts
from ..llm import fake as fake_llm
from ..llm.client import chat_json


async def tag_knowledge_points(subject: str, text: str, existing_names: list[str]) -> tuple[list[dict], str]:
    user = "\n".join(
        [
            f"学科：{subject}",
            f"题目：\n{(text or '').strip()[:4000]}",
            "",
            "【已有知识点】",
            "、".join(existing_names),
        ]
    )
    data, model = await chat_json(
        "tag_knowledge_points",
        prompts.TAG_SYSTEM,
        user,
        model_kind="fast",
        temperature=0.0,
        fake_fn=lambda: fake_llm.fake_tag_knowledge_points(subject, existing_names),
    )
    raw = data.get("knowledge_points") or []
    result: list[dict] = []
    if isinstance(raw, list):
        for item in raw[:3]:
            if not isinstance(item, dict):
                continue
            name = str(item.get("name", "") or "").strip()
            if not name:
                continue
            try:
                confidence = float(item.get("confidence") or 0.5)
            except (TypeError, ValueError):
                confidence = 0.5
            result.append(
                {
                    "name": name,
                    "is_new": bool(item.get("is_new", False)) or name not in existing_names,
                    "confidence": max(0.0, min(1.0, confidence)),
                }
            )
    if not result:
        result = fake_llm.fake_tag_knowledge_points(subject, existing_names)
    return result, model
