"""工具：从错题图片/文字中提取结构化题目。"""

from __future__ import annotations

from typing import Any

from ..agent import prompts
from ..constants import ERROR_REASON_KEYS, QUESTION_FORMAT_KEYS, SUBJECTS
from ..llm import fake as fake_llm
from ..llm.client import chat_json


def _to_str(value: Any, default: str = "") -> str:
    if value is None:
        return default
    if isinstance(value, str):
        return value.strip()
    return str(value)


def normalize_draft(data: dict, text_fallback: str = "") -> dict:
    subject = _to_str(data.get("subject"), "math").lower()
    if subject not in SUBJECTS:
        subject = fake_llm.guess_subject(text_fallback or _to_str(data.get("question_text")))
    fmt = _to_str(data.get("question_format"), "solve").lower()
    if fmt not in QUESTION_FORMAT_KEYS:
        fmt = "solve"
    reason = _to_str(data.get("error_reason"), "concept").lower()
    if reason not in ERROR_REASON_KEYS:
        reason = "concept"
    try:
        difficulty = int(data.get("difficulty") or 3)
    except (TypeError, ValueError):
        difficulty = 3
    difficulty = max(1, min(5, difficulty))
    try:
        confidence = float(data.get("subject_confidence") or 0.5)
    except (TypeError, ValueError):
        confidence = 0.5
    options = data.get("options") or []
    if not isinstance(options, list):
        options = []
    options = [_to_str(o) for o in options if _to_str(o)]
    kps_raw = data.get("knowledge_points") or []
    kps: list[dict] = []
    if isinstance(kps_raw, list):
        for item in kps_raw[:3]:
            if isinstance(item, dict):
                name = _to_str(item.get("name"))
                if not name:
                    continue
                try:
                    kp_conf = float(item.get("confidence") or 0.5)
                except (TypeError, ValueError):
                    kp_conf = 0.5
                kps.append({"name": name, "is_new": bool(item.get("is_new", False)), "confidence": kp_conf})
            elif isinstance(item, str) and item.strip():
                kps.append({"name": item.strip(), "is_new": False, "confidence": 0.5})
    return {
        "question_text": _to_str(data.get("question_text")) or text_fallback.strip(),
        "options": options,
        "question_format": fmt,
        "student_answer": _to_str(data.get("student_answer")),
        "correct_answer": _to_str(data.get("correct_answer")),
        "subject": subject,
        "subject_confidence": max(0.0, min(1.0, confidence)),
        "domain": _to_str(data.get("domain")),
        "error_reason": reason,
        "difficulty": difficulty,
        "knowledge_points": kps,
        "ai_summary": _to_str(data.get("ai_summary")),
    }


async def extract_question(
    images: list[str] | None = None,
    text: str = "",
    subject_hint: str | None = None,
    grade: str = "",
) -> tuple[dict, str]:
    hints: list[str] = []
    if subject_hint in SUBJECTS:
        hints.append(f"家长提示学科：{subject_hint}({SUBJECTS[subject_hint]})")
    if grade:
        hints.append(f"年级：{grade}")
    user = "\n".join(
        [
            *hints,
            "请识别/整理下面这道错题：",
            text.strip() or "（题目见图片）",
        ]
    )
    data, model = await chat_json(
        "extract_question",
        prompts.EXTRACT_SYSTEM,
        user,
        images=images or None,
        model_kind="main",
        temperature=0.1,
        fake_fn=lambda: fake_llm.fake_extract(text, subject_hint, grade),
    )
    draft = normalize_draft(data, text_fallback=text)
    if subject_hint in SUBJECTS:
        draft["subject"] = subject_hint
    return draft, model
