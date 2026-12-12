# HealthTrack - Patient Symptom Tracker

A small web application where a patient logs symptoms (description, severity 1-10, timestamp),
sees them in a table and a severity-over-time line chart, and the data is served through a
validated REST API that a healthcare provider's tools could also call.

HealthTrack is a fictional startup; this is a synthetic assessment project.

## What is covered

| Requirement | Priority | Where |
|---|---|---|
| Data model: patient ID, symptom description, severity (1-10), timestamp | Must | `app/models.py` |
| API endpoint to submit entries, rejecting empty descriptions and severity outside 1-10 | Must | `POST /api/symptoms` - `app/routes.py`, `app/schemas.py` |
| Retrieve all logs for a patient, sorted by timestamp | Must | `GET /api/patients/{id}/symptoms` - `app/crud.py` |
| Simple front-end to submit symptoms and view them in a table | Should | `app/static/` |
| Front-end error handling for failed submissions, with user feedback | Should | `app/static/app.js` (`api()` and the submit handler) |
| Line chart of severity over time | Could | `renderChart()` in `app/static/app.js` (hand-drawn SVG) |

Out of scope, as the brief says: authentication, deployment, external health-system integration.

## Tech stack

- **Python 3.10+**, **FastAPI** (API + serves the front-end), **SQLAlchemy 2** with **SQLite**
- **Pydantic v2** for validation
- Front-end: plain HTML, CSS and JavaScript. No build step and no npm.
- **pytest** for tests

## Setup and run

You need Python 3.10 or newer.

**Windows (PowerShell)**
```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload
```
If PowerShell blocks the activate script, run
`Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` once in that window, or use `cmd`
and run `.venv\Scripts\activate.bat`.

**macOS / Linux**
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open <http://127.0.0.1:8000>. Interactive API docs are at <http://127.0.0.1:8000/docs>.
The SQLite file `healthtrack.db` is created automatically on first run.

## Run the tests

```bash
pip install -r requirements-dev.txt
pytest
```

The 33 tests use a throw-away in-memory database, so they never touch real data.
They cover the model, every validation rule (including boundary values 1, 10, 0 and 11),
sorting, per-patient isolation, and that the front-end is served.

## Using the app

1. Type a patient ID (for example `P001`) and choose **Load my logs**.
2. Describe the symptom, pick a severity from 1 to 10, and choose **Save symptom**.
3. The table and chart update. Use **Sort by time** to flip between oldest-first and newest-first.

## API

### `POST /api/symptoms`
```bash
curl -X POST http://127.0.0.1:8000/api/symptoms \
  -H "Content-Type: application/json" \
  -d '{"patient_id": "P001", "description": "Headache", "severity": 6}'
```
`201 Created` returns the saved entry. `timestamp` is optional; the server uses the current UTC time
when it is omitted (useful for back-filling an earlier entry).

Invalid input returns `422` with a field-by-field message:
```json
{"detail": "Some fields are invalid.",
 "errors": {"description": "Symptom description must not be empty.",
            "severity": "Severity must be a whole number from 1 to 10."}}
```

Validation rules: `description` is trimmed and must be 1-500 characters; `severity` must be a real
integer 1-10 (strings, decimals and booleans are rejected); `patient_id` is 1-64 characters of
letters, numbers, `.`, `-`, `_`; `timestamp` cannot be in the future.

### `GET /api/patients/{patient_id}/symptoms?order=asc|desc`
Returns all logs for that patient sorted by timestamp (`asc` by default, ties broken by `id`).
An unknown patient returns `200` with an empty list, because "no logs yet" is a normal state.

## Key decisions and trade-offs

- **FastAPI + SQLite.** Zero external services, so the project runs with three commands. The
  SQLAlchemy layer means moving to PostgreSQL only needs `HEALTHTRACK_DB_URL` to change.
- **Layers kept separate.** `routes.py` handles HTTP, `schemas.py` handles validation, `crud.py`
  handles queries, `models.py` handles storage. Each can change without touching the others.
- **Validation in two places.** Pydantic validates every request. The database also has a `CHECK`
  constraint on severity, so bad data cannot get in even if someone writes to the DB another way.
- **Strict severity type.** `"5"` or `5.5` are rejected rather than silently converted, so the API
  contract is unambiguous.
- **UTC everywhere.** Timestamps are stored as UTC and returned with a `Z`; the browser converts to
  the patient's local time for display. Offsets such as `+05:30` are converted on input.
- **Sorting happens in the database**, using an index on `(patient_id, timestamp)`.
- **No chart library.** The line chart is ~60 lines of SVG, which keeps the project dependency-free
  and works offline. The trade-off is fewer features (no zoom, no animation).
- **XSS safety.** User text is always inserted with `textContent`, never `innerHTML`.
- **Failed submissions keep the form filled.** Network errors, timeouts (8 s), server errors and
  validation errors each show a specific message and the patient never loses what they typed.

## Known limitations

- There is no authentication (explicitly out of scope), so anyone who knows a patient ID can read
  its logs. A real product would need login and per-patient authorisation.
- No pagination: all logs for a patient are returned. Fine for this scale; add `limit`/`offset`
  before patients accumulate thousands of entries.
- There are no browser-level (end-to-end) tests; the front-end was checked manually.

## Project layout

```
app/
  main.py        app setup, error format, serves the front-end
  routes.py      API endpoints
  schemas.py     request/response models and validation rules
  crud.py        database queries
  models.py      SQLAlchemy table definition
  database.py    engine and session handling
  static/        index.html, styles.css, app.js
tests/           pytest suite
```

## AI usage

I used Claude (Anthropic) as an AI assistant for this project, as the brief allows.

- **What it helped with:** the initial project structure, the first draft of the backend (model,
  validation, endpoints), the front-end, the test suite and this README.
- **What I verified:** I read through the code to understand how each part works, ran the app
  locally, and ran the 33 automated tests (all pass). I also tested by hand: an empty description,
  severity 0 and 11, an empty patient ID, sorting oldest/newest first, and stopping the server to
  check that the error message appears and my typed text is kept.
- **What I changed afterwards:** I improved the message shown when the patient ID is empty and
  added a hint in the empty table.