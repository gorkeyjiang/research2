from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ...db import get_db
from ...services.weakness import compute_weakness, save_weakness_snapshots

router = APIRouter(prefix="/api/weakness", tags=["weakness"])


def _clamp_days(days: int) -> int:
    return max(1, min(180, int(days or 30)))


@router.get("")
def get_weakness(subject: str | None = None, days: int = 30, db: Session = Depends(get_db)) -> dict:
    return compute_weakness(db, days=_clamp_days(days), subject=subject)


@router.post("/refresh")
def refresh_weakness(days: int = 30, db: Session = Depends(get_db)) -> dict:
    payload = save_weakness_snapshots(db, days=_clamp_days(days))
    db.commit()
    return payload
