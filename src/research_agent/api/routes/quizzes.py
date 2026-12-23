from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import HTMLResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ...constants import SUBJECTS
from ...db import get_db
from ...db.models import QuizAttempt, QuizItem, QuizPaper, QuizSection
from ...schemas import QuizGenerateRequest, QuizItemUpdate, QuizRegenerateRequest, QuizSubmitRequest
from ...services import quizzes as svc

router = APIRouter(prefix="/api/quizzes", tags=["quizzes"])


def _get_paper(db: Session, paper_id: int) -> QuizPaper:
    paper = db.get(QuizPaper, paper_id)
    if paper is None:
        raise HTTPException(status_code=404, detail="试卷不存在")
    return paper


@router.post("/generate")
async def generate(
    payload: QuizGenerateRequest,
    wait: bool = False,
    db: Session = Depends(get_db),
) -> dict:
    total = sum(int(v or 0) for k, v in (payload.subjects or {}).items() if k in SUBJECTS)
    if total <= 0:
        raise HTTPException(status_code=400, detail="请至少为一个学科安排题目数量")
    if total > 30:
        raise HTTPException(status_code=400, detail="一次最多生成 30 道题")
    paper = svc.create_paper(db, payload)
    paper_id = paper.id
    db.commit()
    if wait:
        await svc.generate_paper_now(paper_id)
        db.expire_all()
        paper = _get_paper(db, paper_id)
        return svc.serialize_paper(db, paper)
    svc.start_generation(paper_id)
    return {"id": paper_id, "status": "queued"}


@router.get("")
def list_papers(db: Session = Depends(get_db)) -> list[dict]:
    papers = db.scalars(select(QuizPaper).order_by(QuizPaper.id.desc()).limit(50)).all()
    counts = dict(db.execute(select(QuizItem.paper_id, func.count()).group_by(QuizItem.paper_id)).all())
    out: list[dict] = []
    for paper in papers:
        attempt = db.scalars(
            select(QuizAttempt).where(QuizAttempt.paper_id == paper.id).order_by(QuizAttempt.id.desc()).limit(1)
        ).first()
        out.append(
            {
                "id": paper.id,
                "title": paper.title,
                "status": paper.status,
                "week_start": paper.week_start,
                "week_end": paper.week_end,
                "total_score": paper.total_score,
                "duration_min": paper.duration_min,
                "created_at": paper.created_at,
                "item_count": int(counts.get(paper.id, 0)),
                "error_message": paper.error_message,
                "attempt": {"total_score": attempt.total_score, "submitted_at": attempt.submitted_at}
                if attempt
                else None,
            }
        )
    return out


@router.get("/{paper_id}")
def get_paper(paper_id: int, db: Session = Depends(get_db)) -> dict:
    paper = _get_paper(db, paper_id)
    return svc.serialize_paper(db, paper)


@router.get("/{paper_id}/progress")
def get_progress(paper_id: int, db: Session = Depends(get_db)) -> dict:
    paper = _get_paper(db, paper_id)
    progress = svc.PROGRESS.get(paper_id)
    if progress is None and paper.status == "ready":
        progress = {"stage": "done"}
    return {
        "id": paper.id,
        "status": paper.status,
        "error_message": paper.error_message,
        "progress": progress or {"stage": paper.status},
    }


@router.patch("/{paper_id}/items/{item_id}")
def update_item(paper_id: int, item_id: int, payload: QuizItemUpdate, db: Session = Depends(get_db)) -> dict:
    item = db.get(QuizItem, item_id)
    if item is None or item.paper_id != paper_id:
        raise HTTPException(status_code=404, detail="题目不存在")
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if value is not None:
            setattr(item, key, value)
    db.commit()
    return svc.serialize_item(item)


@router.post("/{paper_id}/items/{item_id}/regenerate")
async def regenerate(paper_id: int, item_id: int, payload: QuizRegenerateRequest | None = None, db: Session = Depends(get_db)) -> dict:
    paper = _get_paper(db, paper_id)
    item = db.get(QuizItem, item_id)
    if item is None or item.paper_id != paper_id:
        raise HTTPException(status_code=404, detail="题目不存在")
    origin = payload.origin if payload else None
    try:
        await svc.regenerate_item(db, paper, item, origin)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=502, detail=f"换题失败：{exc}") from exc
    db.commit()
    return svc.serialize_item(item)


@router.post("/{paper_id}/submit")
async def submit(paper_id: int, payload: QuizSubmitRequest, db: Session = Depends(get_db)) -> dict:
    paper = _get_paper(db, paper_id)
    try:
        result = await svc.submit_paper(db, paper, payload.answers)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    db.commit()
    return {"result": result, "paper": svc.serialize_paper(db, paper)}


@router.delete("/{paper_id}")
def delete_paper(paper_id: int, db: Session = Depends(get_db)) -> dict:
    paper = _get_paper(db, paper_id)
    session = db
    session.query(QuizItem).filter(QuizItem.paper_id == paper_id).delete()
    session.query(QuizSection).filter(QuizSection.paper_id == paper_id).delete()
    session.query(QuizAttempt).filter(QuizAttempt.paper_id == paper_id).delete()
    session.delete(paper)
    db.commit()
    svc.PROGRESS.pop(paper_id, None)
    return {"ok": True}


@router.post("/{paper_id}/retry")
def retry_paper(paper_id: int, db: Session = Depends(get_db)) -> dict:
    paper = _get_paper(db, paper_id)
    paper.status = "queued"
    paper.error_message = ""
    db.commit()
    svc.PROGRESS[paper_id] = {"stage": "queued", "total": 0, "done": 0}
    svc.start_generation(paper_id)
    return {"id": paper.id, "status": "queued"}


@router.get("/{paper_id}/print", response_class=HTMLResponse)
def print_paper(paper_id: int, part: str = "paper", db: Session = Depends(get_db)) -> HTMLResponse:
    paper = _get_paper(db, paper_id)
    part = "answer" if part == "answer" else "paper"
    return HTMLResponse(svc.build_print_html(db, paper, part))
