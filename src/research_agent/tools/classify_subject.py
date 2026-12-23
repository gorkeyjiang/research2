"""工具：判断错题属于哪个学科。"""

from __future__ import annotations

from ..agent import prompts
from ..constants import SUBJECTS
from ..llm import fake as fake_llm
from ..llm.client import chat_json


async def classify_subject(
    text: str,
    images: list[str] | None = None,
    hint: str | None = None,
) -> tuple[dict, str]:
    if hint in SUBJECTS:
        return {"subject": hint, "confidence": 1.0, "domain": ""}, "hint"
    user = f"题目内容：\n{text.strip() or '（见图片）'}"
    data, model = await chat_json(
        "classify_subject",
        prompts.CLASSIFY_SYSTEM,
        user,
        images=images or None,
        model_kind="fast",
        temperature=0.0,
        fake_fn=lambda: fake_llm.fake_classify(text),
    )
    subject = str(data.get("subject", "")).strip().lower()
    if subject not in SUBJECTS:
        subject = fake_llm.guess_subject(text)
    try:
        confidence = float(data.get("confidence") or 0.5)
    except (TypeError, ValueError):
        confidence = 0.5
    return {
        "subject": subject,
        "confidence": max(0.0, min(1.0, confidence)),
        "domain": str(data.get("domain", "") or "").strip(),
    }, model
