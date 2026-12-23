"""业务常量：学科、错因、题型、状态。"""

from __future__ import annotations

SUBJECTS: dict[str, str] = {
    "chinese": "语文",
    "math": "数学",
    "english": "英语",
    "science": "自然科学",
}
SUBJECT_KEYS = list(SUBJECTS.keys())

ERROR_REASONS: dict[str, str] = {
    "concept": "概念不清",
    "reading": "审题失误",
    "calculation": "计算错误",
    "method": "方法不当",
    "memory": "记忆不牢",
    "expression": "表达不规范",
    "careless": "粗心大意",
}
ERROR_REASON_KEYS = list(ERROR_REASONS.keys())

QUESTION_FORMATS: dict[str, str] = {
    "choice": "选择题",
    "fill": "填空题",
    "solve": "解答题",
    "reading": "阅读理解",
    "writing": "作文/写作",
    "other": "其他",
}
QUESTION_FORMAT_KEYS = list(QUESTION_FORMATS.keys())

MISTAKE_STATUSES: dict[str, str] = {
    "open": "待复习",
    "learning": "学习中",
    "mastered": "已掌握",
    "archived": "已归档",
}

EXPLAIN_MODES: dict[str, str] = {
    "standard": "标准讲解",
    "socratic": "引导式讲解",
    "simple": "更简单的讲法",
}

QUIZ_ORIGINS: dict[str, str] = {
    "redo": "错题重做",
    "variant": "错题变式",
    "new": "新题",
}
