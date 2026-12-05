from fastapi import APIRouter, HTTPException, status
from sqlalchemy import delete, select

from app.dependencies import CurrentUser, DbSession
from app.models import Grade
from app.routers.academic import validate_period
from app.schemas import GradeRead, GradeWrite

router = APIRouter(prefix="/grades", tags=["grades"])


@router.get("", response_model=list[GradeRead])
def list_grades(
    db: DbSession, current_user: CurrentUser, period_id: str | None = None
) -> list[Grade]:
    statement = select(Grade).where(Grade.user_id == current_user.id)
    if period_id in (None, "unfiled"):
        statement = statement.where(Grade.period_id.is_(None))
    else:
        validate_period(period_id, db, current_user.id)
        statement = statement.where(Grade.period_id == period_id)
    return list(db.scalars(statement.order_by(Grade.created_at, Grade.id)))


@router.post("", response_model=GradeRead, status_code=status.HTTP_201_CREATED)
def create_grade(payload: GradeWrite, db: DbSession, current_user: CurrentUser) -> Grade:
    validate_period(payload.period_id, db, current_user.id)
    grade = Grade(user_id=current_user.id, **payload.model_dump())
    db.add(grade)
    db.commit()
    db.refresh(grade)
    return grade


@router.put("/{grade_id}", response_model=GradeRead)
def update_grade(
    grade_id: str, payload: GradeWrite, db: DbSession, current_user: CurrentUser
) -> Grade:
    grade = db.scalar(select(Grade).where(Grade.id == grade_id, Grade.user_id == current_user.id))
    if grade is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="成绩记录不存在")
    changes = payload.model_dump()
    if "period_id" in payload.model_fields_set:
        validate_period(payload.period_id, db, current_user.id)
    else:
        changes.pop("period_id")
    for field, value in changes.items():
        setattr(grade, field, value)
    db.commit()
    db.refresh(grade)
    return grade


@router.delete("/{grade_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_grade(grade_id: str, db: DbSession, current_user: CurrentUser) -> None:
    result = db.execute(
        delete(Grade).where(Grade.id == grade_id, Grade.user_id == current_user.id)
    )
    if result.rowcount == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="成绩记录不存在")
    db.commit()
