from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    from app.models import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _migrate_sqlite()


def _migrate_sqlite():
    inspector = inspect(engine)
    if "concepts" not in inspector.get_table_names():
        return
    columns = {column["name"] for column in inspector.get_columns("concepts")}
    with engine.begin() as conn:
        if "aliases" not in columns:
            conn.execute(text("ALTER TABLE concepts ADD COLUMN aliases TEXT DEFAULT ''"))
