"""Database model: one row per logged symptom."""
from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class SymptomLog(Base):
    __tablename__ = "symptom_logs"
    __table_args__ = (
        # Defence in depth: the API validates severity, and the database
        # refuses bad values even if some other code path writes to it.
        CheckConstraint("severity >= 1 AND severity <= 10", name="ck_severity_range"),
        # Serves the main query: "all logs for a patient, ordered by time".
        Index("ix_symptom_logs_patient_timestamp", "patient_id", "timestamp"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    patient_id: Mapped[str] = mapped_column(String(64), nullable=False)
    description: Mapped[str] = mapped_column(String(500), nullable=False)
    severity: Mapped[int] = mapped_column(Integer, nullable=False)
    # Always stored as naive UTC. The schema layer converts on the way in/out.
    timestamp: Mapped[datetime] = mapped_column(DateTime, nullable=False)
