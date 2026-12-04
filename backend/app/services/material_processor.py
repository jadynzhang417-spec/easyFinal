import json
from datetime import datetime, timezone
from pathlib import Path

from sqlalchemy import update

from app.database import SessionLocal
from app.models import Material, Note
from app.services.material_parser import extract_text
from app.services.note_generator import build_structured_note


def process_material(material_id: str) -> None:
    with SessionLocal() as db:
        claimed = db.execute(
            update(Material)
            .where(Material.id == material_id, Material.status == "queued")
            .values(status="processing", error_message="")
        )
        if not claimed.rowcount:
            return
        material = db.get_one(Material, material_id)
        path, extension, original_name = (
            Path(material.stored_path),
            material.extension,
            material.original_name,
        )
        db.commit()

    processing = update(Material).where(
        Material.id == material_id, Material.status == "processing"
    )
    try:
        text = extract_text(path, extension)
        note_data = build_structured_note(text, original_name)
    except Exception as error:
        with SessionLocal.begin() as db:
            db.execute(
                processing.values(
                    status="failed",
                    error_message=str(error)[:1000],
                    processed_at=datetime.now(timezone.utc),
                )
            )
        return

    with SessionLocal.begin() as db:
        finished = db.execute(
            processing.values(
                status="completed", extracted_text=text, processed_at=datetime.now(timezone.utc)
            )
        )
        if not finished.rowcount:
            return
        material = db.get_one(Material, material_id)
        note = material.note
        if note is None:
            note = Note(user_id=material.user_id, material_id=material.id)
            db.add(note)
        note.title = note_data["title"]
        note.summary = note_data["summary"]
        note.content_json = json.dumps(note_data, ensure_ascii=False)
