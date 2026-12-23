"""错题服务：知识点解析、错题 CRUD、重做记录、序列化。"""

from __future__ import annotations

from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..constants import ERROR_REASON_KEYS, QUESTION_FORMAT_KEYS, SUBJECTS
from ..db.models import Attempt, Explanation, KnowledgePoint, Mistake, MistakeKP, Student, TutorMessage
from ..schemas import AttemptCreate, MistakeCreate, MistakeUpdate


def get_student(session: Session) -> Student:
    student = session.scalars(select(Student).order_by(Student.id)).first()
    if student is None:
        from ..db.seed import seed_student

        student = seed_student(session)
        session.flush()
    return student


def list_kp_rows(session: Session, subject: str | None = None) -> list[KnowledgePoint]:
    stmt = select(KnowledgePoint).order_by(KnowledgePoint.id)
    if subject:
        stmt = stmt.where(KnowledgePoint.subject == subject)
    return list(session.scalars(stmt).all())


def normalize_name(name: str) -> str:
    return (name or "").strip().lower()


def find_kp(session: Session, subject: str, name: str, rows: list[KnowledgePoint] | None = None) -> KnowledgePoint | None:
    target = normalize_name(name)
    if not target:
        return None
    rows = rows if rows is not None else list_kp_rows(session, subject)
    for kp in rows:
        if normalize_name(kp.name) == target:
            return kp
        for alias in kp.aliases or []:
            if normalize_name(str(alias)) == target:
                return kp
    return None


def resolve_kps(
    session: Session,
    subject: str,
    kp_ids: list[int] | None = None,
    kp_names: list[str] | None = None,
) -> list[KnowledgePoint]:
    """按 id 优先、名称次之解析知识点；名称找不到时自动创建（新知识点）。"""
    result: list[KnowledgePoint] = []
    seen: set[int] = set()
    if kp_ids:
        for kp_id in kp_ids:
            kp = session.get(KnowledgePoint, kp_id)
            if kp and kp.id not in seen:
                seen.add(kp.id)
                result.append(kp)
    if kp_names:
        rows = list_kp_rows(session, subject)
        for name in kp_names:
            name = (name or "").strip()
            if not name:
                continue
            kp = find_kp(session, subject, name, rows)
            if kp is None:
                kp = KnowledgePoint(subject=subject, name=name, description="", aliases=[])
                session.add(kp)
                session.flush()
                rows.append(kp)
            if kp.id not in seen:
                seen.add(kp.id)
                result.append(kp)
    return result


def set_mistake_kps(
    session: Session,
    mistake: Mistake,
    kp_ids: list[int] | None = None,
    kp_names: list[str] | None = None,
) -> None:
    session.query(MistakeKP).filter(MistakeKP.mistake_id == mistake.id).delete()
    session.flush()
    kps = resolve_kps(session, mistake.subject, kp_ids, kp_names)
    for index, kp in enumerate(kps):
        session.add(MistakeKP(mistake_id=mistake.id, knowledge_point_id=kp.id, is_primary=index == 0, confidence=1.0))
    session.flush()


def create_mistake(session: Session, payload: MistakeCreate) -> Mistake:
    from ..llm.fake import guess_subject

    student = get_student(session)
    subject = payload.subject if payload.subject in SUBJECTS else guess_subject(payload.question_text)
    fmt = payload.question_format if payload.question_format in QUESTION_FORMAT_KEYS else "solve"
    reason = payload.error_reason if payload.error_reason in ERROR_REASON_KEYS else "concept"
    difficulty = max(1, min(5, int(payload.difficulty or 3)))
    mistake = Mistake(
        student_id=student.id,
        subject=subject,
        domain=payload.domain or "",
        grade=payload.grade or student.grade or "",
        source=payload.source or "",
        occurred_on=payload.occurred_on or date.today().isoformat(),
        question_text=(payload.question_text or "").strip(),
        question_format=fmt,
        options=payload.options or [],
        images=payload.images or [],
        student_answer=payload.student_answer or "",
        correct_answer=payload.correct_answer or "",
        error_reason=reason,
        difficulty=difficulty,
        status="open",
        ai_summary=payload.ai_summary or "",
    )
    session.add(mistake)
    session.flush()
    set_mistake_kps(session, mistake, payload.kp_ids or None, payload.kp_names or None)
    return mistake


def update_mistake(session: Session, mistake: Mistake, payload: MistakeUpdate) -> Mistake:
    data = payload.model_dump(exclude_unset=True)
    kp_ids = data.pop("kp_ids", None)
    kp_names = data.pop("kp_names", None)
    if "subject" in data and data["subject"] not in SUBJECTS:
        data.pop("subject")
    if "question_format" in data and data["question_format"] not in QUESTION_FORMAT_KEYS:
        data.pop("question_format")
    if "error_reason" in data and data["error_reason"] not in ERROR_REASON_KEYS:
        data.pop("error_reason")
    if data.get("difficulty") is not None:
        data["difficulty"] = max(1, min(5, int(data["difficulty"])))
    for key, value in data.items():
        if value is not None:
            setattr(mistake, key, value)
    session.flush()
    if kp_ids is not None or kp_names is not None:
        set_mistake_kps(session, mistake, kp_ids, kp_names)
    return mistake


def mistake_kps(session: Session, mistake_id: int) -> list[dict[str, Any]]:
    rows = session.execute(
        select(KnowledgePoint, MistakeKP)
        .join(MistakeKP, MistakeKP.knowledge_point_id == KnowledgePoint.id)
        .where(MistakeKP.mistake_id == mistake_id)
        .order_by(MistakeKP.is_primary.desc(), KnowledgePoint.id)
    ).all()
    return [
        {"id": kp.id, "name": kp.name, "subject": kp.subject, "is_primary": bool(mkp.is_primary)}
        for kp, mkp in rows
    ]


def latest_explanation(session: Session, mistake_id: int, mode: str | None = None) -> Explanation | None:
    stmt = select(Explanation).where(Explanation.mistake_id == mistake_id)
    if mode:
        stmt = stmt.where(Explanation.mode == mode)
    stmt = stmt.order_by(Explanation.created_at.desc(), Explanation.id.desc()).limit(1)
    return session.scalars(stmt).first()


def serialize_mistake(session: Session, mistake: Mistake, *, include_explanation: bool = True) -> dict[str, Any]:
    kps = mistake_kps(session, mistake.id)
    attempts = session.scalars(
        select(Attempt).where(Attempt.mistake_id == mistake.id).order_by(Attempt.answered_at.desc(), Attempt.id.desc()).limit(10)
    ).all()
    explanation_md = ""
    explanation_mode = ""
    if include_explanation:
        ex = latest_explanation(session, mistake.id)
        if ex:
            explanation_md = ex.content_md
            explanation_mode = ex.mode
    return {
        "id": mistake.id,
        "subject": mistake.subject,
        "domain": mistake.domain,
        "grade": mistake.grade,
        "source": mistake.source,
        "occurred_on": mistake.occurred_on,
        "question_text": mistake.question_text,
        "question_format": mistake.question_format,
        "options": mistake.options or [],
        "images": mistake.images or [],
        "student_answer": mistake.student_answer,
        "correct_answer": mistake.correct_answer,
        "error_reason": mistake.error_reason,
        "difficulty": mistake.difficulty,
        "status": mistake.status,
        "ai_summary": mistake.ai_summary,
        "created_at": mistake.created_at,
        "updated_at": mistake.updated_at,
        "knowledge_points": kps,
        "explanation": explanation_md,
        "explanation_mode": explanation_mode,
        "attempts": [
            {"id": a.id, "result": a.result, "student_answer": a.student_answer, "source": a.source, "answered_at": a.answered_at}
            for a in attempts
        ],
    }


def add_attempt(session: Session, mistake: Mistake, payload: AttemptCreate) -> dict[str, Any]:
    attempt = Attempt(
        mistake_id=mistake.id,
        source=payload.source,
        result=payload.result,
        student_answer=payload.student_answer or "",
        time_spent_sec=max(0, int(payload.time_spent_sec or 0)),
    )
    session.add(attempt)
    session.flush()
    if payload.result == "correct":
        recent = session.scalars(
            select(Attempt)
            .where(Attempt.mistake_id == mistake.id)
            .order_by(Attempt.answered_at.desc(), Attempt.id.desc())
            .limit(2)
        ).all()
        if len(recent) >= 2 and all(a.result == "correct" for a in recent) and mistake.status != "archived":
            mistake.status = "mastered"
        elif mistake.status == "open":
            mistake.status = "learning"
    elif payload.result in ("wrong", "partial"):
        if mistake.status == "mastered":
            mistake.status = "learning"
    session.flush()
    return {"id": attempt.id, "status": mistake.status}


def build_context(session: Session, mistake: Mistake) -> dict[str, Any]:
    kps = mistake_kps(session, mistake.id)
    ex = latest_explanation(session, mistake.id)
    attempts = session.scalars(
        select(Attempt).where(Attempt.mistake_id == mistake.id).order_by(Attempt.answered_at.desc(), Attempt.id.desc()).limit(5)
    ).all()
    return {
        "subject": mistake.subject,
        "domain": mistake.domain,
        "question_text": mistake.question_text,
        "question_format": mistake.question_format,
        "options": mistake.options or [],
        "student_answer": mistake.student_answer,
        "correct_answer": mistake.correct_answer,
        "error_reason": mistake.error_reason,
        "difficulty": mistake.difficulty,
        "kp_names": [kp["name"] for kp in kps],
        "explanation": ex.content_md if ex else "",
        "attempts": [
            {"result": a.result, "answered_at": a.answered_at.isoformat(timespec="minutes")} for a in reversed(attempts)
        ],
    }


def list_mistakes(
    session: Session,
    *,
    subject: str | None = None,
    kp_id: int | None = None,
    status: str | None = None,
    reason: str | None = None,
    fmt: str | None = None,
    q: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = 200,
) -> list[Mistake]:
    stmt = select(Mistake).order_by(Mistake.created_at.desc(), Mistake.id.desc())
    if subject:
        stmt = stmt.where(Mistake.subject == subject)
    if status:
        stmt = stmt.where(Mistake.status == status)
    if reason:
        stmt = stmt.where(Mistake.error_reason == reason)
    if fmt:
        stmt = stmt.where(Mistake.question_format == fmt)
    if date_from:
        stmt = stmt.where(Mistake.occurred_on >= date_from)
    if date_to:
        stmt = stmt.where(Mistake.occurred_on <= date_to)
    if q:
        stmt = stmt.where(Mistake.question_text.contains(q))
    if kp_id:
        stmt = stmt.join(MistakeKP, MistakeKP.mistake_id == Mistake.id).where(MistakeKP.knowledge_point_id == kp_id)
    stmt = stmt.limit(limit)
    return list(session.scalars(stmt).unique().all())


def merge_knowledge_points(session: Session, source_id: int, target_id: int) -> dict[str, Any]:
    """把 source 知识点合并进 target：错题关联迁移 + 名称记入别名 + 删除 source。"""
    if source_id == target_id:
        raise ValueError("不能合并到自身")
    source = session.get(KnowledgePoint, source_id)
    target = session.get(KnowledgePoint, target_id)
    if not source or not target:
        raise ValueError("知识点不存在")
    for link in session.scalars(select(MistakeKP).where(MistakeKP.knowledge_point_id == source_id)).all():
        exists = session.get(MistakeKP, {"mistake_id": link.mistake_id, "knowledge_point_id": target_id})
        if exists:
            session.delete(link)
        else:
            link.knowledge_point_id = target_id
    aliases = list(target.aliases or [])
    if source.name not in aliases:
        aliases.append(source.name)
    target.aliases = aliases
    for child in session.scalars(select(KnowledgePoint).where(KnowledgePoint.parent_id == source_id)).all():
        child.parent_id = target_id
    session.delete(source)
    session.flush()
    return {"id": target.id, "name": target.name, "aliases": aliases}
