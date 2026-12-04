from datetime import date

from fastapi import APIRouter
from sqlalchemy.exc import IntegrityError

from app.dependencies import CurrentUser, DbSession
from app.models import ExamStudyLog, StudyLog
from app.routers.academic import validate_period
from app.schemas import StudyLogRead, StudyLogWrite

router = APIRouter(prefix="/study-logs", tags=["study logs"])


def log_target(study_date: date, period_id: str | None, db: DbSession, user_id: str):
    key: dict[str, str | date] = {"user_id": user_id, "study_date": study_date}
    if period_id is None or period_id == "unfiled":
        return StudyLog, key
    validate_period(period_id, db, user_id)
    key["period_id"] = period_id
    return ExamStudyLog, key


@router.get("/{study_date}", response_model=StudyLogRead | None)
def get_study_log(
    study_date: date, db: DbSession, current_user: CurrentUser, period_id: str | None = None
) -> StudyLog | ExamStudyLog | None:
    model, key = log_target(study_date, period_id, db, current_user.id)
    return db.get(model, key)


@router.put("/{study_date}", response_model=StudyLogRead)
def save_study_log(
    study_date: date,
    payload: StudyLogWrite,
    db: DbSession,
    current_user: CurrentUser,
    period_id: str | None = None,
) -> StudyLog | ExamStudyLog:
    model, key = log_target(study_date, period_id, db, current_user.id)
    log = db.get(model, key)
    values = payload.model_dump()
    if log is None:
        log = model(**key, **values)
        db.add(log)
        try:
            db.commit()
            return log
        except IntegrityError:
            db.rollback()
            log = db.get(model, key)
            if log is None:
                raise

    for field, value in values.items():
        setattr(log, field, value)
    db.commit()
    return log
