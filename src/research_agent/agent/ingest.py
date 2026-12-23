"""入库工作流：识题(图片/文字) → 学科分类 → 知识点打标签。"""

from __future__ import annotations

from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from ..constants import SUBJECTS
from ..db.base import session_scope
from ..services.mistakes import find_kp, list_kp_rows
from ..tools.classify_subject import classify_subject
from ..tools.extract_question import extract_question
from ..tools.tag_knowledge_points import tag_knowledge_points


class IngestState(TypedDict, total=False):
    images: list[str]
    text: str
    subject_hint: str | None
    grade: str
    draft: dict[str, Any]
    model: str


async def extract_node(state: IngestState) -> dict[str, Any]:
    draft, model = await extract_question(
        images=state.get("images") or [],
        text=state.get("text") or "",
        subject_hint=state.get("subject_hint"),
        grade=state.get("grade") or "",
    )
    return {"draft": draft, "model": model}


async def classify_node(state: IngestState) -> dict[str, Any]:
    draft = dict(state["draft"])
    hint = state.get("subject_hint")
    if hint in SUBJECTS:
        draft["subject"] = hint
        draft["subject_confidence"] = 1.0
        return {"draft": draft}
    if float(draft.get("subject_confidence") or 0) >= 0.6:
        return {}
    result, _ = await classify_subject(state.get("text") or draft.get("question_text", ""), None, None)
    draft["subject"] = result["subject"]
    draft["subject_confidence"] = max(float(draft.get("subject_confidence") or 0), float(result.get("confidence") or 0))
    if result.get("domain") and not draft.get("domain"):
        draft["domain"] = result["domain"]
    return {"draft": draft}


async def tag_node(state: IngestState) -> dict[str, Any]:
    draft = dict(state["draft"])
    subject = draft.get("subject") or "math"
    with session_scope() as session:
        rows = list_kp_rows(session, subject)
        existing = [row.name for row in rows]
        matched: dict[str, tuple[int | None, str]] = {}
        for item in list(draft.get("knowledge_points") or []):
            name = str(item.get("name", "")).strip()
            if not name or name in matched:
                continue
            kp = find_kp(session, subject, name, rows)
            matched[name] = (kp.id if kp else None, kp.name if kp else name)

    suggestions, _ = await tag_knowledge_points(subject, draft.get("question_text", ""), existing)
    merged: list[dict[str, Any]] = []
    seen: set[str] = set()
    for item in list(draft.get("knowledge_points") or []) + suggestions:
        name = str(item.get("name", "")).strip()
        if not name or name in seen:
            continue
        seen.add(name)
        kp_id, canonical = matched.get(name, (None, name))
        merged.append(
            {
                "name": canonical,
                "kp_id": kp_id,
                "is_new": kp_id is None,
                "confidence": float(item.get("confidence") or 0.5),
            }
        )
    draft["knowledge_points"] = merged[:3]
    return {"draft": draft}


_graph = None


def get_ingest_graph():
    global _graph
    if _graph is None:
        graph = StateGraph(IngestState)
        graph.add_node("extract", extract_node)
        graph.add_node("classify", classify_node)
        graph.add_node("tag", tag_node)
        graph.add_edge(START, "extract")
        graph.add_edge("extract", "classify")
        graph.add_edge("classify", "tag")
        graph.add_edge("tag", END)
        _graph = graph.compile()
    return _graph


async def run_ingest(
    images: list[str],
    text: str = "",
    subject_hint: str | None = None,
    grade: str = "",
) -> tuple[dict[str, Any], str]:
    state: IngestState = {
        "images": images or [],
        "text": text or "",
        "subject_hint": subject_hint,
        "grade": grade or "",
    }
    result = await get_ingest_graph().ainvoke(state)
    return result["draft"], result.get("model", "")
