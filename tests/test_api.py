import pytest
from sqlalchemy.exc import IntegrityError

from app.models import SymptomLog


def make_entry(**overrides):
    entry = {"patient_id": "P001", "description": "Headache", "severity": 5}
    entry.update(overrides)
    return entry


# ---------- Requirement 1: data model ----------

def test_model_has_required_fields(client):
    res = client.post("/api/symptoms", json=make_entry())
    assert res.status_code == 201
    body = res.json()
    assert body["id"] >= 1
    assert body["patient_id"] == "P001"
    assert body["description"] == "Headache"
    assert body["severity"] == 5
    assert body["timestamp"].endswith("Z")  # server-assigned UTC timestamp


def test_database_itself_rejects_out_of_range_severity():
    """The CHECK constraint protects the data even if the API is bypassed."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.database import Base
    from app.schemas import utc_now

    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        db.add(SymptomLog(patient_id="P1", description="x", severity=11, timestamp=utc_now()))
        with pytest.raises(IntegrityError):
            db.commit()


# ---------- Requirement 2: submit endpoint + validation ----------

@pytest.mark.parametrize("severity", [1, 10])
def test_accepts_severity_boundaries(client, severity):
    assert client.post("/api/symptoms", json=make_entry(severity=severity)).status_code == 201


@pytest.mark.parametrize("severity", [0, 11, -3, 100])
def test_rejects_severity_out_of_range(client, severity):
    res = client.post("/api/symptoms", json=make_entry(severity=severity))
    assert res.status_code == 422
    assert "severity" in res.json()["errors"]


@pytest.mark.parametrize("severity", ["5", 5.5, True, None])
def test_rejects_non_integer_severity(client, severity):
    res = client.post("/api/symptoms", json=make_entry(severity=severity))
    assert res.status_code == 422
    assert "severity" in res.json()["errors"]


@pytest.mark.parametrize("description", ["", "   ", "\n\t "])
def test_rejects_empty_description(client, description):
    res = client.post("/api/symptoms", json=make_entry(description=description))
    assert res.status_code == 422
    assert "description" in res.json()["errors"]


def test_rejects_too_long_description(client):
    res = client.post("/api/symptoms", json=make_entry(description="a" * 501))
    assert res.status_code == 422


def test_description_is_trimmed(client):
    res = client.post("/api/symptoms", json=make_entry(description="  Sore throat  "))
    assert res.json()["description"] == "Sore throat"


@pytest.mark.parametrize("field", ["patient_id", "description", "severity"])
def test_rejects_missing_fields(client, field):
    entry = make_entry()
    del entry[field]
    res = client.post("/api/symptoms", json=entry)
    assert res.status_code == 422
    assert field in res.json()["errors"]


@pytest.mark.parametrize("patient_id", ["", "  ", "has space", "bad/slash", "x" * 65])
def test_rejects_invalid_patient_id(client, patient_id):
    res = client.post("/api/symptoms", json=make_entry(patient_id=patient_id))
    assert res.status_code == 422
    assert "patient_id" in res.json()["errors"]


def test_rejects_future_timestamp(client):
    res = client.post("/api/symptoms", json=make_entry(timestamp="2999-01-01T00:00:00Z"))
    assert res.status_code == 422
    assert "timestamp" in res.json()["errors"]


def test_invalid_entry_is_not_saved(client):
    client.post("/api/symptoms", json=make_entry(severity=99))
    assert client.get("/api/patients/P001/symptoms").json() == []


# ---------- Requirement 3: retrieve logs sorted by timestamp ----------

def test_logs_returned_sorted_by_timestamp_even_if_inserted_out_of_order(client):
    stamps = ["2024-03-03T10:00:00Z", "2024-03-01T10:00:00Z", "2024-03-02T10:00:00Z"]
    for i, ts in enumerate(stamps):
        client.post("/api/symptoms", json=make_entry(description=f"entry {i}", timestamp=ts))

    asc = client.get("/api/patients/P001/symptoms").json()
    assert [e["timestamp"] for e in asc] == [
        "2024-03-01T10:00:00Z",
        "2024-03-02T10:00:00Z",
        "2024-03-03T10:00:00Z",
    ]
    desc = client.get("/api/patients/P001/symptoms?order=desc").json()
    assert [e["timestamp"] for e in desc] == [e["timestamp"] for e in reversed(asc)]


def test_only_returns_logs_for_requested_patient(client):
    client.post("/api/symptoms", json=make_entry(patient_id="P001", description="mine"))
    client.post("/api/symptoms", json=make_entry(patient_id="P002", description="theirs"))
    logs = client.get("/api/patients/P001/symptoms").json()
    assert [e["description"] for e in logs] == ["mine"]


def test_unknown_patient_returns_empty_list(client):
    res = client.get("/api/patients/nobody/symptoms")
    assert res.status_code == 200
    assert res.json() == []


def test_invalid_order_param_is_rejected(client):
    assert client.get("/api/patients/P001/symptoms?order=sideways").status_code == 422


def test_timezone_offsets_are_converted_to_utc(client):
    res = client.post("/api/symptoms", json=make_entry(timestamp="2024-05-01T12:00:00+05:30"))
    assert res.json()["timestamp"] == "2024-05-01T06:30:00Z"


# ---------- Front-end is served ----------

def test_frontend_is_served(client):
    res = client.get("/")
    assert res.status_code == 200
    assert "HealthTrack" in res.text
