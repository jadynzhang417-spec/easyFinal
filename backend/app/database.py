from collections.abc import Generator

from sqlalchemy import create_engine, inspect
from sqlalchemy.engine import Engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import settings


class Base(DeclarativeBase):
    pass


connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=connect_args, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)


def initialize_database(database: Engine) -> None:
    Base.metadata.create_all(bind=database)
    with database.begin() as connection:
        schema = inspect(connection)
        for table, field in (
            ("tasks", "period_id"),
            ("grades", "period_id"),
            ("courses", "semester_id"),
            ("materials", "semester_id"),
        ):
            if field not in {column["name"] for column in schema.get_columns(table)}:
                connection.exec_driver_sql(
                    f"ALTER TABLE {table} ADD COLUMN {field} VARCHAR(36) "
                    "REFERENCES academic_periods(id)"
                )
            connection.exec_driver_sql(
                f"CREATE INDEX IF NOT EXISTS ix_{table}_{field} ON {table} ({field})"
            )
        course_columns = {column["name"] for column in schema.get_columns("courses")}
        for field in ("exam_start_time", "exam_end_time"):
            if field not in course_columns:
                connection.exec_driver_sql(f"ALTER TABLE courses ADD COLUMN {field} TIME")


def get_db() -> Generator[Session, None, None]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
