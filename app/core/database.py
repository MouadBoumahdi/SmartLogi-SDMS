from collections.abc import Generator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings

settings = get_settings()

# The engine: manages the connections to PostgreSQL.
engine = create_engine(settings.database_url, pool_pre_ping=True)

# The session factory: each call to SessionLocal() opens a new session.
SessionLocal = sessionmaker(bind=engine)


class Base(DeclarativeBase):
    """Parent class of every SQLAlchemy model (every table)."""


def get_db() -> Generator[Session, None, None]:
    """Give one database session per request, then always close it.

    Used in the routers with Depends(get_db).
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()