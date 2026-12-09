"""SQLAlchemy engine, declarative base, and session management for SQLite."""

from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Generator

from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from config import Config


class Base(DeclarativeBase):
    """Base declarative class for all SQLAlchemy ORM models."""


_engine: Engine | None = None
SessionLocal: sessionmaker[Session] = sessionmaker(autocommit=False, autoflush=False, expire_on_commit=False)


def configure_engine(database_uri: str | None = None) -> Engine:
    """Create or reconfigure the SQLAlchemy engine and bind SessionLocal."""
    global _engine
    uri = database_uri or Config.SQLALCHEMY_DATABASE_URI
    connect_args = {"check_same_thread": False} if uri.startswith("sqlite") else {}
    if uri.startswith("sqlite:///") and ":memory:" not in uri:
        db_file = uri.replace("sqlite:///", "", 1)
        Path(db_file).parent.mkdir(parents=True, exist_ok=True)
    _engine = create_engine(uri, connect_args=connect_args, future=True)
    SessionLocal.configure(bind=_engine)
    return _engine


def init_db(database_uri: str | None = None) -> Engine:
    """Initialize database engine and create all tables if they do not exist."""
    # Import models here so Base.metadata knows about all ORM mappings
    import models.trip  # noqa: F401

    engine = configure_engine(database_uri)
    Base.metadata.create_all(bind=engine)
    return engine


@contextmanager
def get_db_session() -> Generator[Session, None, None]:
    """Provide a transactional scope around a series of database operations."""
    if _engine is None:
        init_db()
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
