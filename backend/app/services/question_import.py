import base64
import binascii
import hashlib
import json
import zipfile
from datetime import UTC, datetime
from io import BytesIO
from pathlib import PurePath
from uuid import uuid4
from xml.etree.ElementTree import ParseError

from openpyxl import load_workbook
from sqlalchemy import select, text

from app.core.errors import AppError
from app.models.instruments import (
    Category,
    Question,
    QuestionImportBatch,
    QuestionImportRow,
    QuestionSource,
    Subcategory,
)
from app.services.audit import record
from app.services.instruments import new_version, require_city

FIELDS = (
    "category",
    "source_number",
    "subcategory",
    "question_text",
    "operational_definition",
    "data_coordination",
    "source_page",
)
HEADERS = (
    "Kategori",
    "No.",
    "Subkategori",
    "Pertanyaan",
    "Definisi Operasional",
    "Koordinasi Data",
    "Halaman Sumber",
)


def source_rows(filename, encoded):
    try:
        raw = base64.b64decode(encoded, validate=True)
        if len(raw) > 2 * 1024 * 1024:
            raise ValueError("File maksimal 2 MB.")
        suffix = PurePath(filename).suffix.lower()
        if suffix == ".json":
            data = json.loads(raw.decode("utf-8-sig"))
            if not isinstance(data, list):
                raise ValueError("JSON sumber harus berupa daftar baris.")
            rows = [(index, row) for index, row in enumerate(data, 1)]
        elif suffix == ".xlsx":
            with zipfile.ZipFile(BytesIO(raw)) as archive:
                entries = archive.infolist()
                if len(entries) > 2000 or sum(f.file_size for f in entries) > 20 * 1024 * 1024:
                    raise ValueError("Workbook terlalu besar setelah diekstrak.")
            book = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
            try:
                sheet = book["Semua Pertanyaan"]
                iterator = sheet.iter_rows(values_only=True)
                if tuple(next(iterator)) != HEADERS:
                    raise ValueError("Tujuh kolom sumber tidak sesuai template.")
                rows = []
                for number, values in enumerate(iterator, 2):
                    if number > 5001:
                        raise ValueError("Maksimal 5.000 baris sumber.")
                    if all(v is None for v in values):
                        continue
                    rows.append((number, dict(zip(FIELDS, values, strict=True))))
            finally:
                book.close()
        else:
            raise ValueError("Gunakan workbook .xlsx atau ekstraksi .json sumber.")
        if not rows or len(rows) > 5000:
            raise ValueError("Jumlah baris sumber harus 1–5.000.")
        return hashlib.sha256(raw).hexdigest(), rows
    except (
        ValueError,
        binascii.Error,
        UnicodeError,
        zipfile.BadZipFile,
        KeyError,
        StopIteration,
        OSError,
        ParseError,
    ) as exc:
        raise AppError(422, "INVALID_SOURCE", str(exc) or "File sumber tidak valid.") from None


def validate_source(row):
    if not isinstance(row, dict) or set(row) != set(FIELDS):
        raise ValueError("Setiap baris harus memiliki tepat tujuh atribut sumber.")
    for field in (
        "category",
        "subcategory",
        "question_text",
        "operational_definition",
        "data_coordination",
    ):
        if (
            not isinstance(row[field], str)
            or not row[field].strip()
            or len(row[field]) > 20000
            or row[field].startswith("=")
        ):
            raise ValueError("Teks sumber kosong, terlalu panjang, atau berupa formula.")
    if len(row["category"]) > 200 or len(row["subcategory"]) > 200:
        raise ValueError("Kategori/subkategori maksimal 200 karakter.")
    for field in ("source_number", "source_page"):
        if type(row[field]) is not int or not 1 <= row[field] <= 100000:
            raise ValueError("Nomor sumber/halaman harus integer positif.")


def preview(session, actor, payload):
    require_city(session, actor, payload.owner_city_id)
    file_hash, rows = source_rows(payload.filename, payload.file_base64)
    sources = {
        s.row_identity: s
        for s in session.scalars(
            select(QuestionSource).where(QuestionSource.owner_city_id == payload.owner_city_id)
        )
    }
    categories = {}
    for category in session.scalars(
        select(Category).where(Category.owner_city_id == payload.owner_city_id)
    ):
        categories.setdefault(category.name, []).append(category)
    subcategories = {}
    for subcategory in session.scalars(
        select(Subcategory).where(Subcategory.owner_city_id == payload.owner_city_id)
    ):
        subcategories.setdefault((subcategory.category_id, subcategory.name), []).append(
            subcategory
        )
    errors, output, seen, plans = [], [], set(), []
    for number, row in rows:
        try:
            validate_source(row)
            identity = hashlib.sha256(
                json.dumps([row["category"], row["source_number"]], ensure_ascii=False).encode()
            ).hexdigest()
            if identity in seen:
                raise ValueError("Identitas kategori/nomor sumber duplikat dalam file.")
            seen.add(identity)
            existing = sources.get(identity)
            if not existing and row["category"] in categories:
                matches = categories[row["category"]]
                if len(matches) != 1 or not matches[0].active:
                    raise ValueError("Kategori sumber tidak aktif/ambigu; review master dahulu.")
                matches = subcategories.get((matches[0].id, row["subcategory"]), [])
                if matches and (len(matches) != 1 or not matches[0].active):
                    raise ValueError("Subkategori sumber tidak aktif/ambigu; review master dahulu.")
            if existing and existing.original_json != row:
                raise ValueError(
                    "Isi sumber berbeda untuk identitas yang sama; review versi bank dahulu."
                )
            warnings = ["Kandidat integer/SUM belum disahkan; review tipe, definisi dan agregasi."]
            if any(
                term in row["operational_definition"].lower()
                for term in ("bandung", "2026", "buruan sae", "budp")
            ):
                warnings.append(
                    "Definisi menyebut wilayah/program/tanggal sumber; tidak diubah otomatis."
                )
            output.append(
                {
                    "row": number,
                    "category": row["category"],
                    "source_number": row["source_number"],
                    "question_text": row["question_text"],
                    "action": "unchanged" if existing else "create_draft",
                    "warnings": warnings,
                }
            )
            plans.append((number, identity, row, existing))
        except (ValueError, TypeError) as exc:
            errors.append({"row": number, "message": str(exc)})
    batch = session.scalar(
        select(QuestionImportBatch.id).where(
            QuestionImportBatch.owner_city_id == payload.owner_city_id,
            QuestionImportBatch.file_hash == file_hash,
        )
    )
    return {
        "file_hash": file_hash,
        "rows": output,
        "errors": errors,
        "already_imported": bool(batch),
        "create_count": sum(p[3] is None for p in plans),
        "unchanged_count": sum(p[3] is not None for p in plans),
    }, plans


def commit(session, actor, payload, request_id):
    require_city(session, actor, payload.owner_city_id)
    session.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": "pilar/source/" + str(payload.owner_city_id)},
    )
    result, plans = preview(session, actor, payload)
    if result["file_hash"] != payload.file_hash:
        raise AppError(409, "IMPORT_CHANGED", "File berubah. Ulangi preview.")
    if result["errors"]:
        raise AppError(
            422, "IMPORT_FAILED", "Perbaiki seluruh baris sebelum impor.", result["errors"]
        )
    if result["already_imported"]:
        session.commit()
        return result
    batch = QuestionImportBatch(
        owner_city_id=payload.owner_city_id,
        file_hash=payload.file_hash,
        filename=PurePath(payload.filename).name,
        created_by=actor.user.id,
        created_at=datetime.now(UTC),
    )
    session.add(batch)
    session.flush()
    categories = {
        c.name: c
        for c in session.scalars(
            select(Category).where(Category.owner_city_id == payload.owner_city_id)
        )
    }
    subcategories = {
        (c.category_id, c.name): c
        for c in session.scalars(
            select(Subcategory).where(Subcategory.owner_city_id == payload.owner_city_id)
        )
    }
    for number, identity, row, existing in plans:
        source = existing
        if source is None:
            category = categories.get(row["category"])
            if not category:
                category = Category(
                    owner_city_id=payload.owner_city_id,
                    code="CAT_" + uuid4().hex,
                    name=row["category"],
                )
                session.add(category)
                session.flush()
                categories[category.name] = category
            subcategory = subcategories.get((category.id, row["subcategory"]))
            if not subcategory:
                subcategory = Subcategory(
                    owner_city_id=payload.owner_city_id,
                    category_id=category.id,
                    code="SUB_" + uuid4().hex,
                    name=row["subcategory"],
                )
                session.add(subcategory)
                session.flush()
                subcategories[(category.id, subcategory.name)] = subcategory
            question = Question(owner_city_id=payload.owner_city_id, code="Q_" + uuid4().hex)
            session.add(question)
            session.flush()
            new_version(
                session,
                actor,
                question,
                {
                    "category_id": category.id,
                    "subcategory_id": subcategory.id,
                    "unit_id": None,
                    "question_text": row["question_text"],
                    "operational_definition": row["operational_definition"],
                    "instructions": "",
                    "data_coordination": row["data_coordination"],
                    "source_page": str(row["source_page"]),
                    "answer_type": "integer",
                    "required": False,
                    "allow_na": False,
                    "config": {"min": 0},
                    "aggregation_type": "SUM",
                    "compatibility_key": "",
                    "reviewed": False,
                    "options": [],
                },
            )
            source = QuestionSource(
                owner_city_id=payload.owner_city_id,
                question_id=question.id,
                row_identity=identity,
                original_json=row,
            )
            session.add(source)
            session.flush()
        session.add(QuestionImportRow(batch_id=batch.id, source_id=source.id, row_number=number))
    record(
        session,
        actor.user.id,
        "questions.import",
        "question_import_batches",
        batch.id,
        request_id,
        after={
            "file_hash": payload.file_hash,
            "draft_count": result["create_count"],
            "unchanged_count": result["unchanged_count"],
        },
    )
    session.commit()
    return result
