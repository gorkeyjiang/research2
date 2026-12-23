"""周卷服务：创建、后台生成、序列化、换题、提交批改 + 错题回写、打印 HTML。"""

from __future__ import annotations

import asyncio
from datetime import date, timedelta
from html import escape
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..agent.quiz import _build_item, run_quiz_generation
from ..constants import SUBJECTS
from ..db.base import session_scope
from ..db.models import Mistake, QuizAttempt, QuizItem, QuizPaper, QuizSection
from ..schemas import AttemptCreate, MistakeCreate, QuizGenerateRequest
from ..tools.grade_submission import grade_item
from .mistakes import add_attempt, create_mistake, get_student

# paper_id -> {"stage": "queued|blueprint|generating|done|error", "total": n, "done": n, "error": "..."}
PROGRESS: dict[int, dict[str, Any]] = {}
TASKS: dict[int, asyncio.Task] = {}


def serialize_item(item: QuizItem) -> dict[str, Any]:
    return {
        "id": item.id,
        "paper_id": item.paper_id,
        "section_id": item.section_id,
        "order_no": item.order_no,
        "question_type": item.question_type,
        "stem": item.stem,
        "options": item.options or [],
        "answer": item.answer,
        "explanation_md": item.explanation_md,
        "score": item.score,
        "source_mistake_id": item.source_mistake_id,
        "origin": item.origin,
        "kp_ids": item.kp_ids or [],
        "kp_names": item.kp_names or [],
        "student_answer": item.student_answer,
        "is_correct": item.is_correct,
        "ai_score": item.ai_score,
        "ai_feedback": item.ai_feedback,
    }


def serialize_paper(session: Session, paper: QuizPaper) -> dict[str, Any]:
    sections = session.scalars(
        select(QuizSection).where(QuizSection.paper_id == paper.id).order_by(QuizSection.order_no)
    ).all()
    items = session.scalars(
        select(QuizItem).where(QuizItem.paper_id == paper.id).order_by(QuizItem.order_no, QuizItem.id)
    ).all()
    by_section: dict[int, list[dict[str, Any]]] = {}
    for item in items:
        by_section.setdefault(item.section_id, []).append(serialize_item(item))
    sections_out = []
    for section in sections:
        sections_out.append(
            {
                "id": section.id,
                "subject": section.subject,
                "subject_label": SUBJECTS.get(section.subject, section.subject),
                "title": section.title,
                "order_no": section.order_no,
                "score": section.score,
                "items": by_section.get(section.id, []),
            }
        )
    attempt = session.scalars(
        select(QuizAttempt).where(QuizAttempt.paper_id == paper.id).order_by(QuizAttempt.id.desc()).limit(1)
    ).first()
    return {
        "id": paper.id,
        "title": paper.title,
        "week_start": paper.week_start,
        "week_end": paper.week_end,
        "status": paper.status,
        "config": paper.config or {},
        "total_score": paper.total_score,
        "duration_min": paper.duration_min,
        "error_message": paper.error_message,
        "created_at": paper.created_at,
        "item_count": len(items),
        "sections": sections_out,
        "progress": PROGRESS.get(paper.id, {}),
        "attempt": {
            "id": attempt.id,
            "submitted_at": attempt.submitted_at,
            "total_score": attempt.total_score,
            "ai_feedback": attempt.ai_feedback,
        }
        if attempt
        else None,
    }


def create_paper(session: Session, payload: QuizGenerateRequest) -> QuizPaper:
    student = get_student(session)
    today = date.today()
    week_end = payload.week_end or today.isoformat()
    week_start = payload.week_start or (today - timedelta(days=6)).isoformat()
    iso_week = today.isocalendar().week
    title = payload.title.strip() or f"{today.year} 年第 {iso_week} 周错题周卷"
    config = payload.model_dump()
    config["grade"] = student.grade or ""
    config["week_start"] = week_start
    config["week_end"] = week_end
    total_items = sum(int(v or 0) for k, v in (payload.subjects or {}).items() if k in SUBJECTS)
    paper = QuizPaper(
        student_id=student.id,
        title=title,
        week_start=week_start,
        week_end=week_end,
        status="queued",
        config=config,
        total_score=round(total_items * float(payload.score_per_item or 5), 1),
        duration_min=int(payload.duration_min or 40),
    )
    session.add(paper)
    session.flush()
    PROGRESS[paper.id] = {"stage": "queued", "total": total_items, "done": 0}
    return paper


def _persist_items(session: Session, paper: QuizPaper, blueprint: list[dict[str, Any]], items: list[dict[str, Any]]) -> None:
    session.query(QuizItem).filter(QuizItem.paper_id == paper.id).delete()
    session.query(QuizSection).filter(QuizSection.paper_id == paper.id).delete()
    session.flush()

    by_subject: dict[str, list[dict[str, Any]]] = {}
    for index, item in enumerate(items):
        bp = blueprint[index] if index < len(blueprint) else {}
        merged = {**bp, **item}
        merged.setdefault("subject", "math")
        by_subject.setdefault(merged["subject"], []).append(merged)

    order_no = 0
    total_score = 0.0
    for section_index, (subject, subject_items) in enumerate(by_subject.items(), start=1):
        section = QuizSection(
            paper_id=paper.id,
            subject=subject,
            title=f"{SUBJECTS.get(subject, subject)}（{len(subject_items)} 题）",
            order_no=section_index,
            score=sum(float(it.get("score") or 0) for it in subject_items),
        )
        session.add(section)
        session.flush()
        for it in subject_items:
            order_no += 1
            score = float(it.get("score") or 5)
            total_score += score
            kp_id = it.get("kp_id")
            kp_name = it.get("kp_name") or ""
            session.add(
                QuizItem(
                    paper_id=paper.id,
                    section_id=section.id,
                    order_no=order_no,
                    question_type=it.get("question_type") or "solve",
                    stem=it.get("stem") or "",
                    options=it.get("options") or [],
                    answer=it.get("answer") or "",
                    explanation_md=it.get("explanation_md") or "",
                    score=score,
                    source_mistake_id=it.get("source_mistake_id"),
                    origin=it.get("origin") or "new",
                    kp_ids=[kp_id] if kp_id else [],
                    kp_names=[kp_name] if kp_name else [],
                )
            )
    paper.total_score = round(total_score, 1)
    session.flush()


async def _generate_and_persist(paper_id: int) -> None:
    progress = PROGRESS.setdefault(paper_id, {"stage": "queued", "total": 0, "done": 0})
    try:
        with session_scope() as session:
            paper = session.get(QuizPaper, paper_id)
            if paper is None:
                return
            config = dict(paper.config or {})
        progress.update({"stage": "blueprint", "done": 0})
        blueprint, items = await run_quiz_generation(config, progress)
        with session_scope() as session:
            paper = session.get(QuizPaper, paper_id)
            if paper is None:
                return
            _persist_items(session, paper, blueprint, items)
            has_failed = any(bool(it.get("failed")) for it in items)
            paper.status = "ready"
            paper.error_message = "部分题目生成失败，可在卷面中点击「换一题」重试。" if has_failed else ""
        progress.update({"stage": "done", "done": len(items), "total": len(items)})
    except Exception as exc:  # noqa: BLE001
        progress.update({"stage": "error", "error": str(exc)[:500]})
        with session_scope() as session:
            paper = session.get(QuizPaper, paper_id)
            if paper is not None:
                paper.status = "error"
                paper.error_message = str(exc)[:500]


def start_generation(paper_id: int) -> None:
    TASKS[paper_id] = asyncio.create_task(_generate_and_persist(paper_id))


async def generate_paper_now(paper_id: int) -> None:
    """同步等待生成完成（测试 / wait=true）。"""
    await _generate_and_persist(paper_id)


async def regenerate_item(session: Session, paper: QuizPaper, item: QuizItem, origin: str | None = None) -> QuizItem:
    config = dict(paper.config or {})
    section = session.get(QuizSection, item.section_id)
    subject = section.subject if section else "math"
    new_origin = origin or item.origin or "variant"
    source_payload = None
    if item.source_mistake_id:
        src = session.get(Mistake, item.source_mistake_id)
        if src is not None:
            source_payload = {
                "id": src.id,
                "question_text": src.question_text,
                "question_format": src.question_format,
                "options": src.options or [],
                "correct_answer": src.correct_answer,
                "explanation_md": "",
                "difficulty": src.difficulty,
            }
    if new_origin == "redo" and not (source_payload and source_payload.get("correct_answer")):
        new_origin = "variant"
    bp = {
        "subject": subject,
        "kp_id": (item.kp_ids or [None])[0],
        "kp_name": (item.kp_names or [""])[0],
        "origin": new_origin,
        "source": source_payload,
        "source_mistake_id": item.source_mistake_id,
        "difficulty": 3,
        "score": item.score,
    }
    data = await _build_item(bp, config)
    item.question_type = data.get("question_type") or "solve"
    item.stem = data.get("stem") or ""
    item.options = data.get("options") or []
    item.answer = data.get("answer") or ""
    item.explanation_md = data.get("explanation_md") or ""
    item.origin = data.get("origin") or new_origin
    item.student_answer = ""
    item.is_correct = None
    item.ai_score = None
    item.ai_feedback = ""
    session.flush()
    return item


async def submit_paper(session: Session, paper: QuizPaper, answers: dict[str, str]) -> dict[str, Any]:
    items = list(
        session.scalars(
            select(QuizItem).where(QuizItem.paper_id == paper.id).order_by(QuizItem.order_no, QuizItem.id)
        ).all()
    )
    if not items:
        raise ValueError("试卷还没有题目，不能提交")
    total = 0.0
    full = 0.0
    correct_count = 0
    new_mistakes = 0
    results: list[dict[str, Any]] = []
    for item in items:
        student_answer = str(answers.get(str(item.id), "") or "").strip()
        grade = await grade_item(
            question_type=item.question_type,
            stem=item.stem,
            options=item.options or [],
            correct_answer=item.answer,
            student_answer=student_answer,
            explanation=item.explanation_md,
            max_score=float(item.score or 0),
        )
        item.student_answer = student_answer
        item.is_correct = bool(grade.get("is_correct"))
        item.ai_score = round(float(grade.get("score_ratio") or 0) * float(item.score or 0), 1)
        item.ai_feedback = str(grade.get("feedback") or "")
        full += float(item.score or 0)
        total += item.ai_score
        if item.is_correct:
            correct_count += 1
        src = session.get(Mistake, item.source_mistake_id) if item.source_mistake_id else None
        if src is not None:
            add_attempt(
                session,
                src,
                AttemptCreate(
                    result="correct" if item.is_correct else "wrong",
                    student_answer=student_answer,
                    source="quiz",
                ),
            )
        elif not item.is_correct:
            section = session.get(QuizSection, item.section_id)
            subject = section.subject if section else "math"
            has_kp_ids = bool(item.kp_ids)
            create_mistake(
                session,
                MistakeCreate(
                    question_text=item.stem,
                    options=item.options or [],
                    question_format=item.question_type,
                    student_answer=student_answer,
                    correct_answer=item.answer,
                    subject=subject,
                    error_reason="method",
                    difficulty=3,
                    source=f"周卷：{paper.title}",
                    kp_ids=list(item.kp_ids or []) if has_kp_ids else [],
                    kp_names=[] if has_kp_ids else list(item.kp_names or []),
                    ai_summary=f"来自周卷《{paper.title}》第 {item.order_no} 题的错题",
                ),
            )
            new_mistakes += 1
        results.append(
            {
                "item_id": item.id,
                "order_no": item.order_no,
                "is_correct": item.is_correct,
                "ai_score": item.ai_score,
                "ai_feedback": item.ai_feedback,
                "correct_answer": item.answer,
                "explanation_md": item.explanation_md,
            }
        )
    paper.status = "graded"
    total_r = round(total, 1)
    full_r = round(full, 1)
    feedback = f"共 {len(items)} 题，答对 {correct_count} 题，得分 {total_r}/{full_r}。"
    if correct_count < len(items):
        feedback += "错题已自动记入错题本，记得查看讲解并重做。"
    session.add(QuizAttempt(paper_id=paper.id, total_score=total_r, ai_feedback=feedback))
    session.flush()
    return {
        "results": results,
        "correct_count": correct_count,
        "total_score": total_r,
        "full_score": full_r,
        "new_mistakes": new_mistakes,
        "feedback": feedback,
    }


PRINT_CSS = """
@page { size: A4; margin: 16mm 14mm; }
* { box-sizing: border-box; }
body { font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", "SimSun", sans-serif; color: #111; font-size: 13.5px; line-height: 1.65; margin: 0 auto; max-width: 780px; padding: 16px 20px 40px; }
h1 { font-size: 20px; text-align: center; margin: 6px 0 4px; }
h2 { font-size: 15.5px; margin: 16px 0 6px; padding-bottom: 3px; border-bottom: 1.5px solid #333; }
.meta { font-size: 12px; color: #444; text-align: center; margin-bottom: 4px; }
.question { margin: 8px 0 12px; page-break-inside: avoid; }
.stem { white-space: pre-wrap; }
.no { font-weight: 700; margin-right: 2px; }
.score { color: #666; font-size: 11.5px; }
.options { margin: 3px 0 0 18px; display: flex; flex-wrap: wrap; gap: 4px 26px; }
.space { height: 42px; border-bottom: 1px dashed #bbb; margin-top: 6px; }
.answer { margin: 4px 0 0 18px; color: #0b5d1e; }
.explanation { margin: 2px 0 0 18px; color: #333; }
.explanation pre { white-space: pre-wrap; font-family: inherit; margin: 2px 0 0; }
.kp { margin: 2px 0 0 18px; color: #666; font-size: 12px; }
.toolbar { text-align: right; margin-bottom: 4px; }
.toolbar button { padding: 6px 14px; font-size: 13px; cursor: pointer; border-radius: 6px; border: 1px solid #888; background: #fff; }
.katex { font-size: 1.05em; }
.katex-display { margin: 6px 0; }
@media print { .toolbar { display: none; } body { padding: 0; max-width: none; } }
"""

# 打印页用本地 KaTeX（frontend/public/katex，随前端一起部署）渲染 $...$、\(...\)、$$...$$、\[...\] 公式
PRINT_KATEX_CSS_LINK = "<link rel='stylesheet' href='/katex/katex.min.css'>"
PRINT_MATH_SCRIPT = r"""
<script src='/katex/katex.min.js'></script>
<script src='/katex/contrib/auto-render.min.js'></script>
<script>
if (window.renderMathInElement) {
  renderMathInElement(document.body, {
    delimiters: [
      { left: '$$', right: '$$', display: true },
      { left: '\\[', right: '\\]', display: true },
      { left: '\\(', right: '\\)', display: false },
      { left: '$', right: '$', display: false }
    ],
    throwOnError: false
  });
}
</script>
"""


def build_print_html(session: Session, paper: QuizPaper, part: str = "paper") -> str:
    data = serialize_paper(session, paper)
    show_answer = part == "answer"
    chunks: list[str] = [
        "<!doctype html><html lang='zh-CN'><head><meta charset='utf-8'>",
        "<meta name='viewport' content='width=device-width, initial-scale=1'>",
        f"<title>{escape(paper.title)}{'（答案版）' if show_answer else ''}</title>",
        f"<style>{PRINT_CSS}</style>{PRINT_KATEX_CSS_LINK}</head><body>",
        "<div class='toolbar'><button onclick='window.print()'>打印 / 保存为 PDF</button></div>",
        f"<h1>{escape(paper.title)}{'（答案与解析）' if show_answer else ''}</h1>",
        f"<div class='meta'>时间范围：{escape(paper.week_start)} ~ {escape(paper.week_end)} ｜ 建议用时：{paper.duration_min} 分钟 ｜ 满分：{paper.total_score} 分</div>",
        "<div class='meta'>姓名：____________　　日期：____________　　得分：____________</div>",
    ]
    for section in data["sections"]:
        chunks.append(f"<h2>{escape(section['title'])}（共 {len(section['items'])} 题，{section['score']} 分）</h2>")
        for item in section["items"]:
            chunks.append("<div class='question'>")
            chunks.append(
                f"<div class='stem'><span class='no'>{item['order_no']}.</span> {escape(item['stem'])} "
                f"<span class='score'>({item['score']}分)</span></div>"
            )
            if item["options"]:
                chunks.append(
                    "<div class='options'>"
                    + "".join(f"<div>{escape(str(o))}</div>" for o in item["options"])
                    + "</div>"
                )
            if show_answer:
                chunks.append(f"<div class='answer'><b>答案：</b>{escape(item['answer'])}</div>")
                if item["explanation_md"]:
                    chunks.append(
                        f"<div class='explanation'><b>解析：</b><pre>{escape(item['explanation_md'])}</pre></div>"
                    )
                if item["kp_names"]:
                    chunks.append(f"<div class='kp'>知识点：{escape('、'.join(item['kp_names']))}</div>")
            else:
                chunks.append("<div class='space'></div>")
            chunks.append("</div>")
    chunks.append(PRINT_MATH_SCRIPT)
    chunks.append("</body></html>")
    return "".join(chunks)
