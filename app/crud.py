"""Database access functions, kept separate from the HTTP layer."""
from typing import Literal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import SymptomLog
from app.schemas import SymptomLogCreate, utc_now


def create_symptom_log(db: Session, data: SymptomLogCreate) -> SymptomLog:
    log = SymptomLog(
        patient_id=data.patient_id,
        description=data.description,
        severity=data.severity,
        timestamp=data.timestamp or utc_now(),
    )
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


def get_symptom_logs(
    db: Session, patient_id: str, order: Literal["asc", "desc"] = "asc"
) -> list[SymptomLog]:
    """Return all logs for one patient, sorted by timestamp.

    `id` is a tie-breaker so two logs with the same timestamp always come
    back in a stable order.
    """
    if order == "desc":
        ordering = (SymptomLog.timestamp.desc(), SymptomLog.id.desc())
    else:
        ordering = (SymptomLog.timestamp.asc(), SymptomLog.id.asc())
    stmt = select(SymptomLog).where(SymptomLog.patient_id == patient_id).order_by(*ordering)
    return list(db.scalars(stmt))
