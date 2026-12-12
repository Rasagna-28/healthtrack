"""Application entry point: wires the API, error format and static front-end."""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.database import Base, engine
from app.routes import router

STATIC_DIR = Path(__file__).parent / "static"


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)  # creates the table on first run
    yield


app = FastAPI(title="HealthTrack - Patient Symptom Tracker", version="1.0.0", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    """Return 422 with a simple {field: message} map the front-end can show."""
    errors: dict[str, str] = {}
    for err in exc.errors():
        # loc looks like ("body", "severity") or ("path", "patient_id").
        field = str(err["loc"][-1]) if err["loc"] else "request"
        message = err["msg"].removeprefix("Value error, ")
        if err["type"] == "missing":
            message = "This field is required."
        elif field == "severity":
            message = "Severity must be a whole number from 1 to 10."
        errors.setdefault(field, message)
    return JSONResponse(
        status_code=422,
        content={"detail": "Some fields are invalid.", "errors": errors},
    )


app.include_router(router)
# Registered last so /api/* routes win. Serves index.html at "/".
app.mount("/", StaticFiles(directory=STATIC_DIR, html=True), name="static")
