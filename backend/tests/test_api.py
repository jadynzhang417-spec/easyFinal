from pathlib import Path
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select

from app.core.config import settings
from app.database import SessionLocal, initialize_database
from app.main import app
from app.models import Material, Note
from app.services import material_processor


def test_health() -> None:
    with TestClient(app) as client:
        response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_course_exam_time_can_be_added_edited_and_cleared() -> None:
    with TestClient(app) as client:
        register_test_user(client)
        fields = {"name": "高等数学", "exam_date": "2026-12-05"}
        ranged = {**fields, "exam_start_time": "09:00", "exam_end_time": "11:00"}
        assert client.post("/api/courses", json={**ranged, "exam_date": None}).status_code == 422
        assert client.post("/api/courses", json={**ranged, "exam_end_time": None}).status_code == 422
        created = client.post("/api/courses", json=ranged)
        assert created.status_code == 201
        course = created.json()
        assert course["exam_start_time"] == "09:00:00"
        assert course["exam_end_time"] == "11:00:00"
        url = f"/api/courses/{course['id']}"
        assert client.patch(url, json={"exam_end_time": "08:00"}).status_code == 422
        assert client.get(url).json() == course
        updated = client.patch(url, json={"exam_end_time": "11:30"})
        assert updated.status_code == 200
        assert client.get("/api/courses").json()[0]["exam_end_time"] == "11:30:00"
        cleared = client.patch(url, json={"exam_date": None})
        assert cleared.status_code == 200
        assert cleared.json()["exam_start_time"] is None
        assert cleared.json()["exam_end_time"] is None
        date_only = client.patch(url, json={"exam_date": "2026-12-06"})
        assert date_only.status_code == 200
        assert date_only.json()["exam_start_time"] is None


def test_courses_are_ordered_by_exam_date_then_start_time() -> None:
    with TestClient(app) as client:
        register_test_user(client)
        exams = [
            {"name": "日期待定"},
            {"name": "隔天", "exam_date": "2027-01-12"},
            {"name": "同日时间待定", "exam_date": "2027-01-11"},
            {
                "name": "上午第二场", "exam_date": "2027-01-11",
                "exam_start_time": "10:20", "exam_end_time": "12:20",
            },
            {
                "name": "上午第一场", "exam_date": "2027-01-11",
                "exam_start_time": "08:00", "exam_end_time": "10:00",
            },
        ]
        for exam in exams:
            assert client.post("/api/courses", json=exam).status_code == 201
        response = client.get("/api/courses")
        assert response.status_code == 200
        assert [course["name"] for course in response.json()] == [
            "上午第一场", "上午第二场", "同日时间待定", "隔天", "日期待定",
        ]


def test_deleting_a_course_keeps_its_tasks_and_materials(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "storage_root", str(tmp_path))
    with TestClient(app) as client, TestClient(app) as other_client:
        register_test_user(client)
        register_test_user(other_client)
        course_response = client.post("/api/courses", json={"name": "待删除课程"})
        course_id = course_response.json()["id"]
        course_url = f"/api/courses/{course_id}"
        task = client.post(
            "/api/tasks",
            json={"course_id": course_id, "title": "保留待办", "planned_date": "2026-11-29"},
        )
        assert task.status_code == 201
        material = client.post(
            "/api/materials",
            data={"course_id": course_id},
            files={"file": ("notes.txt", b"These existing lecture notes stay.", "text/plain")},
        )
        assert material.status_code == 201
        material_url = f"/api/materials/{material.json()['id']}"

        assert other_client.delete(course_url).status_code == 404
        assert client.delete(course_url).status_code == 204
        assert client.get(course_url).status_code == 404
        assert client.get("/api/courses").json() == []
        assert client.get("/api/tasks").json() == [{**task.json(), "course_id": None}]
        assert client.get(material_url).json()["course_id"] is None
        assert client.get(f"{material_url}/note").json()["title"] == "notes"


def test_auth_course_and_task_flow() -> None:
    with TestClient(app) as client:
        email = "student@example.com"
        register = client.post(
            "/api/auth/register",
            json={"username": "测试同学", "email": email, "password": "password123"},
        )
        if register.status_code == 409:
            login = client.post(
                "/api/auth/login",
                json={"email": email, "password": "password123"},
            )
            assert login.status_code == 200
        else:
            assert register.status_code == 201

        course = client.post(
            "/api/courses",
            json={
                "name": "高等数学",
                "credit": 4,
                "exam_date": "2026-12-05",
                "target_score": 90,
            },
        )
        assert course.status_code == 201
        course_id = course.json()["id"]

        task = client.post(
            "/api/tasks",
            json={
                "course_id": course_id,
                "title": "复习极限与连续",
                "planned_date": "2026-11-27",
                "estimated_minutes": 45,
            },
        )
        assert task.status_code == 201
        assert task.json()["course_id"] == course_id
        filtered = client.get("/api/tasks", params={"course_id": course_id})
        assert [item["id"] for item in filtered.json()] == [task.json()["id"]]


def register_test_user(client: TestClient) -> None:
    response = client.post(
        "/api/auth/register",
        json={
            "username": "规划测试同学",
            "email": f"student-{uuid4()}@example.com",
            "password": "password123",
        },
    )
    assert response.status_code == 201


def test_manual_plan_updates_shared_daily_tasks() -> None:
    with TestClient(app) as client:
        register_test_user(client)
        course = client.post("/api/courses", json={"name": "线性代数", "credit": 3})
        assert course.status_code == 201
        task = client.post(
            "/api/tasks",
            json={
                "course_id": course.json()["id"],
                "title": "做完第一章练习",
                "planned_date": "2026-11-27",
                "estimated_minutes": 35,
                "notes": "第 1–8 题",
            },
        )
        assert task.status_code == 201
        data = task.json()
        assert data["source"] == "manual"
        assert data["notes"] == "第 1–8 题"
        assert client.get("/api/tasks", params={"planned_date": "2026-11-27"}).json() == [data]

        url = f"/api/tasks/{data['id']}"
        updated = client.patch(url, json={"planned_date": "2026-11-28", "estimated_minutes": 45})
        assert updated.status_code == 200
        assert client.get("/api/tasks", params={"planned_date": "2026-11-27"}).json() == []
        assert client.get("/api/tasks", params={"planned_date": "2026-11-28"}).json() == [
            updated.json()
        ]
        assert client.delete(url).status_code == 204
        assert client.get("/api/tasks").json() == []


def test_study_log_updates_are_private_and_separate_by_day() -> None:
    with TestClient(app) as client:
        register_test_user(client)
        url = "/api/study-logs/2026-11-27"
        assert client.get(url).json() is None
        record = {"actual_minutes": 45, "content": "复习矩阵", "reflection": "继续练习"}
        assert client.put(url, json=record).status_code == 200
        record["actual_minutes"] = 60
        assert client.put(url, json=record).status_code == 200
        assert client.get(url).json() == {"study_date": "2026-11-27", **record}
        assert client.get("/api/study-logs/2026-11-28").json() is None

        with TestClient(app) as other_client:
            register_test_user(other_client)
            assert other_client.get(url).json() is None


def test_text_material_generates_note_and_deletes_its_storage(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "storage_root", str(tmp_path))
    with TestClient(app) as client:
        register_test_user(client)
        upload = client.post(
            "/api/materials",
            files={
                "file": (
                    "线性代数重点.txt",
                    (
                        "行列式可以按行或按列展开，计算时要注意代数余子式的符号。\n"
                        "矩阵的秩等于其最高阶非零子式的阶数，是求解线性方程组的重要依据。\n"
                        "特征值与特征向量用于描述线性变换中的不变方向。"
                    ).encode(),
                    "text/plain",
                )
            },
        )
        assert upload.status_code == 201
        material_id = upload.json()["id"]

        material = client.get(f"/api/materials/{material_id}")
        assert material.status_code == 200
        assert material.json()["status"] == "completed"

        note = client.get(f"/api/materials/{material_id}/note")
        assert note.status_code == 200
        note_data = note.json()
        assert note_data["title"] == "线性代数重点"
        assert "行列式" in note_data["summary"]
        assert note_data["content"]["sections"]
        assert "generator_notice" not in note_data["content"]

        with SessionLocal() as db:
            stored = db.get_one(Material, material_id)
            raw_file = Path(stored.stored_path)
            assert raw_file.is_file()
            assert stored.extracted_text

        with TestClient(app) as other_client:
            register_test_user(other_client)
            assert other_client.delete(f"/api/materials/{material_id}").status_code == 404
        assert raw_file.is_file()

        assert client.delete(f"/api/materials/{material_id}").status_code == 204
        assert not raw_file.exists()
        assert client.get("/api/materials").json() == []
        assert client.get(f"/api/materials/{material_id}/note").status_code == 404
        with SessionLocal() as db:
            assert db.get(Material, material_id) is None
            assert db.scalar(select(Note).where(Note.material_id == material_id)) is None


def test_deleting_material_during_processing_prevents_note_from_returning(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "storage_root", str(tmp_path))
    with TestClient(app) as client:
        register_test_user(client)
        observed_ids: list[str] = []

        def delete_while_parsing(path: Path, _extension: str) -> str:
            text = path.read_text()
            material_id = path.name[:36]
            assert client.delete(f"/api/materials/{material_id}").status_code == 204
            observed_ids.append(material_id)
            return text

        monkeypatch.setattr(material_processor, "extract_text", delete_while_parsing)
        uploaded = client.post(
            "/api/materials",
            files={"file": ("review.txt", b"Some revision material.", "text/plain")},
        )
        assert uploaded.status_code == 201
        material_id = uploaded.json()["id"]
        assert observed_ids == [material_id]
        assert client.get("/api/materials").json() == []
        with SessionLocal() as db:
            assert db.scalar(select(Note).where(Note.material_id == material_id)) is None


def test_profile_and_grades_persist_for_current_user() -> None:
    with TestClient(app) as client, TestClient(app) as other_client:
        register_test_user(client)
        register_test_user(other_client)
        renamed = client.patch("/api/auth/me", json={"username": "  复习同学  "})
        assert renamed.status_code == 200
        assert client.get("/api/auth/me").json()["username"] == "复习同学"
        assert other_client.get("/api/auth/me").json()["username"] != "复习同学"

        grade = {"course_name": "线性代数", "credit": 3, "total_score": 93.5, "grade_point": 4.3}
        created = client.post("/api/grades", json=grade)
        assert created.status_code == 201
        grade_id = created.json()["id"]
        assert client.get("/api/grades").json()[0]["total_score"] == 93.5
        assert other_client.get("/api/grades").json() == []
        assert other_client.put(f"/api/grades/{grade_id}", json=grade).status_code == 404
        grade["total_score"] = 95
        assert client.put(f"/api/grades/{grade_id}", json=grade).status_code == 200
        assert client.get("/api/grades").json()[0]["total_score"] == 95
        grade_url = f"/api/grades/{grade_id}"
        assert other_client.delete(grade_url).status_code == 404
        assert client.get("/api/grades").json()[0]["id"] == grade_id
        assert client.delete(grade_url).status_code == 204
        assert client.get("/api/grades").json() == []
        assert client.delete(grade_url).status_code == 404
        assert client.post("/api/auth/logout").status_code == 204
        assert client.get("/api/auth/me").status_code == 401


def test_academic_periods_separate_tasks_and_grades_and_preserve_old_records() -> None:
    with TestClient(app) as client, TestClient(app) as other_client:
        register_test_user(client)
        register_test_user(other_client)
        assert client.get("/api/academic").json() == {"settings": None, "periods": []}

        settings_response = client.put(
            "/api/academic/settings", json={"entry_year": 2024, "program_years": 4}
        )
        assert settings_response.status_code == 200
        periods = settings_response.json()["periods"]
        assert len(periods) == 8
        assert all(period["is_final"] and period["name"] == "期末" for period in periods)
        final = next(
            period for period in periods if period["academic_year"] == 2025 and period["half"] == 2
        )
        custom = {"academic_year": 2025, "half": 2, "name": "期中考试"}
        created = client.post("/api/academic/periods", json=custom)
        assert created.status_code == 201
        midterm = created.json()
        assert not midterm["is_final"]
        assert client.post("/api/academic/periods", json=custom).status_code == 409
        assert other_client.post("/api/academic/periods", json=custom).status_code == 404

        task = {"title": "重做第三章错题", "planned_date": "2026-06-10"}
        grade = {"course_name": "线性代数", "credit": 3, "total_score": 90}
        for endpoint, fields in (("tasks", task), ("grades", grade)):
            url = f"/api/{endpoint}"
            old = client.post(url, json=fields)
            assert old.status_code == 201
            assert client.get(url, params={"period_id": "unfiled"}).json() == [old.json()]
            assert client.post(url, json={**fields, "period_id": final["id"]}).status_code == 201
            assert client.get(url, params={"period_id": midterm["id"]}).json() == []
            assert len(client.get(url, params={"period_id": final["id"]}).json()) == 1
            assert other_client.post(url, json={**fields, "period_id": final["id"]}).status_code == 404

            record = f"{url}/{old.json()['id']}"
            method = client.patch if endpoint == "tasks" else client.put
            moved = method(record, json={**fields, "period_id": midterm["id"]})
            assert moved.status_code == 200
            assert client.get(url, params={"period_id": "unfiled"}).json() == []
            assert client.get(url, params={"period_id": midterm["id"]}).json() == [moved.json()]

        updated = client.put(
            "/api/academic/settings", json={"entry_year": 2024, "program_years": 3}
        )
        assert updated.status_code == 200
        assert {period["id"] for period in updated.json()["periods"]} == {
            *(period["id"] for period in periods), midterm["id"]
        }
        assert other_client.get("/api/academic").json()["periods"] == []


def test_academic_migration_keeps_existing_rows_unfiled(tmp_path: Path) -> None:
    database = create_engine(f"sqlite:///{tmp_path / 'legacy.sqlite'}")
    fields = {
        "tasks": "period_id",
        "grades": "period_id",
        "courses": "semester_id",
        "materials": "semester_id",
    }
    with database.begin() as connection:
        for table in fields:
            connection.exec_driver_sql(f"CREATE TABLE {table} (id VARCHAR(36) PRIMARY KEY)")
            connection.exec_driver_sql(f"INSERT INTO {table} (id) VALUES ('previous')")

    initialize_database(database)
    initialize_database(database)

    with database.connect() as connection:
        for table, field in fields.items():
            row = connection.exec_driver_sql(f"SELECT id, {field} FROM {table}").one()
            assert tuple(row) == ("previous", None)
        old_schedule = connection.exec_driver_sql(
            "SELECT exam_start_time, exam_end_time FROM courses WHERE id = 'previous'"
        ).one()
        assert tuple(old_schedule) == (None, None)
    database.dispose()


def test_term_switch_keeps_courses_materials_and_exam_records_separate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(settings, "storage_root", str(tmp_path))
    with TestClient(app) as client, TestClient(app) as other_client:
        register_test_user(client)
        register_test_user(other_client)
        settings_response = client.put(
            "/api/academic/settings", json={"entry_year": 2024, "program_years": 4}
        )
        periods = settings_response.json()["periods"]
        first = next(item["id"] for item in periods if (item["academic_year"], item["half"]) == (
            2024, 1
        ))
        second = next(item["id"] for item in periods if (item["academic_year"], item["half"]) == (
            2025, 2
        ))
        custom = client.post(
            "/api/academic/periods",
            json={"academic_year": 2024, "half": 1, "name": "期中"},
        ).json()["id"]

        first_course = client.post(
            "/api/courses", json={"name": "第一学期课程", "semester_id": first}
        ).json()
        second_course = client.post(
            "/api/courses", json={"name": "另一学期课程", "semester_id": second}
        ).json()
        courses_url = "/api/courses"
        assert client.get(courses_url, params={"semester_id": first}).json() == [first_course]
        assert client.get(courses_url, params={"semester_id": second}).json() == [second_course]
        assert client.get(courses_url).json() == []
        assert other_client.get(courses_url, params={"semester_id": first}).status_code == 404

        materials_url = "/api/materials"
        material = client.post(
            materials_url,
            data={"semester_id": first, "course_id": first_course["id"]},
            files={"file": ("course.txt", b"Content belonging to the first term.", "text/plain")},
        )
        assert material.status_code == 201
        material_url = f"{materials_url}/{material.json()['id']}"
        assert len(client.get(materials_url, params={"semester_id": first}).json()) == 1
        assert client.get(materials_url, params={"semester_id": second}).json() == []
        assert client.get(materials_url).json() == []
        moved = client.patch(material_url, json={"semester_id": second})
        assert moved.status_code == 200
        assert moved.json()["course_id"] is None
        assert client.get(materials_url, params={"semester_id": first}).json() == []
        assert client.get(f"{material_url}/note").json()["title"] == "course"
        assert client.get(materials_url, params={"semester_id": second}).json() == [moved.json()]

        task = {
            "title": "大一要做的题目",
            "planned_date": "2025-01-10",
            "course_id": first_course["id"],
            "period_id": first,
        }
        assert client.post("/api/tasks", json={**task, "period_id": second}).status_code == 400
        assert client.post("/api/tasks", json={**task, "period_id": custom}).status_code == 201
        saved = client.post("/api/tasks", json=task)
        assert saved.status_code == 201
        assert client.get("/api/tasks", params={"period_id": first}).json() == [saved.json()]
        assert client.get("/api/tasks", params={"period_id": second}).json() == []
        assert client.get("/api/tasks").json() == []

        grade = {"course_name": "大一的成绩", "credit": 3, "total_score": 91, "period_id": first}
        created_grade = client.post("/api/grades", json=grade)
        assert created_grade.status_code == 201
        assert client.get("/api/grades", params={"period_id": first}).json() == [created_grade.json()]
        assert client.get("/api/grades", params={"period_id": second}).json() == []
        assert client.get("/api/grades").json() == []

        day_url = "/api/study-logs/2025-01-10"
        log = {"actual_minutes": 40, "content": "第一学期复盘", "reflection": "练习"}
        assert client.put(day_url, params={"period_id": first}, json=log).status_code == 200
        assert client.get(day_url, params={"period_id": second}).json() is None
        assert client.get(day_url, params={"period_id": custom}).json() is None
        assert client.get(day_url).json() is None
        assert other_client.get(day_url, params={"period_id": first}).status_code == 404
        other_log = {**log, "content": "第二学期复盘"}
        assert client.put(day_url, params={"period_id": second}, json=other_log).status_code == 200
        assert client.get(day_url, params={"period_id": first}).json()["content"] == log["content"]
        assert client.get(day_url, params={"period_id": second}).json()["content"] == other_log["content"]
