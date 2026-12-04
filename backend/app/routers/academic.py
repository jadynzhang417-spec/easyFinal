from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from app.dependencies import CurrentUser, DbSession
from app.models import AcademicPeriod, AcademicProfile, User
from app.schemas import AcademicPeriodCreate, AcademicPeriodRead, AcademicRead, AcademicSettings

router = APIRouter(prefix="/academic", tags=["academic"])


def owned_period(period_id: str, db: DbSession, user_id: str) -> AcademicPeriod:
    period = db.scalar(
        select(AcademicPeriod).where(
            AcademicPeriod.id == period_id,
            AcademicPeriod.user_id == user_id,
        )
    )
    if period is None:
        raise HTTPException(status_code=404, detail="考试分类不存在")
    return period


def validate_period(period_id: str | None, db: DbSession, user_id: str) -> None:
    if period_id is not None:
        owned_period(period_id, db, user_id)


def validate_semester(semester_id: str | None, db: DbSession, user_id: str) -> None:
    if semester_id is not None and not owned_period(semester_id, db, user_id).is_final:
        raise HTTPException(status_code=400, detail="请选择一个学期")


def semester_for_period(period_id: str | None, db: DbSession, user_id: str) -> str | None:
    if period_id is None:
        return None
    period = owned_period(period_id, db, user_id)
    if period.is_final:
        return period.id
    return db.scalars(
        select(AcademicPeriod.id).where(
            AcademicPeriod.user_id == user_id,
            AcademicPeriod.academic_year == period.academic_year,
            AcademicPeriod.half == period.half,
            AcademicPeriod.is_final.is_(True),
        )
    ).one()


def read_academic(db: DbSession, user_id: str) -> AcademicRead:
    profile = db.get(AcademicProfile, user_id)
    periods = db.scalars(
        select(AcademicPeriod)
        .where(AcademicPeriod.user_id == user_id)
        .order_by(AcademicPeriod.academic_year, AcademicPeriod.half, AcademicPeriod.is_final.desc())
    )
    return AcademicRead(
        settings=AcademicSettings.model_validate(profile) if profile else None,
        periods=[AcademicPeriodRead.model_validate(period) for period in periods],
    )


@router.get("", response_model=AcademicRead)
def get_academic(db: DbSession, current_user: CurrentUser) -> AcademicRead:
    return read_academic(db, current_user.id)


@router.put("/settings", response_model=AcademicRead)
def save_settings(
    payload: AcademicSettings, db: DbSession, current_user: CurrentUser
) -> AcademicRead:
    user_id = current_user.id
    # Serialize settings updates for this account, including the first save.
    db.execute(update(User).where(User.id == user_id).values(username=User.username))
    profile = db.get(AcademicProfile, user_id)
    if profile is None:
        profile = AcademicProfile(user_id=user_id)
        db.add(profile)
    profile.entry_year = payload.entry_year
    profile.program_years = payload.program_years
    final_rows = db.execute(
        select(AcademicPeriod.academic_year, AcademicPeriod.half).where(
            AcademicPeriod.user_id == user_id,
            AcademicPeriod.is_final.is_(True),
        )
    )
    finals = {(year, half) for year, half in final_rows}
    for year in range(payload.entry_year, payload.entry_year + payload.program_years):
        for half in (1, 2):
            if (year, half) not in finals:
                db.add(
                    AcademicPeriod(
                        user_id=user_id, academic_year=year, half=half, name="期末", is_final=True
                    )
                )
    db.commit()
    return read_academic(db, user_id)


@router.post("/periods", response_model=AcademicPeriodRead, status_code=status.HTTP_201_CREATED)
def create_period(
    payload: AcademicPeriodCreate, db: DbSession, current_user: CurrentUser
) -> AcademicPeriod:
    final = db.scalar(
        select(AcademicPeriod.id).where(
            AcademicPeriod.user_id == current_user.id,
            AcademicPeriod.academic_year == payload.academic_year,
            AcademicPeriod.half == payload.half,
            AcademicPeriod.is_final.is_(True),
        )
    )
    if final is None:
        raise HTTPException(status_code=404, detail="请先选择一个学期")
    period = AcademicPeriod(user_id=current_user.id, **payload.model_dump(), is_final=False)
    db.add(period)
    try:
        db.commit()
    except IntegrityError as error:
        db.rollback()
        raise HTTPException(status_code=409, detail="本学期已存在同名考试分类") from error
    db.refresh(period)
    return period
