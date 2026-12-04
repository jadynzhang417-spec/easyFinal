from datetime import date

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.dependencies import CurrentUser, DbSession
from app.models import Course, Task
from app.routers.academic import semester_for_period, validate_period
from app.schemas import TaskCreate, TaskRead, TaskUpdate

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("", response_model=list[TaskRead])
def list_tasks(
    db: DbSession,
    current_user: CurrentUser,
    planned_date: date | None = Query(default=None),
    course_id: str | None = Query(default=None),
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    period_id: str | None = Query(default=None),
) -> list[Task]:
    if start_date and end_date and start_date > end_date:
        raise HTTPException(status_code=400, detail="起始日期不能晚于结束日期")
    statement = select(Task).where(Task.user_id == current_user.id)
    if period_id in (None, "unfiled"):
        statement = statement.where(Task.period_id.is_(None))
    else:
        validate_period(period_id, db, current_user.id)
        statement = statement.where(Task.period_id == period_id)
    if planned_date:
        statement = statement.where(Task.planned_date == planned_date)
    if course_id:
        statement = statement.where(Task.course_id == course_id)
    if start_date:
        statement = statement.where(Task.planned_date >= start_date)
    if end_date:
        statement = statement.where(Task.planned_date <= end_date)
    statement = statement.order_by(Task.planned_date, Task.created_at)
    return list(db.scalars(statement).all())


def validate_course(
    course_id: str | None, semester_id: str | None, db: DbSession, user_id: str
) -> None:
    if not course_id:
        return
    course = db.scalar(select(Course).where(Course.id == course_id, Course.user_id == user_id))
    if not course or course.semester_id != semester_id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="课程不在当前学期")


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
def create_task(payload: TaskCreate, db: DbSession, current_user: CurrentUser) -> Task:
    semester = semester_for_period(payload.period_id, db, current_user.id)
    validate_course(payload.course_id, semester, db, current_user.id)
    task = Task(user_id=current_user.id, **payload.model_dump())
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


def owned_task(task_id: str, db: DbSession, user_id: str) -> Task:
    task = db.scalar(select(Task).where(Task.id == task_id, Task.user_id == user_id))
    if not task:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="任务不存在")
    return task


@router.patch("/{task_id}", response_model=TaskRead)
def update_task(
    task_id: str,
    payload: TaskUpdate,
    db: DbSession,
    current_user: CurrentUser,
) -> Task:
    task = owned_task(task_id, db, current_user.id)
    changes = payload.model_dump(exclude_unset=True)
    period_id = changes.get("period_id", task.period_id)
    course_id = changes.get("course_id", task.course_id)
    if period_id != task.period_id or course_id != task.course_id:
        semester = semester_for_period(period_id, db, current_user.id)
        validate_course(course_id, semester, db, current_user.id)
    for field, value in changes.items():
        setattr(task, field, value)
    db.commit()
    db.refresh(task)
    return task


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_task(task_id: str, db: DbSession, current_user: CurrentUser) -> None:
    task = owned_task(task_id, db, current_user.id)
    db.delete(task)
    db.commit()
