"""工具：生成一道练习题（错题变式 / 新题）。"""

from __future__ import annotations

from ..agent import prompts
from ..constants import QUESTION_FORMAT_KEYS, QUIZ_ORIGINS, SUBJECTS
from ..llm import fake as fake_llm
from ..llm.client import LLMError, chat_json


def normalize_quiz_item(data: dict) -> dict:
    stem = str(data.get("stem", "") or "").strip()
    if not stem:
        raise LLMError("生成结果缺少题干")
    qtype = str(data.get("question_type", "solve") or "solve").lower()
    if qtype not in QUESTION_FORMAT_KEYS:
        qtype = "solve"
    options = data.get("options") or []
    if not isinstance(options, list):
        options = []
    options = [str(o).strip() for o in options if str(o).strip()]
    if qtype == "choice" and len(options) < 2:
        qtype = "solve"
    answer = str(data.get("answer", "") or "").strip()
    if not answer:
        raise LLMError("生成结果缺少答案")
    return {
        "question_type": qtype,
        "stem": stem,
        "options": options,
        "answer": answer,
        "explanation_md": str(data.get("explanation_md", "") or "").strip(),
    }


async def generate_quiz_item(
    *,
    subject: str,
    kp_name: str,
    origin: str,
    difficulty: int = 3,
    grade: str = "",
    source_stem: str = "",
    source_answer: str = "",
    source_explanation: str = "",
) -> tuple[dict, str]:
    origin_label = QUIZ_ORIGINS.get(origin, origin)
    lines = [
        f"学科：{SUBJECTS.get(subject, subject)}",
        f"知识点：{kp_name}",
        f"出题类型：{origin}（{origin_label}）",
        f"难度：{difficulty}/5",
    ]
    if grade:
        lines.append(f"年级：{grade}")
    if source_stem:
        lines += ["", "【原错题】", source_stem[:3000]]
        if source_answer:
            lines.append(f"【原题答案】{source_answer}")
        if source_explanation:
            lines.append(f"【原题解析摘要】{source_explanation[:800]}")
    if origin == "variant":
        lines += ["", "请生成一道【变式题】：知识点和难度与原题一致，换数字/情境/问法，不能与原题相同。"]
    elif origin == "new":
        lines += ["", "请围绕该知识点生成一道【新题】，确保答案唯一且正确。"]
    else:
        lines += ["", "请基于原错题重新出一道同类型的题，帮助孩子再次练习。"]
    user = "\n".join(lines)
    data, model = await chat_json(
        "generate_quiz_item",
        prompts.QUIZ_ITEM_SYSTEM,
        user,
        model_kind="main",
        temperature=0.5,
        fake_fn=lambda: fake_llm.fake_quiz_item(subject, kp_name, origin, source_stem),
    )
    return normalize_quiz_item(data), model
