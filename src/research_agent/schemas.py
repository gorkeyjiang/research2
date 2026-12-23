from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field

Subject = Literal["chinese", "math", "english", "science"]


class KnowledgePointSuggestion(BaseModel):
    name: str
    is_new: bool = False
    kp_id: int | None = None
    confidence: float = 0.5


class ExtractDraft(BaseModel):
    question_text: str = ""
    options: list[str] = Field(default_factory=list)
    question_format: str = "solve"
    student_answer: str = ""
    correct_answer: str = ""
    subject: str = "math"
    subject_confidence: float = 0.5
    domain: str = ""
    error_reason: str = "concept"
    difficulty: int = 3
    knowledge_points: list[KnowledgePointSuggestion] = Field(default_factory=list)
    ai_summary: str = ""
    images: list[str] = Field(default_factory=list)
    mode: str = "openai"  # openai | fake


class MistakeCreate(BaseModel):
    question_text: str = ""
    options: list[str] = Field(default_factory=list)
    question_format: str = "solve"
    student_answer: str = ""
    correct_answer: str = ""
    subject: str = "math"
    domain: str = ""
    grade: str = ""
    source: str = ""
    occurred_on: str = ""
    error_reason: str = "concept"
    difficulty: int = 3
    images: list[str] = Field(default_factory=list)
    ai_summary: str = ""
    kp_ids: list[int] = Field(default_factory=list)
    kp_names: list[str] = Field(default_factory=list)


class MistakeUpdate(BaseModel):
    question_text: str | None = None
    options: list[str] | None = None
    question_format: str | None = None
    student_answer: str | None = None
    correct_answer: str | None = None
    subject: str | None = None
    domain: str | None = None
    grade: str | None = None
    source: str | None = None
    occurred_on: str | None = None
    error_reason: str | None = None
    difficulty: int | None = None
    images: list[str] | None = None
    ai_summary: str | None = None
    status: str | None = None
    kp_ids: list[int] | None = None
    kp_names: list[str] | None = None


class AttemptCreate(BaseModel):
    result: Literal["correct", "partial", "wrong"]
    student_answer: str = ""
    time_spent_sec: int = 0
    source: str = "redo"


class ExplainRequest(BaseModel):
    mode: Literal["standard", "socratic", "simple"] = "standard"
    force: bool = False


class TutorRequest(BaseModel):
    question: str
    session_id: str = "default"


class KPOut(BaseModel):
    id: int
    subject: str
    name: str
    parent_id: int | None = None


class KPMergeRequest(BaseModel):
    source_id: int
    target_id: int


class WeaknessQuery(BaseModel):
    subject: str | None = None
    days: int = 30


class QuizGenerateRequest(BaseModel):
    title: str = ""
    week_start: str = ""
    week_end: str = ""
    subjects: dict[str, int] = Field(default_factory=lambda: {"chinese": 2, "math": 4, "english": 2, "science": 2})
    mix: dict[str, float] = Field(default_factory=lambda: {"redo": 0.3, "variant": 0.4, "new": 0.3})
    difficulty: str = "auto"
    duration_min: int = 40
    score_per_item: float = 5


class QuizItemUpdate(BaseModel):
    stem: str | None = None
    options: list[str] | None = None
    answer: str | None = None
    explanation_md: str | None = None
    question_type: str | None = None
    score: float | None = None


class QuizSubmitRequest(BaseModel):
    answers: dict[str, str] = Field(default_factory=dict)


class QuizRegenerateRequest(BaseModel):
    origin: str | None = None


class SerializedMistake(BaseModel):
    id: int
    subject: str
    domain: str = ""
    grade: str = ""
    source: str = ""
    occurred_on: str = ""
    question_text: str = ""
    question_format: str = "solve"
    options: list[str] = Field(default_factory=list)
    images: list[str] = Field(default_factory=list)
    student_answer: str = ""
    correct_answer: str = ""
    error_reason: str = "concept"
    difficulty: int = 3
    status: str = "open"
    ai_summary: str = ""
    created_at: datetime | None = None
    updated_at: datetime | None = None
    knowledge_points: list[dict[str, Any]] = Field(default_factory=list)
    explanation: str = ""
    explanation_mode: str = ""
    attempts: list[dict[str, Any]] = Field(default_factory=list)
