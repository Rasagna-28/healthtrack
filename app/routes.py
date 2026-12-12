"""HTTP API endpoints."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status
from sqlalchemy.orm import Session

from app import crud
from app.database import get_db
from app.schemas import PATIENT_ID_PATTERN, SymptomLogCreate, SymptomLogRead

router = APIRouter(prefix="/api", tags=["symptoms"])


@router.post(
    "/symptoms",
    response_model=SymptomLogRead,
    status_code=status.HTTP_201_CREATED,
    summary="Submit a new symptom entry",
)
def submit_symptom(payload: SymptomLogCreate, db: Session = Depends(get_db)):
    return crud.create_symptom_log(db, payload)


@router.get(
    "/patients/{patient_id}/symptoms",
    response_model=list[SymptomLogRead],
    summary="Get all symptom logs for a patient, sorted by timestamp",
)
def list_symptoms(
    patient_id: str = Path(pattern=PATIENT_ID_PATTERN),
    order: Literal["asc", "desc"] = Query("asc", description="Sort order by timestamp"),
    db: Session = Depends(get_db),
):
    return crud.get_symptom_logs(db, patient_id, order)


@router.get("/health", summary="Liveness check")
def health():
    return {"status": "ok"}
