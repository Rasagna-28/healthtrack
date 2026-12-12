"""Request and response schemas. All input validation lives here."""
import re
from datetime import datetime, timedelta, timezone
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_serializer, field_validator

MAX_DESCRIPTION_LENGTH = 500
PATIENT_ID_PATTERN = r"^[A-Za-z0-9_.-]{1,64}$"
_PATIENT_ID_RE = re.compile(PATIENT_ID_PATTERN)
# Allow a little clock drift between a client and the server.
_FUTURE_TOLERANCE = timedelta(minutes=5)


def validate_patient_id(value: str) -> str:
    value = value.strip()
    if not _PATIENT_ID_RE.match(value):
        raise ValueError(
            "Patient ID must be 1-64 characters: letters, numbers, dot, dash or underscore."
        )
    return value


def utc_now() -> datetime:
    """Current time as naive UTC (the format stored in the database)."""
    return datetime.now(timezone.utc).replace(tzinfo=None)


class SymptomLogCreate(BaseModel):
    patient_id: str
    description: str
    # strict=True: only real integers. Rejects "5", 5.5 and true.
    severity: int = Field(strict=True, ge=1, le=10)
    # Optional. Defaults to "now" on the server.
    timestamp: Optional[datetime] = None

    @field_validator("patient_id")
    @classmethod
    def _check_patient_id(cls, value: str) -> str:
        return validate_patient_id(value)

    @field_validator("description")
    @classmethod
    def _check_description(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Symptom description must not be empty.")
        if len(value) > MAX_DESCRIPTION_LENGTH:
            raise ValueError(
                f"Symptom description must be at most {MAX_DESCRIPTION_LENGTH} characters."
            )
        return value

    @field_validator("timestamp")
    @classmethod
    def _normalise_timestamp(cls, value: Optional[datetime]) -> Optional[datetime]:
        if value is None:
            return None
        # Timezone-aware values are converted to UTC; naive values are taken as UTC.
        if value.tzinfo is not None:
            value = value.astimezone(timezone.utc).replace(tzinfo=None)
        if value > utc_now() + _FUTURE_TOLERANCE:
            raise ValueError("Timestamp cannot be in the future.")
        return value


class SymptomLogRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    patient_id: str
    description: str
    severity: int
    timestamp: datetime

    @field_serializer("timestamp")
    def _serialise_timestamp(self, value: datetime) -> str:
        # Stored as naive UTC; send it out as ISO-8601 with an explicit "Z".
        return value.isoformat(timespec="seconds") + "Z"
