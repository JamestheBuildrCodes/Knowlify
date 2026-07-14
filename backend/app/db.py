"""
SQLAlchemy engine + session. Import `SessionLocal` and use it as a
context manager everywhere a router or task needs to touch the DB:

    from app.db import SessionLocal
    with SessionLocal() as db:
        db.add(...)
        db.commit()

`init_db()` is a dev convenience for creating tables directly from the
models (fine for local/MVP). Once this goes to staging/production,
switch to Alembic migrations instead of calling this on startup --
`create_all` can't handle schema changes safely.
"""

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.models.schema import Base

engine = create_engine(settings.database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_db():
    """Dev-only table creation. Use Alembic for staging/production."""
    with engine.connect() as conn:
        # Required for the `embeddings.vector` column (Phase 2+, but the
        # column exists in the schema now, so the extension must exist
        # before create_all() runs).
        conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        conn.commit()

    Base.metadata.create_all(bind=engine)


def get_db():
    """FastAPI dependency version, for routes that prefer Depends(get_db)."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
