import base64
from copy import deepcopy
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from test_iam import iam as iam
from test_iam import user

from app.core.config import ROOT
from app.models.iam import Region
from app.models.instruments import Question, QuestionImportBatch, QuestionSource, QuestionVersion

pytestmark = pytest.mark.integration


@pytest.fixture
def bank(iam):
    _, headers = user(iam, "CITY_ADMIN", iam.city)
    category = iam.client.post(
        "/api/v1/categories",
        headers=headers,
        json={
            "owner_city_id": str(iam.city.id),
            "code": "CAT_" + uuid4().hex,
            "name": "Kategori uji",
        },
    )
    assert category.status_code == 201, category.json()
    return SimpleNamespace(
        iam=iam, headers=headers, category=category.json(), city=str(iam.city.id)
    )


def create_question(bank, code="A", kind="integer", **extra):
    payload = {
        "owner_city_id": bank.city,
        "category_id": bank.category["id"],
        "question_text": "Pertanyaan pengujian",
        "operational_definition": "Definisi pengujian yang ditinjau.",
        "answer_type": kind,
        "aggregation_type": "NONE",
        "reviewed": True,
        "code": code + uuid4().hex,
        **extra,
    }
    result = bank.iam.client.post("/api/v1/questions", headers=bank.headers, json=payload)
    assert result.status_code == 201, result.json()
    return result.json()


def create_instrument(bank, questions):
    result = bank.iam.client.post(
        "/api/v1/instruments",
        headers=bank.headers,
        json={"owner_city_id": bank.city, "code": "INS_" + uuid4().hex, "name": "Instrumen uji"},
    )
    assert result.status_code == 201, result.json()
    result = bank.iam.client.put(
        f"/api/v1/instruments/{result.json()['id']}/questions",
        headers=bank.headers,
        json={
            "row_version": 1,
            "question_version_ids": [q["latest_version"]["id"] for q in questions],
        },
    )
    assert result.status_code == 200, result.json()
    return result.json()


def test_city_scope_and_superadmin_does_not_automatically_manage_instruments(bank):
    iam = bank.iam
    _, system = user(iam)
    _, rt = user(iam, "RT_OPERATOR", iam.a[-1])
    assert iam.client.get("/api/v1/questions", headers=system).status_code == 403
    assert iam.client.get("/api/v1/questions", headers=rt).status_code == 403
    q = create_question(bank)
    with iam.sessions() as session:
        other = Region(level="CITY", code="OTHER", name="Kota uji lainnya")
        session.add(other)
        session.commit()
    _, outside = user(iam, "CITY_ADMIN", other)
    assert iam.client.get(f"/api/v1/questions/{q['id']}", headers=outside).status_code == 404
    assert (
        iam.client.post(
            "/api/v1/instruments",
            headers=outside,
            json={"owner_city_id": bank.city, "code": "NO", "name": "Tidak"},
        ).status_code
        == 404
    )


def test_question_versions_are_append_only_and_published_instrument_is_frozen(bank):
    q = create_question(bank, required=True, config={"min": 0})
    instrument = create_instrument(bank, [q])
    base = f"/api/v1/instruments/{instrument['id']}"
    published = bank.iam.client.post(
        base + "/publish", headers=bank.headers, json={"row_version": instrument["row_version"]}
    )
    assert published.status_code == 200, published.json()
    before = published.json()
    assert before["status"] == "PUBLISHED"
    assert (
        bank.iam.client.patch(
            base,
            headers=bank.headers,
            json={"name": "Tidak boleh", "row_version": before["row_version"]},
        ).status_code
        == 409
    )
    metadata = {
        key: value
        for key, value in q["latest_version"].items()
        if key
        in {
            "category_id",
            "subcategory_id",
            "unit_id",
            "question_text",
            "operational_definition",
            "instructions",
            "data_coordination",
            "source_page",
            "answer_type",
            "required",
            "allow_na",
            "config",
            "aggregation_type",
            "compatibility_key",
            "reviewed",
            "options",
        }
    }
    metadata["question_text"] = "Definisi versi berikutnya"
    next_version = bank.iam.client.post(
        f"/api/v1/questions/{q['id']}/versions", headers=bank.headers, json=metadata
    )
    assert next_version.status_code == 201, next_version.json()
    assert next_version.json()["latest_version"]["version"] == 2
    assert bank.iam.client.get(base, headers=bank.headers).json() == before
    assert (
        bank.iam.client.patch(
            f"/api/v1/categories/{bank.category['id']}",
            headers=bank.headers,
            json={"name": "Kategori diubah"},
        ).status_code
        == 200
    )
    assert bank.iam.client.get(base, headers=bank.headers).json() == before
    cloned = bank.iam.client.post(
        base + "/clone", headers=bank.headers, json={"row_version": before["row_version"]}
    )
    assert cloned.status_code == 201, cloned.json()
    assert cloned.json()["status"] == "DRAFT" and cloned.json()["version"] == 2
    assert (
        bank.iam.client.patch(
            f"/api/v1/instruments/{cloned.json()['id']}",
            headers=bank.headers,
            json={"name": "Clone dapat diedit", "row_version": 1},
        ).status_code
        == 200
    )


@pytest.mark.parametrize(
    "mutation", ["parent", "child", "rule", "question_version", "option_insert"]
)
def test_database_guards_published_metadata(bank, mutation):
    q = create_question(bank, kind="single_choice", options=[{"code": "Y", "label": "Ya"}])
    instrument = create_instrument(bank, [q])
    result = bank.iam.client.post(
        f"/api/v1/instruments/{instrument['id']}/publish",
        headers=bank.headers,
        json={"row_version": instrument["row_version"]},
    )
    assert result.status_code == 200, result.json()
    with bank.iam.sessions() as session:
        statements = {
            "parent": (
                "UPDATE instruments SET name='changed', row_version=row_version+1 WHERE id=:id",
                instrument["id"],
            ),
            "child": ("DELETE FROM instrument_questions WHERE instrument_id=:id", instrument["id"]),
            "rule": (
                "INSERT INTO instrument_rules(id,instrument_id,code,rule_type,expression,"
                "severity,message,require_explanation) "
                "VALUES(gen_random_uuid(),:id,'NEW','REQUIRED','{}','ERROR','x',false)",
                instrument["id"],
            ),
            "question_version": (
                "UPDATE question_versions SET question_text='changed' WHERE id=:id",
                q["latest_version"]["id"],
            ),
            "option_insert": (
                "INSERT INTO question_options(id,question_version_id,code,label,sort_order) "
                "VALUES(gen_random_uuid(),:id,'N','Tidak',1)",
                q["latest_version"]["id"],
            ),
        }
        sql, resource_id = statements[mutation]
        with pytest.raises(IntegrityError):
            session.execute(text(sql), {"id": resource_id})
        session.rollback()


def test_unreviewed_and_stale_versions_cannot_publish_or_overwrite(bank):
    q = create_question(bank, reviewed=False)
    instrument = create_instrument(bank, [q])
    base = f"/api/v1/instruments/{instrument['id']}"
    assert (
        bank.iam.client.post(
            base + "/publish", headers=bank.headers, json={"row_version": instrument["row_version"]}
        ).status_code
        == 422
    )
    assert (
        bank.iam.client.patch(
            base, headers=bank.headers, json={"name": "Stale", "row_version": 1}
        ).status_code
        == 409
    )


def test_rule_validation_preview_warnings_and_no_hardcoded_pju_rule(bank):
    a, b = create_question(bank, "TOTAL"), create_question(bank, "BROKEN")
    instrument = create_instrument(bank, [a, b])
    base = f"/api/v1/instruments/{instrument['id']}"
    assert instrument["rules"] == []
    rule = {
        "code": "CUSTOM_COMPARE",
        "rule_type": "COMPARE",
        "expression": {
            "left": {"question": b["code"]},
            "operator": "LTE",
            "right": {"question": a["code"]},
        },
        "severity": "WARNING",
        "message": "Verifikasi nilai.",
        "require_explanation": True,
    }
    saved = bank.iam.client.put(
        base + "/rules",
        headers=bank.headers,
        json={"row_version": instrument["row_version"], "rules": [rule]},
    )
    assert saved.status_code == 200, saved.json()
    answers = {
        a["code"]: {"state": "ANSWERED", "value": 0},
        b["code"]: {"state": "ANSWERED", "value": 1},
    }
    preview = bank.iam.client.post(
        base + "/validate", headers=bank.headers, json={"answers": answers}
    )
    assert preview.status_code == 200 and preview.json()["blocking"]
    assert not bank.iam.client.post(
        base + "/validate",
        headers=bank.headers,
        json={"answers": answers, "explanations": {"CUSTOM_COMPARE": "Telah ditinjau"}},
    ).json()["blocking"]
    invalid = deepcopy(rule)
    invalid["expression"]["left"] = {"question": "UNKNOWN"}
    assert (
        bank.iam.client.put(
            base + "/rules",
            headers=bank.headers,
            json={"row_version": saved.json()["row_version"], "rules": [invalid]},
        ).status_code
        == 422
    )
    invalid["expression"] = {"python": "__import__('os')"}
    assert (
        bank.iam.client.put(
            base + "/rules",
            headers=bank.headers,
            json={"row_version": saved.json()["row_version"], "rules": [invalid]},
        ).status_code
        == 422
    )


@pytest.mark.parametrize("filename", ["questions.json", "Data_Entri_RT.xlsx"])
def test_source_import_60_unique_drafts_idempotent_original_preserved(bank, filename):
    raw = (ROOT / "seed" / filename).read_bytes()
    payload = {
        "owner_city_id": bank.city,
        "filename": filename,
        "file_base64": base64.b64encode(raw).decode(),
    }
    preview = bank.iam.client.post(
        "/api/v1/imports/questions/preview", headers=bank.headers, json=payload
    )
    assert preview.status_code == 200 and preview.json()["create_count"] == 60
    with bank.iam.sessions() as session:
        assert session.scalar(select(func.count()).select_from(Question)) == 0
    payload["file_hash"] = preview.json()["file_hash"]
    committed = bank.iam.client.post(
        "/api/v1/imports/questions/commit", headers=bank.headers, json=payload
    )
    assert committed.status_code == 200, committed.json()
    repeated = bank.iam.client.post(
        "/api/v1/imports/questions/commit", headers=bank.headers, json=payload
    )
    assert repeated.status_code == 200 and repeated.json()["create_count"] == 0
    with bank.iam.sessions() as session:
        assert session.scalar(select(func.count()).select_from(Question)) == 60
        assert (
            session.scalar(
                select(func.count())
                .select_from(QuestionVersion)
                .where(QuestionVersion.reviewed.is_(False))
            )
            == 60
        )
        assert session.scalar(select(func.count()).select_from(QuestionImportBatch)) == 1
        original = session.scalar(
            select(QuestionSource.original_json)
            .where(QuestionSource.original_json["category"].astext == "Ekonomi")
            .limit(1)
        )
        assert original["source_number"] > 0 and "operational_definition" in original


def test_import_workbook_and_json_cross_format_dedup_atomic_errors(bank):
    import json

    for filename in ["questions.json", "Data_Entri_RT.xlsx"]:
        payload = {
            "owner_city_id": bank.city,
            "filename": filename,
            "file_base64": base64.b64encode((ROOT / "seed" / filename).read_bytes()).decode(),
        }
        preview = bank.iam.client.post(
            "/api/v1/imports/questions/preview", headers=bank.headers, json=payload
        ).json()
        response = bank.iam.client.post(
            "/api/v1/imports/questions/commit",
            headers=bank.headers,
            json={**payload, "file_hash": preview["file_hash"]},
        )
        assert response.status_code == 200, response.json()
    with bank.iam.sessions() as session:
        assert session.scalar(select(func.count()).select_from(Question)) == 60
    rows = json.loads((ROOT / "seed/questions.json").read_text())[:2]
    rows[0]["category"] = "Kategori baru"
    rows[1]["source_number"] = 0
    payload = {
        "owner_city_id": bank.city,
        "filename": "invalid.json",
        "file_base64": base64.b64encode(json.dumps(rows).encode()).decode(),
    }
    preview = bank.iam.client.post(
        "/api/v1/imports/questions/preview", headers=bank.headers, json=payload
    ).json()
    assert preview["errors"]
    result = bank.iam.client.post(
        "/api/v1/imports/questions/commit",
        headers=bank.headers,
        json={**payload, "file_hash": preview["file_hash"]},
    )
    assert result.status_code == 422
    with bank.iam.sessions() as session:
        assert session.scalar(select(func.count()).select_from(Question)) == 60


def test_database_rejects_cross_city_question_reference(bank):
    q = create_question(bank)
    with bank.iam.sessions() as session:
        other = Region(level="CITY", code="OTHER", name="Kota lain")
        session.add(other)
        session.flush()
        with pytest.raises(IntegrityError):
            session.execute(
                text("UPDATE question_versions SET owner_city_id=:other WHERE id=:id"),
                {"other": other.id, "id": q["latest_version"]["id"]},
            )
        session.rollback()


def test_question_listing_uses_bounded_queries(bank):
    from sqlalchemy import event

    for _ in range(6):
        create_question(bank)
    counts = []
    with bank.iam.sessions() as session:
        connection = session.get_bind()

        def count(_connection, _cursor, statement, _parameters, _context, _executemany):
            if statement.lstrip().upper().startswith("SELECT"):
                counts.append(statement)

        event.listen(connection, "before_cursor_execute", count)
        try:
            response = bank.iam.client.get("/api/v1/questions?page_size=100", headers=bank.headers)
            assert response.status_code == 200
            assert len(response.json()["items"]) == 6
            assert len(counts) <= 14
        finally:
            event.remove(connection, "before_cursor_execute", count)


def test_published_preview_uses_snapshot_when_bank_and_master_inactive(bank):
    q = create_question(bank)
    instrument = create_instrument(bank, [q])
    base = f"/api/v1/instruments/{instrument['id']}"
    response = bank.iam.client.post(
        base + "/publish", headers=bank.headers, json={"row_version": instrument["row_version"]}
    )
    assert response.status_code == 200
    before = response.json()
    assert (
        bank.iam.client.patch(
            f"/api/v1/categories/{bank.category['id']}",
            headers=bank.headers,
            json={"active": False},
        ).status_code
        == 200
    )
    assert (
        bank.iam.client.patch(
            f"/api/v1/questions/{q['id']}", headers=bank.headers, json={"active": False}
        ).status_code
        == 200
    )
    assert bank.iam.client.get(base, headers=bank.headers).json() == before
    assert (
        bank.iam.client.post(base + "/validate", headers=bank.headers, json={}).json()[
            "publish_errors"
        ]
        == []
    )


@pytest.mark.parametrize("operation", ["publish", "clone"])
def test_concurrent_instrument_transitions(postgres_url, postgres_database, settings, operation):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Barrier

    from fastapi.testclient import TestClient
    from pydantic import SecretStr

    from app.main import create_app
    from app.models.iam import AuditLog, Role, User, UserAssignment
    from app.services.auth import access_token, create_session

    configuration = settings.model_copy(update={"database_url": SecretStr(postgres_url)})
    with postgres_database.sessions() as session:
        city = Region(level="CITY", code="CONCURRENT_" + uuid4().hex, name="Kota concurrency uji")
        person = User(email=f"instrument-{uuid4().hex}@gmail.com", display_name="Pengelola uji")
        session.add_all([city, person])
        session.flush()
        role = session.scalar(select(Role).where(Role.code == "CITY_ADMIN"))
        session.add(UserAssignment(user_id=person.id, role_id=role.id, region_id=city.id))
        _, _, refresh = create_session(session, person.id, configuration)
        session.commit()
        headers = {"Authorization": "Bearer " + access_token(configuration, refresh)}
    with TestClient(create_app(configuration)) as client:
        category = client.post(
            "/api/v1/categories",
            headers=headers,
            json={
                "owner_city_id": str(city.id),
                "code": "CON_CAT_" + uuid4().hex,
                "name": "Kategori uji",
            },
        ).json()
        q = client.post(
            "/api/v1/questions",
            headers=headers,
            json={
                "owner_city_id": str(city.id),
                "category_id": category["id"],
                "question_text": "Uji konkurensi",
                "operational_definition": "Definisi uji",
                "answer_type": "integer",
                "reviewed": True,
            },
        ).json()
        instrument = client.post(
            "/api/v1/instruments",
            headers=headers,
            json={
                "owner_city_id": str(city.id),
                "code": "CON_INS_" + uuid4().hex,
                "name": "Instrumen concurrency",
            },
        ).json()
        response = client.put(
            f"/api/v1/instruments/{instrument['id']}/questions",
            headers=headers,
            json={"row_version": 1, "question_version_ids": [q["latest_version"]["id"]]},
        )
        assert response.status_code == 200, response.json()
        instrument = response.json()
    barrier = Barrier(2)

    applications = [create_app(configuration) for _ in range(2)]

    def transition(application):
        with TestClient(application) as client:
            barrier.wait(timeout=10)
            response = client.post(
                f"/api/v1/instruments/{instrument['id']}/{operation}",
                headers=headers,
                json={"row_version": instrument["row_version"]},
            )
            return response.status_code, response.json()

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(transition, application) for application in applications]
        results = [f.result(timeout=20) for f in futures]
    if operation == "clone":
        assert [code for code, _ in results] == [201, 201]
        assert sorted(body["version"] for _, body in results) == [2, 3]
    else:
        assert sorted(code for code, _ in results) == [200, 409]
        with postgres_database.sessions() as session:
            assert (
                session.scalar(
                    select(func.count())
                    .select_from(AuditLog)
                    .where(
                        AuditLog.action == "instruments.publish",
                        AuditLog.entity_id == instrument["id"],
                    )
                )
                == 1
            )
