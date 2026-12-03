from datetime import UTC, datetime

from sqlalchemy import delete, func, select, text

from app.core.errors import AppError, forbidden, not_found
from app.models.instruments import (
    Category,
    Instrument,
    InstrumentQuestion,
    InstrumentRule,
    Question,
    QuestionImportBatch,
    QuestionImportRow,
    QuestionOption,
    QuestionSource,
    QuestionVersion,
    Subcategory,
    Unit,
)
from app.services.access import active_regions
from app.services.audit import record
from app.services.rules import evaluate, validate_metadata, validate_rules


def managed_cities(session, actor):
    valid = active_regions(session)
    ids = {
        g.region_id
        for g in actor.grants
        if g.role == "CITY_ADMIN"
        and "instruments.manage" in g.permissions
        and g.region_id in valid
        and valid[g.region_id].level == "CITY"
    }
    if not ids:
        forbidden()
    return ids


def require_city(session, actor, city_id):
    if city_id not in managed_cities(session, actor):
        not_found()


def owned(session, actor, model, resource_id, lock=False):
    query = select(model).where(
        model.id == resource_id, model.owner_city_id.in_(managed_cities(session, actor))
    )
    if lock:
        query = query.with_for_update()
    item = session.scalar(query)
    if not item:
        not_found()
    return item


def master_data(item):
    result = {key: getattr(item, key) for key in ("id", "owner_city_id", "code", "name", "active")}
    if isinstance(item, Subcategory):
        result["category_id"] = item.category_id
    return result


def related(session, model, resource_id, city_id):
    if resource_id is None:
        return None
    row = session.scalar(
        select(model).where(model.id == resource_id, model.owner_city_id == city_id)
    )
    if not row or not row.active:
        raise AppError(
            422, "INVALID_METADATA", "Kategori/subkategori/satuan tidak aktif atau berbeda kota."
        )
    return row


def new_version(session, actor, question, data):
    payload = data.model_dump() if hasattr(data, "model_dump") else dict(data)
    category = related(session, Category, payload["category_id"], question.owner_city_id)
    subcategory = related(
        session, Subcategory, payload.get("subcategory_id"), question.owner_city_id
    )
    unit = related(session, Unit, payload.get("unit_id"), question.owner_city_id)
    if subcategory and subcategory.category_id != category.id:
        raise AppError(
            422, "INVALID_METADATA", "Subkategori bukan bagian dari kategori yang dipilih."
        )
    try:
        validate_metadata(payload)
    except (ValueError, TypeError) as exc:
        raise AppError(422, "INVALID_METADATA", str(exc)) from None
    for key in ("owner_city_id", "code"):
        payload.pop(key, None)
    options = payload.pop("options", [])
    reviewed = payload.pop("reviewed", False)
    version = (
        session.scalar(
            select(func.max(QuestionVersion.version)).where(
                QuestionVersion.question_id == question.id
            )
        )
        or 0
    ) + 1
    row = QuestionVersion(
        **payload,
        question_id=question.id,
        owner_city_id=question.owner_city_id,
        version=version,
        reviewed=reviewed,
        reviewed_by=actor.user.id if reviewed else None,
        reviewed_at=datetime.now(UTC) if reviewed else None,
        created_by=actor.user.id,
        created_at=datetime.now(UTC),
        unit_snapshot={"id": str(unit.id), "code": unit.code, "name": unit.name} if unit else None,
    )
    session.add(row)
    session.flush()
    for order, option in enumerate(options):
        session.add(QuestionOption(question_version_id=row.id, sort_order=order, **option))
    session.flush()
    return row


def version_snapshot(session, version, question=None, options=None):
    question = question or session.get(Question, version.question_id)
    keys = (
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
    )
    return {
        **{key: getattr(version, key) for key in keys},
        "id": str(version.id),
        "question_id": str(question.id),
        "owner_city_id": str(version.owner_city_id),
        "code": question.code,
        "version": version.version,
        "category_id": str(version.category_id),
        "subcategory_id": str(version.subcategory_id) if version.subcategory_id else None,
        "unit_id": str(version.unit_id) if version.unit_id else None,
        "unit_snapshot": version.unit_snapshot,
        "reviewed_at": version.reviewed_at.isoformat() if version.reviewed_at else None,
        "options": options
        if options is not None
        else [
            {"code": o.code, "label": o.label}
            for o in session.scalars(
                select(QuestionOption)
                .where(QuestionOption.question_version_id == version.id)
                .order_by(QuestionOption.sort_order)
            )
        ],
    }


def question_data(session, question):
    latest = session.scalar(
        select(QuestionVersion)
        .where(QuestionVersion.question_id == question.id)
        .order_by(QuestionVersion.version.desc())
        .limit(1)
    )
    return {
        "id": question.id,
        "owner_city_id": question.owner_city_id,
        "code": question.code,
        "active": question.active,
        "latest_version": version_snapshot(session, latest, question) if latest else None,
    }


def option_map(session, version_ids):
    result = {}
    for option in session.scalars(
        select(QuestionOption)
        .where(QuestionOption.question_version_id.in_(version_ids))
        .order_by(QuestionOption.question_version_id, QuestionOption.sort_order)
    ):
        result.setdefault(option.question_version_id, []).append(
            {"code": option.code, "label": option.label}
        )
    return result


def question_list_data(session, questions):
    if not questions:
        return []
    latest = list(
        session.scalars(
            select(QuestionVersion)
            .where(QuestionVersion.question_id.in_([q.id for q in questions]))
            .order_by(QuestionVersion.question_id, QuestionVersion.version.desc())
            .distinct(QuestionVersion.question_id)
        )
    )
    by_question = {v.question_id: v for v in latest}
    options = option_map(session, [v.id for v in latest])
    return [
        {
            "id": q.id,
            "owner_city_id": q.owner_city_id,
            "code": q.code,
            "active": q.active,
            "latest_version": version_snapshot(
                session, by_question[q.id], q, options.get(by_question[q.id].id, [])
            )
            if q.id in by_question
            else None,
        }
        for q in questions
    ]


def question_detail(session, actor, question_id):
    question = owned(session, actor, Question, question_id)
    versions = list(
        session.scalars(
            select(QuestionVersion)
            .where(QuestionVersion.question_id == question.id)
            .order_by(QuestionVersion.version.desc())
        )
    )
    options = option_map(session, [v.id for v in versions])
    snapshots = [version_snapshot(session, v, question, options.get(v.id, [])) for v in versions]
    source = session.scalar(select(QuestionSource).where(QuestionSource.question_id == question.id))
    imports = []
    if source:
        imports = [
            {
                "filename": batch.filename,
                "file_hash": batch.file_hash,
                "row_number": row.row_number,
                "imported_at": batch.created_at,
            }
            for row, batch in session.execute(
                select(QuestionImportRow, QuestionImportBatch)
                .join(QuestionImportBatch, QuestionImportBatch.id == QuestionImportRow.batch_id)
                .where(QuestionImportRow.source_id == source.id)
            )
        ]
    return {
        "id": question.id,
        "owner_city_id": question.owner_city_id,
        "code": question.code,
        "active": question.active,
        "latest_version": snapshots[0] if snapshots else None,
        "versions": snapshots,
        "source": {
            "original": source.original_json,
            "row_identity": source.row_identity,
            "imports": imports,
        }
        if source
        else None,
    }


def draft(session, actor, instrument_id, row_version):
    item = owned(session, actor, Instrument, instrument_id, lock=True)
    if item.status != "DRAFT":
        raise AppError(
            409, "INSTRUMENT_IMMUTABLE", "Instrumen published tidak dapat diubah. Gunakan clone."
        )
    if item.row_version != row_version:
        raise AppError(
            409, "STALE_VERSION", "Instrumen telah berubah. Muat ulang sebelum menyimpan."
        )
    return item


def instrument_data(item):
    return {
        key: getattr(item, key)
        for key in (
            "id",
            "owner_city_id",
            "code",
            "version",
            "name",
            "status",
            "row_version",
            "published_at",
        )
    }


def instrument_content(session, item):
    rows = list(
        session.scalars(
            select(InstrumentQuestion)
            .where(InstrumentQuestion.instrument_id == item.id)
            .order_by(InstrumentQuestion.sort_order)
        )
    )
    rules = [
        {
            key: getattr(rule, key)
            for key in (
                "code",
                "rule_type",
                "expression",
                "severity",
                "message",
                "require_explanation",
            )
        }
        for rule in session.scalars(
            select(InstrumentRule)
            .where(InstrumentRule.instrument_id == item.id)
            .order_by(InstrumentRule.code)
        )
    ]
    return [
        {
            **row.question_snapshot,
            "id": str(row.id),
            "question_version_id": str(row.question_version_id),
            "category": row.category_snapshot,
            "subcategory": row.subcategory_snapshot,
            "sort_order": row.sort_order,
        }
        for row in rows
    ], rules


def instrument_detail(session, actor, resource_id):
    item = owned(session, actor, Instrument, resource_id)
    questions, rules = instrument_content(session, item)
    return {**instrument_data(item), "questions": questions, "rules": rules}


def set_questions(session, actor, resource_id, payload, request_id):
    item = draft(session, actor, resource_id, payload.row_version)
    ids = payload.question_version_ids
    if len(set(ids)) != len(ids):
        raise AppError(422, "DUPLICATE_QUESTION", "Versi pertanyaan duplikat.")
    planned, seen = [], set()
    for order, version_id in enumerate(ids):
        version = owned(session, actor, QuestionVersion, version_id)
        if version.owner_city_id != item.owner_city_id or version.question_id in seen:
            raise AppError(
                422, "INVALID_QUESTION", "Pertanyaan berbeda kota atau kode pertanyaan duplikat."
            )
        seen.add(version.question_id)
        category = related(session, Category, version.category_id, item.owner_city_id)
        subcategory = related(session, Subcategory, version.subcategory_id, item.owner_city_id)
        question = session.get(Question, version.question_id)
        if not question.active:
            raise AppError(422, "INVALID_QUESTION", "Pertanyaan tidak aktif.")
        snapshot = version_snapshot(session, version, question)
        planned.append(
            InstrumentQuestion(
                instrument_id=item.id,
                owner_city_id=item.owner_city_id,
                question_id=version.question_id,
                question_version_id=version.id,
                sort_order=order,
                category_snapshot={
                    "id": str(category.id),
                    "code": category.code,
                    "name": category.name,
                },
                subcategory_snapshot={
                    "id": str(subcategory.id),
                    "code": subcategory.code,
                    "name": subcategory.name,
                }
                if subcategory
                else None,
                question_snapshot=snapshot,
            )
        )
    old_questions, rules = instrument_content(session, item)
    issues = validate_rules([r.question_snapshot for r in planned], rules)
    if issues:
        raise AppError(
            422,
            "INVALID_RULES",
            "Susunan baru membuat referensi rule tidak valid. Ubah/hapus rule terlebih dahulu.",
            issues,
        )
    session.execute(delete(InstrumentQuestion).where(InstrumentQuestion.instrument_id == item.id))
    session.add_all(planned)
    item.row_version += 1
    old_references = [
        {key: q[key] for key in ("question_version_id", "category", "subcategory", "sort_order")}
        for q in old_questions
    ]
    new_references = [
        {
            "question_version_id": str(q.question_version_id),
            "category": q.category_snapshot,
            "subcategory": q.subcategory_snapshot,
            "sort_order": q.sort_order,
        }
        for q in planned
    ]
    record(
        session,
        actor.user.id,
        "instruments.questions",
        "instruments",
        item.id,
        request_id,
        before={"questions": old_references},
        after={"questions": new_references},
    )
    session.commit()
    return instrument_detail(session, actor, item.id)


def set_rules(session, actor, resource_id, payload, request_id):
    item = draft(session, actor, resource_id, payload.row_version)
    questions, previous_rules = instrument_content(session, item)
    rules = [r.model_dump() for r in payload.rules]
    issues = validate_rules(questions, rules)
    if issues:
        raise AppError(422, "INVALID_RULES", "Konfigurasi aturan tidak valid.", issues)
    session.execute(delete(InstrumentRule).where(InstrumentRule.instrument_id == item.id))
    session.add_all(InstrumentRule(instrument_id=item.id, **rule) for rule in rules)
    item.row_version += 1
    record(
        session,
        actor.user.id,
        "instruments.rules",
        "instruments",
        item.id,
        request_id,
        before={"rules": previous_rules},
        after={"rules": rules},
    )
    session.commit()
    return instrument_detail(session, actor, item.id)


def configuration_issues(session, item):
    questions, rules = instrument_content(session, item)
    issues = validate_rules(questions, rules)
    if not questions:
        issues.append({"message": "Instrumen harus memiliki minimal satu pertanyaan."})
    if item.status == "PUBLISHED":
        # Historical previews use the frozen schema, independent of mutable master activation.
        return issues
    active_questions = {
        str(q.id)
        for q in session.scalars(
            select(Question).where(
                Question.owner_city_id == item.owner_city_id, Question.active.is_(True)
            )
        )
    }
    active_master = {
        key: {
            str(row.id)
            for row in session.scalars(
                select(model).where(
                    model.owner_city_id == item.owner_city_id, model.active.is_(True)
                )
            )
        }
        for key, model in (
            ("category_id", Category),
            ("subcategory_id", Subcategory),
            ("unit_id", Unit),
        )
    }
    for snapshot in questions:
        if not snapshot["reviewed"]:
            issues.append(
                {
                    "question_code": snapshot["code"],
                    "message": "Kandidat belum ditinjau. Buat dan pilih versi yang telah ditinjau.",
                }
            )
        if snapshot["question_id"] not in active_questions:
            issues.append({"question_code": snapshot["code"], "message": "Pertanyaan tidak aktif."})
        try:
            validate_metadata(snapshot)
            if any(
                snapshot.get(key) and snapshot[key] not in ids for key, ids in active_master.items()
            ):
                raise ValueError("Kategori, subkategori, atau satuan tidak aktif/berbeda kota.")
        except (ValueError, AppError) as exc:
            issues.append(
                {
                    "question_code": snapshot["code"],
                    "message": exc.message if isinstance(exc, AppError) else str(exc),
                }
            )
    return issues


def validate_instrument(session, actor, resource_id, payload):
    item = owned(session, actor, Instrument, resource_id)
    questions, rules = instrument_content(session, item)
    return {
        "publish_errors": configuration_issues(session, item),
        **evaluate(questions, rules, payload.answers, payload.explanations),
    }


def publish(session, actor, resource_id, payload, request_id):
    item = draft(session, actor, resource_id, payload.row_version)
    issues = configuration_issues(session, item)
    if issues:
        raise AppError(422, "PUBLISH_INVALID", "Instrumen belum layak dipublikasikan.", issues)
    item.status, item.published_at, item.published_by = (
        "PUBLISHED",
        datetime.now(UTC),
        actor.user.id,
    )
    item.row_version += 1
    record(session, actor.user.id, "instruments.publish", "instruments", item.id, request_id)
    session.commit()
    return instrument_detail(session, actor, item.id)


def clone(session, actor, resource_id, payload, request_id):
    original = owned(session, actor, Instrument, resource_id, lock=True)
    session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": "pilar/instrument/" + original.code},
    )
    session.refresh(original)
    if original.row_version != payload.row_version:
        raise AppError(409, "STALE_VERSION", "Instrumen berubah. Muat ulang sebelum clone.")
    version = (
        session.scalar(select(func.max(Instrument.version)).where(Instrument.code == original.code))
        + 1
    )
    item = Instrument(
        owner_city_id=original.owner_city_id,
        code=original.code,
        version=version,
        name=original.name,
        created_by=actor.user.id,
    )
    session.add(item)
    session.flush()
    for old in session.scalars(
        select(InstrumentQuestion).where(InstrumentQuestion.instrument_id == original.id)
    ):
        session.add(
            InstrumentQuestion(
                instrument_id=item.id,
                **{
                    key: getattr(old, key)
                    for key in (
                        "owner_city_id",
                        "question_id",
                        "question_version_id",
                        "category_snapshot",
                        "subcategory_snapshot",
                        "question_snapshot",
                        "sort_order",
                    )
                },
            )
        )
    for old in session.scalars(
        select(InstrumentRule).where(InstrumentRule.instrument_id == original.id)
    ):
        session.add(
            InstrumentRule(
                instrument_id=item.id,
                **{
                    key: getattr(old, key)
                    for key in (
                        "code",
                        "rule_type",
                        "expression",
                        "severity",
                        "message",
                        "require_explanation",
                    )
                },
            )
        )
    record(
        session,
        actor.user.id,
        "instruments.clone",
        "instruments",
        item.id,
        request_id,
        after={"from_instrument_id": str(original.id), "version": version},
    )
    session.commit()
    return instrument_detail(session, actor, item.id)
