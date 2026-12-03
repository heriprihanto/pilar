import base64
import binascii
import hashlib
import zipfile
from io import BytesIO
from uuid import uuid4

from openpyxl import load_workbook
from pydantic import ValidationError
from sqlalchemy import select

from app.core.errors import AppError
from app.models.iam import Region
from app.schemas.iam import RegionCreate
from app.services.access import permitted_region_ids
from app.services.audit import record

HEADERS = ("level", "code", "name", "parent_path")
PARENT_LEVEL = {
    "CITY": None,
    "DISTRICT": "CITY",
    "VILLAGE": "DISTRICT",
    "RW": "VILLAGE",
    "RT": "RW",
}


def parse_workbook(encoded):
    try:
        raw = base64.b64decode(encoded, validate=True)
        if len(raw) > 2 * 1024 * 1024:
            raise ValueError()
        with zipfile.ZipFile(BytesIO(raw)) as archive:
            infos = archive.infolist()
            if len(infos) > 2000 or sum(f.file_size for f in infos) > 20 * 1024 * 1024:
                raise ValueError()
        book = load_workbook(BytesIO(raw), read_only=True, data_only=False, keep_links=False)
        try:
            sheet = book["Wilayah"]
            rows = sheet.iter_rows(values_only=True)
            if tuple(next(rows)) != HEADERS:
                raise ValueError()
            result = []
            for number, row in enumerate(rows, 2):
                if number > 5001:
                    raise ValueError()
                if all(v is None for v in row):
                    continue
                if len(row) != 4 or any(v is not None and not isinstance(v, str) for v in row):
                    raise ValueError()
                if any(str(v).startswith("=") for v in row):
                    raise ValueError()
                result.append((number, [str(v or "").strip() for v in row]))
            if not result:
                raise ValueError()
        finally:
            book.close()
        return hashlib.sha256(raw).hexdigest(), result
    except (ValueError, binascii.Error, zipfile.BadZipFile, KeyError, StopIteration, OSError):
        raise AppError(
            422,
            "INVALID_WORKBOOK",
            "Gunakan template sheet Wilayah, maksimal 2 MB/5.000 baris; formula tidak diizinkan.",
        ) from None


def preview(session, actor, encoded):
    allowed = permitted_region_ids(session, actor, "regions.manage")
    file_hash, rows = parse_workbook(encoded)
    existing = {r.id: r for r in session.scalars(select(Region))}
    paths = {}
    for region in existing.values():
        chain, current = [], region
        while current:
            chain.append(current.code)
            current = existing.get(current.parent_id)
        paths["/".join(reversed(chain))] = region
    pending, errors, output, additions, seen = list(rows), [], [], [], set()
    while pending:
        deferred, progressed = [], False
        for number, values in pending:
            level, code, name, parent_path = values
            parent = paths.get(parent_path) if parent_path else None
            if parent_path and not parent:
                deferred.append((number, values))
                continue
            progressed = True
            path = parent_path + "/" + code if parent_path else code
            try:
                payload = RegionCreate(
                    level=level, code=code, name=name, parent_id=parent.id if parent else None
                )
                if PARENT_LEVEL[level] != (parent.level if parent else None):
                    raise ValueError("Jenjang induk tidak sesuai.")
                if path in seen:
                    raise ValueError("Baris wilayah duplikat dalam file.")
                seen.add(path)
                found = paths.get(path)
                target_id = found.id if found else parent.id if parent else None
                if not actor.system("regions.manage") and target_id not in allowed:
                    raise ValueError("Wilayah di luar penugasan Anda.")
                if parent and not parent.active:
                    raise ValueError("Wilayah induk tidak aktif.")
                if found:
                    if found.level != level or found.name != name or not found.active:
                        raise ValueError(
                            "Kode sudah digunakan dengan definisi berbeda/tidak aktif."
                        )
                    action = "unchanged"
                else:
                    found = Region(id=uuid4(), **payload.model_dump(), active=True)
                    additions.append(found)
                    paths[path] = found
                    allowed.add(found.id)
                    action = "create"
                output.append({"row": number, "path": path, "name": name, "action": action})
            except ValidationError:
                errors.append({"row": number, "message": "Level/kode/nama wilayah tidak valid."})
            except ValueError as exc:
                errors.append({"row": number, "message": str(exc)})
        if not progressed:
            errors.extend(
                {
                    "row": n,
                    "message": "Path induk tidak ditemukan atau memiliki dependensi tidak valid.",
                }
                for n, _ in deferred
            )
            break
        pending = deferred
    return {
        "file_hash": file_hash,
        "rows": sorted(output, key=lambda r: r["row"]),
        "errors": errors,
        "create_count": len(additions),
        "unchanged_count": len(output) - len(additions),
    }, additions


def commit(session, actor, encoded, expected_hash, request_id):
    result, additions = preview(session, actor, encoded)
    if result["file_hash"] != expected_hash:
        raise AppError(409, "IMPORT_CHANGED", "File berubah. Ulangi preview sebelum impor.")
    if result["errors"]:
        raise AppError(
            422, "IMPORT_FAILED", "Perbaiki seluruh baris sebelum impor.", result["errors"]
        )
    for region in additions:
        session.add(region)
        session.flush()
    record(
        session,
        actor.user.id,
        "regions.import",
        "regions",
        None,
        request_id,
        after={"file_hash": result["file_hash"], "created": len(additions)},
    )
    session.commit()
    return result
