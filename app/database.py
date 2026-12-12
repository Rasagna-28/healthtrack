"""Database engine, session factory and the FastAPI session dependency."""
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker

# Override with the HEALTHTRACK_DB_URL environment variable if needed.
DATABASE_URL = os.getenv("HEALTHTRACK_DB_URL", "sqlite:///./healthtrack.db")

# check_same_thread=False is required for SQLite because FastAPI may use a
# different worker thread for each request.
_connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    """Yield one database session per request and always close it."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
