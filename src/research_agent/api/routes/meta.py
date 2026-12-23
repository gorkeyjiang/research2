from __future__ import annotations

from datetime import date, datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...constants import (
    ERROR_REASONS,
    EXPLAIN_MODES,
    MISTAKE_STATUSES,
    QUESTION_FORMATS,
    QUIZ_ORIGINS,
    SUBJECT_KEYS,
    SUBJECTS,
)
from ...db import get_db
from ...db.models import KnowledgePoint, Mistake, MistakeKP, QuizPaper
from ...llm.client import active_provider, resolve_model
from ...schemas import KPMergeRequest
from ...services.mistakes import (
    get_student,
    list_kp_rows,
    list_mistakes,
    merge_knowledge_points,
    serialize_mistake,
)
from ...services.weakness import compute_weakness

router = APIRouter(prefix="/api", tags=["meta"])


class StudentUpdate(BaseModel):
    name: str | None = None
    grade: str | None = None


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "time": datetime.now().isoformat(timespec="seconds")}


@router.get("/meta")
def meta(db: Session = Depends(get_db)) -> dict:
    student = get_student(db)
    provider = active_provider()
    return {
        "subjects": SUBJECTS,
        "error_reasons": ERROR_REASONS,
        "question_formats": QUESTION_FORMATS,
        "statuses": MISTAKE_STATUSES,
        "explain_modes": EXPLAIN_MODES,
        "quiz_origins": QUIZ_ORIGINS,
        "llm": {
            "provider": provider,
            "configured": provider == "openai",
            "models": {
                "main": resolve_model("main"),
                "fast": resolve_model("fast"),
                "vision": resolve_model("vision", has_images=True),
            },
        },
        "student": {"id": student.id, "name": student.name, "grade": student.grade},
    }


@router.patch("/student")
def update_student(payload: StudentUpdate, db: Session = Depends(get_db)) -> dict:
    student = get_student(db)
    if payload.name is not None:
        student.name = payload.name.strip() or student.name
    if payload.grade is not None:
        student.grade = payload.grade.strip()
    db.commit()
    return {"id": student.id, "name": student.name, "grade": student.grade}


@router.get("/knowledge-points")
def knowledge_points(subject: str | None = None, db: Session = Depends(get_db)) -> list[dict]:
    rows = list_kp_rows(db, subject)
    counts = dict(
        db.execute(select(MistakeKP.knowledge_point_id, func.count()).group_by(MistakeKP.knowledge_point_id)).all()
    )
    return [
        {
            "id": kp.id,
            "subject": kp.subject,
            "name": kp.name,
            "parent_id": kp.parent_id,
            "is_group": kp.parent_id is None,
            "aliases": kp.aliases or [],
            "usage_count": int(counts.get(kp.id, 0)),
        }
        for kp in rows
    ]


@router.post("/knowledge-points/merge")
def merge_kps(payload: KPMergeRequest, db: Session = Depends(get_db)) -> dict:
    try:
        result = merge_knowledge_points(db, payload.source_id, payload.target_id)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    return result


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db)) -> dict:
    student = get_student(db)
    week_ago = datetime.now() - timedelta(days=7)
    total = db.scalar(select(func.count()).select_from(Mistake)) or 0
    by_subject_raw = dict(db.execute(select(Mistake.subject, func.count()).group_by(Mistake.subject)).all())
    by_status_raw = dict(db.execute(select(Mistake.status, func.count()).group_by(Mistake.status)).all())
    this_week = db.scalar(select(func.count()).select_from(Mistake).where(Mistake.created_at >= week_ago)) or 0

    weak = compute_weakness(db, days=30)
    top_weak: list[dict] = []
    for subj in weak["subjects"]:
        for w in subj["weak_points"][:2]:
            top_weak.append(
                {
                    "subject": subj["subject"],
                    "subject_label": subj["subject_label"],
                    "kp_id": w["kp_id"],
                    "name": w["name"],
                    "score": w["score"],
                    "mistake_count": w["mistake_count"],
                }
            )
    top_weak.sort(key=lambda x: -x["score"])

    recent = list_mistakes(db, limit=5)
    paper = db.scalars(select(QuizPaper).order_by(QuizPaper.id.desc()).limit(1)).first()
    latest_paper = None
    if paper is not None:
        latest_paper = {
            "id": paper.id,
            "title": paper.title,
            "status": paper.status,
            "total_score": paper.total_score,
            "created_at": paper.created_at,
        }
    return {
        "student": {"id": student.id, "name": student.name, "grade": student.grade},
        "date": date.today().isoformat(),
        "total": int(total),
        "this_week": int(this_week),
        "by_subject": {key: int(by_subject_raw.get(key, 0)) for key in SUBJECT_KEYS},
        "by_status": {key: int(by_status_raw.get(key, 0)) for key in MISTAKE_STATUSES},
        "top_weak": top_weak[:6],
        "recent_mistakes": [serialize_mistake(db, m, include_explanation=False) for m in recent],
        "latest_paper": latest_paper,
        "llm_provider": active_provider(),
    }
