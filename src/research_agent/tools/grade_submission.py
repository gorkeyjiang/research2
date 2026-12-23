"""工具：批改一道周卷题目。客观题走规则匹配，主观题/不一致时交给模型。"""

from __future__ import annotations

import re

from ..agent import prompts
from ..constants import QUESTION_FORMATS, SUBJECTS
from ..llm import fake as fake_llm
from ..llm.client import active_provider, chat_json


def extract_choice_letter(text: str) -> str:
    text = (text or "").strip().upper()
    m = re.match(r"^([A-D])", text)
    return m.group(1) if m else ""


async def grade_item(
    *,
    question_type: str,
    stem: str,
    options: list[str] | None,
    correct_answer: str,
    student_answer: str,
    explanation: str = "",
    max_score: float = 5.0,
) -> dict:
    student_answer = (student_answer or "").strip()
    correct_answer = (correct_answer or "").strip()
    if not student_answer:
        return {"is_correct": False, "score_ratio": 0.0, "feedback": "未作答"}

    # 规则可判定的情况
    if question_type == "choice":
        s_letter = extract_choice_letter(student_answer)
        c_letter = extract_choice_letter(correct_answer)
        if s_letter and c_letter:
            ok = s_letter == c_letter
            return {
                "is_correct": ok,
                "score_ratio": 1.0 if ok else 0.0,
                "feedback": "选择正确" if ok else f"正确答案是 {c_letter}",
            }
    if fake_llm.answers_match(student_answer, correct_answer):
        return {"is_correct": True, "score_ratio": 1.0, "feedback": "回答正确"}

    # 客观题答案不一致，直接判错（避免模型“放水”）
    if question_type in {"choice", "fill"}:
        return {"is_correct": False, "score_ratio": 0.0, "feedback": f"与标准答案不一致，正确答案：{correct_answer}"}

    # 解答/阅读/写作：交给模型按 rubric 评分
    if active_provider() == "fake":
        return {
            "is_correct": False,
            "score_ratio": 0.0,
            "feedback": "（演示模式）答案与标准答案不一致，配置模型后可由 AI 对解答题评分。",
        }
    user = "\n".join(
        [
            f"题型：{QUESTION_FORMATS.get(question_type, question_type)}",
            f"题目：\n{stem[:3000]}",
            "选项：" + ("；".join(options) if options else "（无）"),
            f"标准答案：{correct_answer}",
            f"参考解析：{explanation[:1500] or '（无）'}",
            f"学生作答：{student_answer}",
            f"满分：{max_score}",
        ]
    )
    try:
        data, _ = await chat_json("grade_submission", prompts.GRADE_SYSTEM, user, temperature=0.0)
        ratio = float(data.get("score_ratio", 0.0) or 0.0)
        ratio = max(0.0, min(1.0, ratio))
        return {
            "is_correct": bool(data.get("is_correct", ratio >= 0.8)),
            "score_ratio": ratio,
            "feedback": str(data.get("feedback", "") or "").strip(),
        }
    except Exception as exc:  # noqa: BLE001
        return {"is_correct": False, "score_ratio": 0.0, "feedback": f"AI 批改失败：{exc}"}
