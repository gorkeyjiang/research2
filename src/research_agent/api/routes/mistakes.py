from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ...agent.explain import stream_explanation
from ...agent.ingest import run_ingest
from ...db import get_db, session_scope
from ...db.models import Explanation, Mistake, TutorMessage
from ...llm.client import LLMError, active_provider, resolve_model
from ...schemas import AttemptCreate, ExplainRequest, ExtractDraft, MistakeCreate, MistakeUpdate, TutorRequest
from ...services.images import save_upload_file
from ...services.mistakes import (
    add_attempt,
    build_context,
    create_mistake,
    latest_explanation,
    list_mistakes,
    serialize_mistake,
    update_mistake,
)
from ...tools.tutor_chat import stream_tutor

router = APIRouter(prefix="/api/mistakes", tags=["mistakes"])

SSE_HEADERS = {
    "Cache-Control": "no-cache",
    "Connection": "keep-alive",
    "X-Accel-Buffering": "no",
}


def sse(data: dict[str, Any]) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


def _get_or_404(db: Session, mistake_id: int) -> Mistake:
    mistake = db.get(Mistake, mistake_id)
    if mistake is None:
        raise HTTPException(status_code=404, detail="错题不存在")
    return mistake


@router.post("/extract", response_model=ExtractDraft)
async def extract(
    subject: str | None = Form(None),
    text: str = Form(""),
    grade: str = Form(""),
    files: list[UploadFile] | None = File(None),
) -> ExtractDraft:
    images: list[str] = []
    for upload in files or []:
        data = await upload.read()
        if not data:
            continue
        try:
            images.append(save_upload_file(upload.filename or "image", data))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not images and not text.strip():
        raise HTTPException(status_code=400, detail="请至少上传一张图片或输入题目文字")
    try:
        draft, _model = await run_ingest(images, text, subject or None, grade or "")
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    draft["images"] = images
    draft["mode"] = active_provider()
    return ExtractDraft(**draft)


@router.get("")
def list_all(
    subject: str | None = None,
    kp_id: int | None = None,
    status: str | None = None,
    reason: str | None = None,
    q: str | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    limit: int = Query(200, le=500),
    db: Session = Depends(get_db),
) -> list[dict]:
    rows = list_mistakes(
        db,
        subject=subject,
        kp_id=kp_id,
        status=status,
        reason=reason,
        q=q,
        date_from=date_from,
        date_to=date_to,
        limit=limit,
    )
    return [serialize_mistake(db, m, include_explanation=False) for m in rows]


@router.post("")
def create(payload: MistakeCreate, db: Session = Depends(get_db)) -> dict:
    if not (payload.question_text or "").strip() and not payload.images:
        raise HTTPException(status_code=400, detail="题目内容和图片不能都为空")
    mistake = create_mistake(db, payload)
    db.commit()
    return serialize_mistake(db, mistake)


@router.get("/{mistake_id}")
def get_one(mistake_id: int, db: Session = Depends(get_db)) -> dict:
    mistake = _get_or_404(db, mistake_id)
    data = serialize_mistake(db, mistake)
    tutor_rows = db.scalars(
        select(TutorMessage).where(TutorMessage.mistake_id == mistake_id).order_by(TutorMessage.id).limit(60)
    ).all()
    data["tutor_messages"] = [
        {"id": t.id, "role": t.role, "content": t.content, "created_at": t.created_at, "session_id": t.session_id}
        for t in tutor_rows
    ]
    return data


@router.patch("/{mistake_id}")
def update(mistake_id: int, payload: MistakeUpdate, db: Session = Depends(get_db)) -> dict:
    mistake = _get_or_404(db, mistake_id)
    update_mistake(db, mistake, payload)
    db.commit()
    return serialize_mistake(db, mistake)


@router.delete("/{mistake_id}")
def delete(mistake_id: int, db: Session = Depends(get_db)) -> dict:
    mistake = _get_or_404(db, mistake_id)
    db.delete(mistake)
    db.commit()
    return {"ok": True}


@router.post("/{mistake_id}/attempts")
def add_attempt_route(mistake_id: int, payload: AttemptCreate, db: Session = Depends(get_db)) -> dict:
    mistake = _get_or_404(db, mistake_id)
    add_attempt(db, mistake, payload)
    db.commit()
    return serialize_mistake(db, mistake)


@router.post("/{mistake_id}/explain")
async def explain(mistake_id: int, payload: ExplainRequest, db: Session = Depends(get_db)) -> StreamingResponse:
    _get_or_404(db, mistake_id)
    cached = None if payload.force else latest_explanation(db, mistake_id, payload.mode)

    async def gen() -> AsyncIterator[str]:
        if cached is not None:
            yield sse({"delta": cached.content_md, "cached": True})
            yield "data: [DONE]\n\n"
            return
        collected: list[str] = []
        try:
            async for chunk in stream_explanation(mistake_id, payload.mode):
                collected.append(chunk)
                yield sse({"delta": chunk})
            content = "".join(collected)
            with session_scope() as session:
                session.add(
                    Explanation(
                        mistake_id=mistake_id,
                        mode=payload.mode,
                        content_md=content,
                        model=resolve_model("main") if active_provider() == "openai" else "fake",
                    )
                )
        except Exception as exc:  # noqa: BLE001
            yield sse({"error": str(exc)})
        yield "data: [DONE]\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream", headers=SSE_HEADERS)


@router.get("/{mistake_id}/tutor")
def tutor_history(mistake_id: int, session_id: str = "default", db: Session = Depends(get_db)) -> list[dict]:
    _get_or_404(db, mistake_id)
    rows = db.scalars(
        select(TutorMessage)
        .where(TutorMessage.mistake_id == mistake_id, TutorMessage.session_id == session_id)
        .order_by(TutorMessage.id)
        .limit(100)
    ).all()
    return [
        {"id": t.id, "role": t.role, "content": t.content, "created_at": t.created_at, "session_id": t.session_id}
        for t in rows
    ]


@router.post("/{mistake_id}/tutor")
async def tutor(mistake_id: int, payload: TutorRequest, db: Session = Depends(get_db)) -> StreamingResponse:
    mistake = _get_or_404(db, mistake_id)
    question = payload.question.strip()
    if not question:
        raise HTTPException(status_code=400, detail="问题不能为空")
    context = build_context(db, mistake)
    rows = db.scalars(
        select(TutorMessage)
        .where(TutorMessage.mistake_id == mistake_id, TutorMessage.session_id == payload.session_id)
        .order_by(TutorMessage.id.desc())
        .limit(12)
    ).all()
    history = [{"role": t.role, "content": t.content} for t in reversed(rows)]
    db.add(TutorMessage(mistake_id=mistake_id, session_id=payload.session_id, role="user", content=question))
    db.commit()

    async def gen() -> AsyncIterator[str]:
        collected: list[str] = []
        try:
            async for chunk in stream_tutor(context, history, question):
                collected.append(chunk)
                yield sse({"delta": chunk})
            answer = "".join(collected)
            with session_scope() as session:
                session.add(
                    TutorMessage(
                        mistake_id=mistake_id,
                        session_id=payload.session_id,
                        role="assistant",
                        content=answer,
                    )
                )
        except Exception as exc:  # noqa: BLE001
            yield sse({"error": str(exc)})
        yield "data: [DONE]\n\n"

    return StreamingResponse(gen(), media_type="text/event-stream", headers=SSE_HEADERS)
