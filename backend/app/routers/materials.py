import json
import re
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, File, Form, HTTPException, UploadFile, status
from sqlalchemy import select, update

from app.core.config import settings
from app.dependencies import CurrentUser, DbSession
from app.models import Course, Material
from app.routers.academic import validate_semester
from app.schemas import MaterialRead, MaterialUpdate, NoteRead
from app.services.material_parser import SUPPORTED_EXTENSIONS
from app.services.material_processor import process_material

router = APIRouter(prefix="/materials", tags=["materials"])


def owned_material(material_id: str, db: DbSession, user_id: str) -> Material:
    material = db.scalar(
        select(Material).where(Material.id == material_id, Material.user_id == user_id)
    )
    if not material:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料不存在")
    return material


def safe_filename(filename: str) -> str:
    basename = Path(filename).name
    stem = re.sub(r"[^\w\-. ]+", "_", Path(basename).stem, flags=re.UNICODE).strip(" ._")
    return f"{stem[:100] or 'material'}{Path(basename).suffix.lower()}"


@router.get("", response_model=list[MaterialRead])
def list_materials(
    db: DbSession, current_user: CurrentUser, semester_id: str | None = None
) -> list[Material]:
    validate_semester(semester_id, db, current_user.id)
    return list(
        db.scalars(
            select(Material)
            .where(Material.user_id == current_user.id, Material.semester_id == semester_id)
            .order_by(Material.created_at.desc())
        ).all()
    )


@router.post("", response_model=MaterialRead, status_code=status.HTTP_201_CREATED)
async def upload_material(
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: CurrentUser,
    file: UploadFile = File(...),
    course_id: str | None = Form(default=None),
    semester_id: str | None = Form(default=None),
) -> Material:
    original_name = file.filename or "material"
    extension = Path(original_name).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        supported = "、".join(sorted(SUPPORTED_EXTENSIONS))
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            detail=f"暂不支持该文件类型，可上传：{supported}",
        )
    validate_semester(semester_id, db, current_user.id)
    if course_id:
        course = db.scalar(
            select(Course).where(Course.id == course_id, Course.user_id == current_user.id)
        )
        if not course or course.semester_id != semester_id:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="课程不在当前学期")

    material = Material(
        user_id=current_user.id,
        semester_id=semester_id,
        course_id=course_id,
        original_name=original_name[:255],
        stored_path="pending",
        extension=extension,
        content_type=file.content_type or "application/octet-stream",
        status="uploading",
    )
    db.add(material)
    db.flush()

    storage_directory = Path(settings.storage_root).resolve() / current_user.id
    storage_directory.mkdir(parents=True, exist_ok=True)
    destination = storage_directory / f"{material.id}-{safe_filename(original_name)}"
    total_size = 0
    try:
        with destination.open("wb") as output:
            while chunk := await file.read(1024 * 1024):
                total_size += len(chunk)
                if total_size > settings.max_upload_bytes:
                    raise HTTPException(
                        status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                        detail=f"文件不能超过 {settings.max_upload_bytes // 1024 // 1024}MB",
                    )
                output.write(chunk)
    except Exception:
        if destination.exists():
            destination.unlink()
        db.rollback()
        raise
    finally:
        await file.close()

    material.stored_path = str(destination)
    material.size_bytes = total_size
    material.status = "queued"
    db.commit()
    db.refresh(material)
    background_tasks.add_task(process_material, material.id)
    return material


@router.get("/{material_id}", response_model=MaterialRead)
def get_material(
    material_id: str,
    db: DbSession,
    current_user: CurrentUser,
) -> Material:
    return owned_material(material_id, db, current_user.id)


@router.patch("/{material_id}", response_model=MaterialRead)
def move_material(
    material_id: str, payload: MaterialUpdate, db: DbSession, current_user: CurrentUser
) -> Material:
    material = owned_material(material_id, db, current_user.id)
    validate_semester(payload.semester_id, db, current_user.id)
    if material.course and material.course.semester_id != payload.semester_id:
        material.course_id = None
    material.semester_id = payload.semester_id
    db.commit()
    db.refresh(material)
    return material


@router.post("/{material_id}/process", response_model=MaterialRead)
def reprocess_material(
    material_id: str,
    background_tasks: BackgroundTasks,
    db: DbSession,
    current_user: CurrentUser,
) -> Material:
    material = owned_material(material_id, db, current_user.id)
    changed = db.execute(
        update(Material)
        .where(Material.id == material.id, Material.status.in_(("completed", "failed")))
        .values(status="queued", error_message="")
    )
    if not changed.rowcount:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="资料正在处理，请稍候")
    db.commit()
    db.refresh(material)
    background_tasks.add_task(process_material, material.id)
    return material


@router.delete("/{material_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_material(material_id: str, db: DbSession, current_user: CurrentUser) -> None:
    # Lock the material before deleting its dependent note.
    changed = db.execute(
        update(Material)
        .where(Material.id == material_id, Material.user_id == current_user.id)
        .values(status="deleting")
    )
    if not changed.rowcount:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="资料不存在")
    material = owned_material(material_id, db, current_user.id)
    root = Path(settings.storage_root).resolve()
    directory = root / current_user.id
    path = Path(material.stored_path)
    if (
        directory.resolve() != directory
        or path.parent.resolve() != directory
        or not path.name.startswith(f"{material.id}-")
    ):
        raise HTTPException(status_code=500, detail="资料存储路径无效，删除未完成")

    db.delete(material)
    db.flush()
    try:
        path.unlink(missing_ok=True)
    except OSError as error:
        db.rollback()
        raise HTTPException(status_code=500, detail="无法清理原文件，请重试") from error
    db.commit()


@router.get("/{material_id}/note", response_model=NoteRead)
def get_material_note(
    material_id: str,
    db: DbSession,
    current_user: CurrentUser,
) -> NoteRead:
    material = owned_material(material_id, db, current_user.id)
    if not material.note:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="笔记尚未生成完成",
        )
    note = material.note
    content = json.loads(note.content_json)
    content.pop("generator_notice", None)
    return NoteRead(
        id=note.id,
        material_id=note.material_id,
        title=note.title,
        summary=note.summary,
        content=content,
        generator=note.generator,
        created_at=note.created_at,
    )
