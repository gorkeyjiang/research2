"""演示模式（无 API Key / 测试用）的确定性占位输出。绝不冒充真实 AI 结果，输出里都会标明“演示模式”。"""

from __future__ import annotations

import re
from typing import Any

from ..constants import ERROR_REASONS, SUBJECTS

DEMO_KP = {
    "chinese": "记叙文阅读",
    "math": "四则混合运算",
    "english": "词义辨析",
    "science": "实验设计与操作",
}

_MATH_HINTS = ["计算", "方程", "面积", "周长", "体积", "分数", "小数", "百分数", "三角形", "等于", "解方程", "×", "÷", "√", "化简", "共多少", "还剩"]
_SCIENCE_HINTS = ["实验", "植物", "动物", "电流", "磁", "浮力", "光", "热", "细胞", "地球", "太阳", "月球", "溶解", "蒸发", "天气", "生态", "力", "电路", "化学", "生物", "地理"]
_CHINESE_HINTS = ["拼音", "成语", "近义词", "反义词", "病句", "标点", "阅读", "作文", "默写", "古诗", "修辞", "造句", "课文", "字词"]


def guess_subject(text: str) -> str:
    text = text or ""
    letters = len(re.findall(r"[A-Za-z]", text))
    cjk = len(re.findall(r"[\u4e00-\u9fff]", text))
    digits = len(re.findall(r"\d", text))
    if letters >= 8 and letters > cjk:
        return "english"
    if any(k in text for k in _CHINESE_HINTS):
        return "chinese"
    if any(k in text for k in _SCIENCE_HINTS):
        return "science"
    if any(k in text for k in _MATH_HINTS) or (digits >= 2 and re.search(r"[+\-*/=<>×÷]", text)):
        return "math"
    return "chinese" if cjk else "math"


def fake_extract(text: str, subject_hint: str | None, grade: str = "") -> dict:
    subject = subject_hint if subject_hint in SUBJECTS else guess_subject(text)
    question_text = (text or "").strip() or "（演示模式：未识别图片内容，请手动输入或修改题目）"
    options: list[str] = []
    if re.search(r"\bA[\.、\)]", question_text):
        options = ["A. ...", "B. ...", "C. ...", "D. ..."]
    elif "____" in question_text or "（  ）" in question_text or "( )" in question_text:
        options = []
    question_format = "choice" if options else "solve"
    reason = "calculation" if subject == "math" and re.search(r"\d", question_text) else "concept"
    return {
        "question_text": question_text,
        "options": options,
        "question_format": question_format,
        "student_answer": "",
        "correct_answer": "",
        "subject": subject,
        "subject_confidence": 0.35,
        "domain": "",
        "error_reason": reason,
        "difficulty": 3,
        "knowledge_points": [{"name": DEMO_KP[subject], "is_new": False, "confidence": 0.3}],
        "ai_summary": "演示模式：未调用真实大模型，以上为占位识别结果，请核对后修改。",
    }


def fake_classify(text: str) -> dict:
    subject = guess_subject(text)
    return {"subject": subject, "confidence": 0.35, "domain": ""}


def fake_tag_knowledge_points(subject: str, existing_names: list[str]) -> dict:
    preferred = DEMO_KP.get(subject, "")
    name = preferred if preferred in existing_names else (existing_names[0] if existing_names else preferred or "待定知识点")
    return {"knowledge_points": [{"name": name, "is_new": False, "confidence": 0.3}]}


def fake_explain(context: dict[str, Any], mode: str = "standard") -> str:
    subject = SUBJECTS.get(context.get("subject", ""), context.get("subject", ""))
    reason = ERROR_REASONS.get(context.get("error_reason", ""), context.get("error_reason", ""))
    kps = "、".join(context.get("kp_names") or []) or "（未标注）"
    return "\n".join(
        [
            "> ⚠️ 当前为**演示模式**（未配置模型 API Key），以下是固定模板，不是对题目的真实讲解。",
            "",
            "### 一、题目重述",
            f"- 学科：{subject} ｜ 知识点：{kps}",
            "",
            (context.get("question_text") or "（无题目文本）"),
            "",
            "### 二、错因诊断",
            f"- 你的答案：{context.get('student_answer') or '（未填写）'}",
            f"- 正确答案：{context.get('correct_answer') or '（未填写）'}",
            f"- 可能错因：{reason}",
            "",
            "### 三、正确思路",
            "1. 先圈出题目中的条件和问题，确认要求的是什么。",
            "2. 回忆与本题相关的知识点和公式/规则。",
            "3. 分步解答，每一步写清依据。",
            "4. 把结果代回题目检验是否合理。",
            "",
            "### 四、易错提醒",
            f"- 这道题暴露的核心问题是「{reason}」，下次先慢读题再动笔。",
            "",
            "### 五、变式练习",
            "（演示模式不生成真实题目。配置模型后，这里会给出一道同类变式题和答案。）",
            "",
            f"*讲解模式：{mode}*",
        ]
    )


def fake_tutor(context: dict[str, Any], question: str) -> str:
    return (
        "（演示模式回复）我先不直接给答案，我们一起想：\n\n"
        f"你问的是：「{question}」\n\n"
        "1. 题目最后要求我们求什么？\n"
        "2. 已知条件里哪些信息还没用到？\n"
        "3. 你觉得卡在第几步了？\n\n"
        "把你的想法发给我，我们一步步来。配置模型 API Key 后，这里会给出针对性的讲解。"
    )


def fake_quiz_item(subject: str, kp_name: str, origin: str, source_stem: str = "") -> dict:
    subject_label = SUBJECTS.get(subject, subject)
    if origin == "redo" and source_stem:
        stem = source_stem
    else:
        stem = f"【演示模式·{subject_label}】请完成一道关于「{kp_name}」的练习：\n（配置模型后，这里会自动生成{'变式题' if origin == 'variant' else '新题'}，题目真实可用。）"
    return {
        "question_type": "solve",
        "stem": stem,
        "options": [],
        "answer": "演示答案",
        "explanation_md": "演示模式生成的占位解析，请配置模型 API Key 后重新生成。",
    }


def normalize_answer(text: str) -> str:
    text = (text or "").strip().lower()
    text = re.sub(r"\s+", "", text)
    text = re.sub(r"[。，、；：\.\,\;\:\!\?！？\(\)（）\[\]【】]", "", text)
    return text


def answers_match(student: str, correct: str) -> bool:
    a, b = normalize_answer(student), normalize_answer(correct)
    if not a or not b:
        return False
    if a == b:
        return True
    # 选择题：学生只写字母，正确答案是 "B. xxx" 形式
    if len(a) == 1 and b[:1] == a and (len(b) == 1 or b[1:2] in {"", "、", "。", ".", "）”", ")"} or not b[1:2].isalnum()):
        return True
    if len(b) == 1 and a[:1] == b and (len(a) == 1 or not a[1:2].isalnum()):
        return True
    return False
