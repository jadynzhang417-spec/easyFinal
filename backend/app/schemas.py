from datetime import date, datetime, time
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints

DisplayName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=40)]


class UserCreate(BaseModel):
    username: DisplayName
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    username: str
    email: EmailStr
    created_at: datetime


class UserUpdate(BaseModel):
    username: DisplayName


class AuthResponse(BaseModel):
    user: UserRead
    message: str


class AcademicSettings(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    entry_year: int = Field(ge=1900, le=2200)
    program_years: int = Field(ge=1, le=8)


class AcademicPeriodCreate(BaseModel):
    academic_year: int = Field(ge=1900, le=2207)
    half: Literal[1, 2]
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=40)]


class AcademicPeriodRead(AcademicPeriodCreate):
    model_config = ConfigDict(from_attributes=True)

    id: str
    is_final: bool


class AcademicRead(BaseModel):
    settings: AcademicSettings | None
    periods: list[AcademicPeriodRead]


class CourseBase(BaseModel):
    semester_id: str | None = None
    name: str = Field(min_length=1, max_length=120)
    credit: float = Field(default=0, ge=0, le=30)
    exam_date: date | None = None
    exam_start_time: time | None = None
    exam_end_time: time | None = None
    exam_type: str = Field(default="闭卷", max_length=30)
    target_score: int = Field(default=85, ge=0, le=100)
    mastery_level: int = Field(default=3, ge=1, le=5)
    difficulty: str = Field(default="一般", max_length=20)
    progress: int = Field(default=0, ge=0, le=100)
    exam_scope: str = ""


class CourseCreate(CourseBase):
    pass


class CourseUpdate(BaseModel):
    semester_id: str | None = None
    name: str | None = Field(default=None, min_length=1, max_length=120)
    credit: float | None = Field(default=None, ge=0, le=30)
    exam_date: date | None = None
    exam_start_time: time | None = None
    exam_end_time: time | None = None
    exam_type: str | None = Field(default=None, max_length=30)
    target_score: int | None = Field(default=None, ge=0, le=100)
    mastery_level: int | None = Field(default=None, ge=1, le=5)
    difficulty: str | None = Field(default=None, max_length=20)
    progress: int | None = Field(default=None, ge=0, le=100)
    exam_scope: str | None = None


class CourseRead(CourseBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    created_at: datetime


class TaskBase(BaseModel):
    course_id: str | None = None
    period_id: str | None = None
    title: str = Field(min_length=1, max_length=180)
    planned_date: date
    estimated_minutes: int = Field(default=30, ge=0, le=1440)
    actual_minutes: int = Field(default=0, ge=0, le=1440)
    priority: str = Field(default="medium", max_length=20)
    status: str = Field(default="pending", max_length=20)
    source: str = Field(default="manual", max_length=20)
    notes: str = ""


class TaskCreate(TaskBase):
    pass


class TaskUpdate(BaseModel):
    course_id: str | None = None
    period_id: str | None = None
    title: str | None = Field(default=None, min_length=1, max_length=180)
    planned_date: date | None = None
    estimated_minutes: int | None = Field(default=None, ge=0, le=1440)
    actual_minutes: int | None = Field(default=None, ge=0, le=1440)
    priority: str | None = Field(default=None, max_length=20)
    status: str | None = Field(default=None, max_length=20)
    source: str | None = Field(default=None, max_length=20)
    notes: str | None = None


class TaskRead(TaskBase):
    model_config = ConfigDict(from_attributes=True)

    id: str
    user_id: str
    created_at: datetime


class StudyLogWrite(BaseModel):
    actual_minutes: int = Field(ge=0, le=1440)
    content: str = Field(max_length=4000)
    reflection: str = Field(max_length=4000)


class StudyLogRead(StudyLogWrite):
    model_config = ConfigDict(from_attributes=True)

    study_date: date


class GradeWrite(BaseModel):
    period_id: str | None = None
    course_name: Annotated[
        str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)
    ]
    credit: float = Field(ge=0, le=30)
    regular_score: float | None = Field(default=None, ge=0, le=100)
    final_score: float | None = Field(default=None, ge=0, le=100)
    total_score: float = Field(ge=0, le=100)
    grade_point: float | None = Field(default=None, ge=0, le=5)


class GradeRead(GradeWrite):
    model_config = ConfigDict(from_attributes=True)

    id: str


class MaterialRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    semester_id: str | None
    user_id: str
    course_id: str | None
    original_name: str
    extension: str
    content_type: str
    size_bytes: int
    status: str
    error_message: str
    created_at: datetime
    processed_at: datetime | None


class MaterialUpdate(BaseModel):
    semester_id: str | None


class NoteRead(BaseModel):
    id: str
    material_id: str
    title: str
    summary: str
    content: dict[str, Any]
    generator: str
    created_at: datetime
