from datetime import date, time

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.dependencies import CurrentUser, DbSession
from app.models import Course
from app.routers.academic import validate_semester
from app.schemas import CourseCreate, CourseRead, CourseUpdate

router = APIRouter(prefix="/courses", tags=["courses"])

EXAM_TIME_FIELDS = ("exam_start_time", "exam_end_time")


def validate_exam_schedule(
    exam_date: date | None, start: time | None, end: time | None
) -> None:
    if start is None and end is None:
        return
    if exam_date is None:
        raise HTTPException(status_code=422, detail="请先选择考试日期")
    if start is None or end is None:
        raise HTTPException(status_code=422, detail="请同时填写开始和结束时间")
    if any(value.tzinfo is not None or value.second or value.microsecond for value in (start, end)):
        raise HTTPException(status_code=422, detail="考试时间请填写到小时和分钟")
    if start >= end:
        raise HTTPException(status_code=422, detail="结束时间必须晚于开始时间")


@router.get("", response_model=list[CourseRead])
def list_courses(
    db: DbSession, current_user: CurrentUser, semester_id: str | None = None
) -> list[Course]:
    validate_semester(semester_id, db, current_user.id)
    statement = (
        select(Course)
        .where(Course.user_id == current_user.id, Course.semester_id == semester_id)
        .order_by(
            Course.exam_date.asc().nulls_last(),
            Course.exam_start_time.asc().nulls_last(),
            Course.created_at,
            Course.id,
        )
    )
    return list(db.scalars(statement).all())


@router.post("", response_model=CourseRead, status_code=status.HTTP_201_CREATED)
def create_course(payload: CourseCreate, db: DbSession, current_user: CurrentUser) -> Course:
    validate_semester(payload.semester_id, db, current_user.id)
    validate_exam_schedule(payload.exam_date, payload.exam_start_time, payload.exam_end_time)
    course = Course(user_id=current_user.id, **payload.model_dump())
    db.add(course)
    db.commit()
    db.refresh(course)
    return course


def owned_course(course_id: str, db: DbSession, user_id: str) -> Course:
    course = db.scalar(select(Course).where(Course.id == course_id, Course.user_id == user_id))
    if not course:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="课程不存在")
    return course


@router.get("/{course_id}", response_model=CourseRead)
def get_course(course_id: str, db: DbSession, current_user: CurrentUser) -> Course:
    return owned_course(course_id, db, current_user.id)


@router.patch("/{course_id}", response_model=CourseRead)
def update_course(
    course_id: str,
    payload: CourseUpdate,
    db: DbSession,
    current_user: CurrentUser,
) -> Course:
    course = owned_course(course_id, db, current_user.id)
    changes = payload.model_dump(exclude_unset=True)
    if "semester_id" in changes:
        validate_semester(changes["semester_id"], db, current_user.id)
    if "exam_date" in changes and changes["exam_date"] is None:
        for field in EXAM_TIME_FIELDS:
            changes.setdefault(field, None)
    if set(changes).intersection(("exam_date", *EXAM_TIME_FIELDS)):
        validate_exam_schedule(
            changes.get("exam_date", course.exam_date),
            changes.get("exam_start_time", course.exam_start_time),
            changes.get("exam_end_time", course.exam_end_time),
        )
    for field, value in changes.items():
        setattr(course, field, value)
    db.commit()
    db.refresh(course)
    return course


@router.delete("/{course_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_course(course_id: str, db: DbSession, current_user: CurrentUser) -> None:
    course = owned_course(course_id, db, current_user.id)
    db.delete(course)
    db.commit()
