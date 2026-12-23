"""薄弱点分析：确定性统计算法（不让 LLM 算数），输出按知识点排序的薄弱程度。"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..constants import SUBJECTS
from ..db.models import Attempt, KnowledgePoint, Mistake, MistakeKP, WeaknessSnapshot
from .mistakes import get_student

HALF_LIFE_DAYS = 14.0  # 错题“新鲜度”半衰期：越近的错题权重越高
WEEKS = 8


def _recency(dt: datetime | None, now: datetime) -> float:
    if dt is None:
        return 1.0
    age_days = max(0.0, (now - dt).total_seconds() / 86400.0)
    return 0.5 ** (age_days / HALF_LIFE_DAYS)


def compute_subject_weakness(
    session: Session,
    subject: str,
    days: int = 30,
    now: datetime | None = None,
) -> list[dict[str, Any]]:
    now = now or datetime.now()
    since = now - timedelta(days=days)

    mistakes = list(
        session.scalars(select(Mistake).where(Mistake.subject == subject, Mistake.status != "archived")).all()
    )
    if not mistakes:
        return []
    mistake_ids = [m.id for m in mistakes]

    link_rows = session.execute(
        select(MistakeKP, KnowledgePoint)
        .join(KnowledgePoint, KnowledgePoint.id == MistakeKP.knowledge_point_id)
        .where(MistakeKP.mistake_id.in_(mistake_ids))
    ).all()
    links_by_mistake: dict[int, list[tuple[int, str, bool]]] = {}
    kp_names: dict[int, str] = {}
    for mkp, kp in link_rows:
        links_by_mistake.setdefault(mkp.mistake_id, []).append((kp.id, kp.name, bool(mkp.is_primary)))
        kp_names[kp.id] = kp.name

    raw: dict[int, float] = {}
    meta: dict[int, dict[str, Any]] = {}

    def ensure_meta(kp_id: int) -> dict[str, Any]:
        return meta.setdefault(
            kp_id,
            {
                "kp_id": kp_id,
                "name": kp_names.get(kp_id, ""),
                "mistake_count": 0,
                "wrong_attempts": 0,
                "correct_attempts": 0,
                "last_wrong_at": None,
            },
        )

    # 1) 窗口内新入库的错题：按 新鲜度 × 难度 × 主/次知识点 加权
    for m in mistakes:
        if m.created_at < since:
            continue
        rec = _recency(m.created_at, now)
        diff_weight = 0.8 + 0.1 * (m.difficulty or 3)
        for kp_id, _name, is_primary in links_by_mistake.get(m.id, []):
            weight = rec * diff_weight * (1.0 if is_primary else 0.6)
            raw[kp_id] = raw.get(kp_id, 0.0) + weight
            entry = ensure_meta(kp_id)
            entry["mistake_count"] += 1
            if entry["last_wrong_at"] is None or m.created_at > entry["last_wrong_at"]:
                entry["last_wrong_at"] = m.created_at

    # 2) 窗口内的重做记录：答错加分、答对减分（体现“掌握了”）
    attempts = session.scalars(
        select(Attempt)
        .join(Mistake, Mistake.id == Attempt.mistake_id)
        .where(Mistake.subject == subject, Attempt.answered_at >= since)
    ).all()
    for a in attempts:
        for kp_id, _name, is_primary in links_by_mistake.get(a.mistake_id, []):
            factor = (1.0 if is_primary else 0.6) * _recency(a.answered_at, now)
            entry = ensure_meta(kp_id)
            if a.result == "wrong":
                raw[kp_id] = raw.get(kp_id, 0.0) + 0.8 * factor
                entry["wrong_attempts"] += 1
                if entry["last_wrong_at"] is None or a.answered_at > entry["last_wrong_at"]:
                    entry["last_wrong_at"] = a.answered_at
            elif a.result == "partial":
                raw[kp_id] = raw.get(kp_id, 0.0) + 0.3 * factor
                entry["wrong_attempts"] += 1
            else:  # correct
                raw[kp_id] = max(0.0, raw.get(kp_id, 0.0) - 0.4 * factor)
                entry["correct_attempts"] += 1

    if not meta:
        return []
    max_raw = max(raw.values()) or 1.0
    result: list[dict[str, Any]] = []
    for kp_id, entry in meta.items():
        score = round(100.0 * raw.get(kp_id, 0.0) / max_raw, 1)
        count = entry["mistake_count"]
        wrong = entry["wrong_attempts"]
        if wrong > 0:
            suggestion = f"近{days}天错题 {count} 道、重做又错 {wrong} 次，先回顾「{entry['name']}」的概念和例题，再练 3~5 道同类题。"
        else:
            suggestion = f"近{days}天错题 {count} 道，建议复习「{entry['name']}」的要点后做 2~3 道巩固题。"
        result.append(
            {
                "kp_id": kp_id,
                "name": entry["name"],
                "score": score,
                "mistake_count": count,
                "wrong_attempts": wrong,
                "correct_attempts": entry["correct_attempts"],
                "last_wrong_at": entry["last_wrong_at"].isoformat(timespec="minutes") if entry["last_wrong_at"] else None,
                "suggestion": suggestion,
            }
        )
    result.sort(key=lambda x: (-x["score"], -x["mistake_count"], x["kp_id"]))
    return result


def _weekly_series(session: Session, subject: str, now: datetime) -> list[dict[str, Any]]:
    this_week = now.date() - timedelta(days=now.weekday())
    starts = [this_week - timedelta(weeks=i) for i in range(WEEKS - 1, -1, -1)]
    first = datetime.combine(starts[0], datetime.min.time())
    rows = session.scalars(
        select(Mistake).where(Mistake.subject == subject, Mistake.created_at >= first, Mistake.status != "archived")
    ).all()
    buckets: dict[str, int] = {d.isoformat(): 0 for d in starts}
    for m in rows:
        key = (m.created_at.date() - timedelta(days=m.created_at.weekday())).isoformat()
        if key in buckets:
            buckets[key] += 1
    return [{"week_start": d.isoformat(), "count": buckets[d.isoformat()]} for d in starts]


def compute_weakness(
    session: Session,
    days: int = 30,
    subject: str | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    now = now or datetime.now()
    since = now - timedelta(days=days)
    subjects = [subject] if subject in SUBJECTS else list(SUBJECTS.keys())
    out: list[dict[str, Any]] = []
    for key in subjects:
        weak_points = compute_subject_weakness(session, key, days=days, now=now)
        mistake_count = (
            session.scalar(
                select(func.count())
                .select_from(Mistake)
                .where(Mistake.subject == key, Mistake.created_at >= since, Mistake.status != "archived")
            )
            or 0
        )
        if weak_points:
            top = "、".join(f"{w['name']}（{w['score']}分）" for w in weak_points[:3])
            summary = f"近{days}天共有 {mistake_count} 道错题，最需要加强的是：{top}。建议本周优先安排「{weak_points[0]['name']}」的专项练习。"
        else:
            summary = f"近{days}天没有「{SUBJECTS[key]}」错题记录，继续保持。"
        out.append(
            {
                "subject": key,
                "subject_label": SUBJECTS[key],
                "mistake_count": int(mistake_count),
                "weak_points": weak_points,
                "weekly": _weekly_series(session, key, now),
                "summary": summary,
            }
        )
    return {"days": days, "generated_at": now.isoformat(timespec="minutes"), "subjects": out}


def save_weakness_snapshots(session: Session, days: int = 30) -> dict[str, Any]:
    now = datetime.now()
    payload = compute_weakness(session, days=days, now=now)
    student = get_student(session)
    period_start = (now - timedelta(days=days)).date().isoformat()
    period_end = now.date().isoformat()
    for item in payload["subjects"]:
        session.add(
            WeaknessSnapshot(
                student_id=student.id,
                subject=item["subject"],
                period_start=period_start,
                period_end=period_end,
                payload=item,
            )
        )
    session.flush()
    return payload
