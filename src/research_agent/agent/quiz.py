"""出周卷工作流：薄弱点 → 卷面蓝本 → 并发逐题生成（错题重做 / 变式 / 新题）。"""

from __future__ import annotations

import asyncio
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph
from sqlalchemy import select

from ..constants import SUBJECTS
from ..db.base import session_scope
from ..db.models import Explanation, KnowledgePoint, Mistake, MistakeKP
from ..services.weakness import compute_subject_weakness
from ..tools.quiz_item import generate_quiz_item

ORIGIN_ORDER = ["redo", "variant", "new"]


class QuizState(TypedDict, total=False):
    config: dict[str, Any]
    blueprint: list[dict[str, Any]]
    items: list[dict[str, Any]]
    progress: dict[str, Any]


def _normalized_mix(mix: dict[str, Any] | None) -> list[tuple[str, float]]:
    mix = mix or {}
    weights = [max(0.0, float(mix.get(k, 0) or 0)) for k in ORIGIN_ORDER]
    total = sum(weights)
    if total <= 0:
        weights = [0.3, 0.4, 0.3]
        total = 1.0
    return [(k, w / total) for k, w in zip(ORIGIN_ORDER, weights)]


def _pick_origin(mix_items: list[tuple[str, float]], index: int, total: int) -> str:
    pos = (index + 0.5) / max(1, total)
    acc = 0.0
    for key, weight in mix_items:
        acc += weight
        if pos <= acc:
            return key
    return mix_items[-1][0]


def _pick_source_mistake(session, kp_id: int, used: set[int]) -> Mistake | None:
    rows = (
        session.scalars(
            select(Mistake)
            .join(MistakeKP, MistakeKP.mistake_id == Mistake.id)
            .where(
                MistakeKP.knowledge_point_id == kp_id,
                Mistake.status != "archived",
                Mistake.question_text != "",
            )
            .order_by(MistakeKP.is_primary.desc(), Mistake.created_at.desc())
        )
        .unique()
        .all()
    )
    for m in rows:
        if m.id not in used:
            return m
    return rows[0] if rows else None


def build_blueprint(config: dict[str, Any]) -> list[dict[str, Any]]:
    subjects = config.get("subjects") or {}
    mix_items = _normalized_mix(config.get("mix"))
    days = int(config.get("days") or 30)
    fixed_difficulty = config.get("difficulty", "auto")
    blueprint: list[dict[str, Any]] = []

    with session_scope() as session:
        used: set[int] = set()
        for subject, count_raw in subjects.items():
            if subject not in SUBJECTS:
                continue
            count = int(count_raw or 0)
            if count <= 0:
                continue
            weak = compute_subject_weakness(session, subject, days=days)
            kps = [(w["kp_id"], w["name"]) for w in weak if w.get("kp_id")]
            if not kps:
                rows = session.scalars(
                    select(KnowledgePoint)
                    .where(KnowledgePoint.subject == subject, KnowledgePoint.parent_id.is_not(None))
                    .order_by(KnowledgePoint.id)
                ).all()
                kps = [(r.id, r.name) for r in rows[:3]]
            if not kps:
                continue
            for i in range(count):
                kp_id, kp_name = kps[i % len(kps)]
                origin = _pick_origin(mix_items, i, count)
                source = _pick_source_mistake(session, kp_id, used)
                if origin in ("redo", "variant") and source is None:
                    origin = "new"
                if origin == "redo" and source is not None and not (source.correct_answer or "").strip():
                    origin = "variant"
                source_payload: dict[str, Any] | None = None
                if source is not None:
                    ex = session.scalars(
                        select(Explanation)
                        .where(Explanation.mistake_id == source.id)
                        .order_by(Explanation.id.desc())
                        .limit(1)
                    ).first()
                    source_payload = {
                        "id": source.id,
                        "question_text": source.question_text,
                        "question_format": source.question_format,
                        "options": source.options or [],
                        "correct_answer": source.correct_answer,
                        "explanation_md": ex.content_md if ex else "",
                        "difficulty": source.difficulty,
                    }
                    used.add(source.id)
                if fixed_difficulty == "auto":
                    difficulty = int((source.difficulty if source else 3) or 3)
                else:
                    try:
                        difficulty = max(1, min(5, int(fixed_difficulty)))
                    except (TypeError, ValueError):
                        difficulty = 3
                blueprint.append(
                    {
                        "subject": subject,
                        "kp_id": kp_id,
                        "kp_name": kp_name,
                        "origin": origin,
                        "source": source_payload,
                        "source_mistake_id": source.id if (source and origin in ("redo", "variant")) else None,
                        "difficulty": difficulty,
                        "score": float(config.get("score_per_item") or 5),
                    }
                )
    return blueprint


async def _build_item(bp: dict[str, Any], config: dict[str, Any]) -> dict[str, Any]:
    origin = bp.get("origin", "new")
    source = bp.get("source") or {}
    base = {
        "subject": bp["subject"],
        "kp_id": bp.get("kp_id"),
        "kp_name": bp.get("kp_name", ""),
        "origin": origin,
        "source_mistake_id": bp.get("source_mistake_id"),
        "score": bp.get("score", 5),
    }
    if origin == "redo" and source.get("question_text"):
        return {
            **base,
            "question_type": source.get("question_format") or "solve",
            "stem": source["question_text"],
            "options": source.get("options") or [],
            "answer": source.get("correct_answer") or "",
            "explanation_md": source.get("explanation_md") or "（原错题重做）",
            "failed": False,
        }
    last_exc: Exception | None = None
    for _ in range(2):
        try:
            item, _model = await generate_quiz_item(
                subject=bp["subject"],
                kp_name=bp.get("kp_name", ""),
                origin="variant" if origin == "redo" else origin,
                difficulty=int(bp.get("difficulty") or 3),
                grade=str(config.get("grade") or ""),
                source_stem=source.get("question_text", ""),
                source_answer=source.get("correct_answer", ""),
                source_explanation=source.get("explanation_md", ""),
            )
            return {**base, **item, "failed": False}
        except Exception as exc:  # noqa: BLE001
            last_exc = exc
    return {
        **base,
        "question_type": "solve",
        "stem": f"（本题生成失败：{last_exc}）请点击“换一题”重试。",
        "options": [],
        "answer": "",
        "explanation_md": "",
        "failed": True,
    }


async def blueprint_node(state: QuizState) -> dict[str, Any]:
    return {"blueprint": build_blueprint(state.get("config") or {})}


async def generate_items_node(state: QuizState) -> dict[str, Any]:
    blueprint = state.get("blueprint") or []
    progress = state.get("progress")
    if progress is not None:
        progress["total"] = len(blueprint)
        progress["done"] = 0
        progress["stage"] = "generating"
    items: list[dict[str, Any] | None] = [None] * len(blueprint)
    semaphore = asyncio.Semaphore(3)
    config = state.get("config") or {}

    async def guarded(index: int, bp: dict[str, Any]) -> None:
        async with semaphore:
            items[index] = await _build_item(bp, config)
            if progress is not None:
                progress["done"] = int(progress.get("done") or 0) + 1

    await asyncio.gather(*(guarded(i, bp) for i, bp in enumerate(blueprint)))
    return {"items": [item for item in items if item is not None]}


_graph = None


def get_quiz_graph():
    global _graph
    if _graph is None:
        graph = StateGraph(QuizState)
        graph.add_node("blueprint", blueprint_node)
        graph.add_node("generate_items", generate_items_node)
        graph.add_edge(START, "blueprint")
        graph.add_edge("blueprint", "generate_items")
        graph.add_edge("generate_items", END)
        _graph = graph.compile()
    return _graph


async def run_quiz_generation(
    config: dict[str, Any],
    progress: dict[str, Any] | None = None,
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    result = await get_quiz_graph().ainvoke(
        {"config": config, "progress": progress if progress is not None else {}}
    )
    return result.get("blueprint") or [], result.get("items") or []
