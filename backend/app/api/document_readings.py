"""Documents read by AI: asking for a reading, checking it, choosing the AI, and the
list of documents to ask for (with what AI finds in each).

Uploaded files are read in the background (services/document_reading.py). Here staff see
the result next to the document, correct it and confirm it; an admin chooses the AI and
keeps the list of documents.
"""
import datetime
import os
from typing import List

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session, object_session

from .. import database, models, schemas
from ..deps import get_current_user
from ..services import document_reading, preview
from ..services.document_readers import (READERS, SETTING_KEY, ReaderError, active_reader, approved_reader,
                                         approved_readers, configured, saved_setup)
from ..services.document_templates import (FIELD_TYPES, LEAD_DETAILS, MAX_FIELDS, active_templates, from_row,
                                           get_template, names_of, plain, slug)
from .utils import PERSONNEL_ROLES, require_admin_user, require_role

router = APIRouter(tags=["document-readings"])

NO_STORE = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}


def reading_summary(reading: models.DocumentReading) -> schemas.DocumentReadingSummary:
    """Where a reading stands, without any value from the document."""
    template = get_template(object_session(reading), reading.template_key)
    reader = READERS.get(reading.reader)
    return schemas.DocumentReadingSummary(
        id=reading.id,
        status=reading.status,
        template_key=reading.template_key,
        template_name=template.name if template else reading.template_key,
        reader_name=reader.name if reader else reading.reader,
        made_up=bool(reader and reader.made_up),
        matches=reading.matches,
        readable=reading.readable,
        error=reading.error,
        finished_at=reading.finished_at,
        confirmed_at=reading.confirmed_at,
        confirmed_by=reading.confirmed_by.name if reading.confirmed_by else None,
    )


def _full(reading: models.DocumentReading) -> schemas.DocumentReadingOut:
    item = reading.item
    template = get_template(object_session(reading), reading.template_key)
    lead = item.request.lead
    read_files = set(reading.file_ids or [])
    return schemas.DocumentReadingOut(
        **reading_summary(reading).model_dump(),
        item_id=item.id,
        item_name=item.name,
        model=reading.model,
        note=reading.note,
        is_latest=document_reading.latest(item).id == reading.id,
        files=[schemas.ReadingFile(id=f.id, name=f.original_name, content_type=f.content_type)
               for f in sorted(item.files, key=lambda f: f.id) if f.id in read_files],
        fields=[schemas.ReadingField(**row, warnings=document_reading.warnings_for(template, row["key"], row["value"], lead))
                for row in reading.fields or []],
    )


def _get_reading(db: Session, reading_id: int) -> models.DocumentReading:
    reading = db.get(models.DocumentReading, reading_id)
    if not reading:
        raise HTTPException(status_code=404, detail="Reading not found.")
    return reading


@router.get("/document-templates", response_model=schemas.DocumentTemplates)
def list_templates(db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user)):
    """The documents staff can ask for, and what AI looks for in each (none: not read)."""
    require_role(current_user, PERSONNEL_ROLES)
    return schemas.DocumentTemplates(
        reading_on=active_reader(db) is not None,
        templates=[schemas.DocumentTemplateOut(key=t.key, name=t.name, fields=[f.label for f in t.fields], reads=t.reads)
                   for t in active_templates(db)],
    )


@router.post("/file-request-items/{item_id}/read", response_model=schemas.DocumentReadingSummary, status_code=201)
def read_item(
    item_id: int,
    payload: schemas.ReadItem,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Read this document now: again, or as another kind of document."""
    require_role(current_user, PERSONNEL_ROLES)
    item = db.get(models.FileRequestItem, item_id)
    if not item:
        raise HTTPException(status_code=404, detail="Document not found.")
    template_key = payload.template_key or item.template_key
    template = get_template(db, template_key)
    if template is None or (payload.template_key and template.archived):
        raise HTTPException(status_code=400, detail="Choose what kind of document this is.")
    if not template.reads:
        raise HTTPException(status_code=400, detail=f"AI has nothing to find in {template.name}. An admin can add fields in Admin settings.")
    if not item.files:
        raise HTTPException(status_code=400, detail="Nothing has been uploaded for this document yet.")
    item.template_key = template_key
    try:
        reading = document_reading.queue_now(db, item, current_user)
    except ReaderError as problem:
        raise HTTPException(status_code=409, detail=problem.message)
    db.commit()
    db.refresh(reading)
    return reading_summary(reading)


@router.get("/document-readings/{reading_id}", response_model=schemas.DocumentReadingOut)
def get_reading(
    reading_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(get_current_user),
):
    require_role(current_user, PERSONNEL_ROLES)
    return _full(_get_reading(db, reading_id))


@router.post("/document-readings/{reading_id}/confirm", response_model=schemas.DocumentReadingOut)
def confirm_reading(
    reading_id: int,
    payload: schemas.ReadingConfirm,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Staff checked the values against the document. Can be repeated to correct one later."""
    require_role(current_user, PERSONNEL_ROLES)
    reading = _get_reading(db, reading_id)
    if document_reading.latest(reading.item).id != reading.id:
        raise HTTPException(status_code=409, detail="This document was read again since you opened it. Close this and open the new reading.")
    if reading.status not in ("ready", "confirmed"):
        raise HTTPException(status_code=409, detail="This document hasn't been read yet.")
    document_reading.confirm(db, reading, payload.values, current_user)
    db.commit()
    db.refresh(reading)
    return _full(reading)


@router.get("/request-files/{file_id}/preview")
def preview_file(
    file_id: int,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(get_current_user),
):
    """The file for the screen. Recorded as viewed, once per person in ten minutes."""
    require_role(current_user, PERSONNEL_ROLES)
    f = db.get(models.RequestFile, file_id)
    if not f or not os.path.exists(f.stored_path):
        raise HTTPException(status_code=404, detail="File not found.")
    recently = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None) - datetime.timedelta(minutes=10)
    seen = (db.query(models.FileRequestEvent.id)
            .filter(models.FileRequestEvent.file_id == f.id, models.FileRequestEvent.kind == "viewed",
                    models.FileRequestEvent.user_id == current_user.id, models.FileRequestEvent.at >= recently).first())
    if not seen:
        db.add(models.FileRequestEvent(request_id=f.request_id, kind="viewed", user_id=current_user.id, file_id=f.id,
                                       detail=f.original_name[:300]))
        db.commit()
    if f.content_type in preview.SHOWN_AS_IS:
        return FileResponse(f.stored_path, media_type=f.content_type, headers=NO_STORE)
    picture = preview.as_jpeg(f.stored_path)
    if picture is None:
        raise HTTPException(status_code=415, detail="This file can't be shown here. Download it to open it.")
    return Response(picture, media_type="image/jpeg", headers=NO_STORE)


# ---------------------------------------------------------------- choosing the AI (admins)

def _reader_out(db: Session, reader) -> schemas.DocumentAiReader:
    ready = configured(db, reader)
    out = schemas.DocumentAiReader(key=reader.key, name=reader.name, description=reader.description,
                                   made_up=reader.made_up, missing_setup=ready.missing_setup(), needs_key=reader.needs_key)
    if reader.needs_key:
        setup = saved_setup.load(db, reader.key)
        saved = saved_setup.key_row(db, reader.key)
        out.key_url, out.key_note, out.model = reader.key_url or None, reader.key_note or None, setup.model
        out.key_hint = saved_setup.key_hint(setup)
        if saved:
            out.key_saved_at = saved.updated_at
            out.key_saved_by = saved.updated_by.name if saved.updated_by else None
    return out


def _choice(db: Session) -> schemas.DocumentAi:
    chosen = db.get(models.AppSetting, SETTING_KEY)
    active = active_reader(db)
    return schemas.DocumentAi(
        active=active.key if active else None,
        changed_at=chosen.updated_at if chosen else None,
        changed_by=chosen.updated_by.name if chosen and chosen.updated_by else None,
        readers=[_reader_out(db, r) for r in approved_readers()],
    )


def _keyed_reader(reader_key: str):
    reader = approved_reader(reader_key)
    if reader is None:
        raise HTTPException(status_code=404, detail="That AI isn't approved on this server.")
    if not reader.needs_key:
        raise HTTPException(status_code=400, detail=f"{reader.name} has nothing to set up.")
    return reader


@router.get("/document-ai", response_model=schemas.DocumentAi)
def get_document_ai(db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user)):
    require_admin_user(current_user)
    return _choice(db)


@router.put("/document-ai", response_model=schemas.DocumentAi)
def choose_document_ai(
    payload: schemas.DocumentAiChoice,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(get_current_user),
):
    """Which AI reads new documents, or none. Only approved ones can be chosen."""
    require_admin_user(current_user)
    if payload.active is not None:
        reader = approved_reader(payload.active)
        if reader is None:
            raise HTTPException(status_code=400, detail="That AI isn't approved on this server.")
        missing = configured(db, reader).missing_setup()
        if missing:
            raise HTTPException(status_code=409, detail=missing)
    chosen = db.get(models.AppSetting, SETTING_KEY)
    if chosen is None:
        chosen = models.AppSetting(key=SETTING_KEY)
        db.add(chosen)
    chosen.value = payload.active
    chosen.updated_at = datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)
    chosen.updated_by_user_id = current_user.id
    db.commit()
    return _choice(db)


@router.put("/document-ai/readers/{reader_key}", response_model=schemas.DocumentAi)
def set_up_reader(
    reader_key: str,
    payload: schemas.DocumentAiSetup,
    db: Session = Depends(database.get_db),
    current_user: models.User = Depends(get_current_user),
):
    """An AI's API key and model. A new key is tried with the AI before it is saved; with no
    model chosen yet, the recommended one is."""
    require_admin_user(current_user)
    reader = _keyed_reader(reader_key)
    setup = saved_setup.load(db, reader.key)
    api_key = "".join((payload.api_key or "").split()) or None
    if payload.api_key is not None and not api_key:
        raise HTTPException(status_code=400, detail="Paste the API key.")
    if api_key and len(api_key) > 500:
        raise HTTPException(status_code=400, detail="That doesn't look like an API key.")
    key_to_use = api_key or setup.api_key
    if key_to_use is None:
        raise HTTPException(status_code=409, detail="Enter the API key first.")
    try:
        options = reader.list_models(key_to_use)
    except ReaderError as problem:
        raise HTTPException(status_code=400, detail=problem.message)
    ids = [o.id for o in options]
    if payload.model is not None and payload.model not in ids:
        raise HTTPException(status_code=400, detail="This key can't use that model. Choose another.")
    if not options:
        raise HTTPException(status_code=400, detail=f"This key can't use any model {reader.name} reads documents with.")

    if api_key:
        saved_setup.save_key(db, reader.key, api_key, current_user)
    model = payload.model or (setup.model if setup.model in ids else None) or next(
        (o.id for o in options if o.recommended), ids[0])
    if model != setup.model:
        saved_setup.save_model(db, reader.key, model, current_user)
    db.commit()
    return _choice(db)


@router.get("/document-ai/readers/{reader_key}/models", response_model=List[schemas.DocumentAiModel])
def reader_models(reader_key: str, db: Session = Depends(database.get_db),
                  current_user: models.User = Depends(get_current_user)):
    """The models the saved key may use, the recommended one first."""
    require_admin_user(current_user)
    reader = _keyed_reader(reader_key)
    setup = saved_setup.load(db, reader.key)
    if not setup.api_key:
        raise HTTPException(status_code=409, detail="Enter the API key first.")
    try:
        options = reader.list_models(setup.api_key)
    except ReaderError as problem:
        raise HTTPException(status_code=400, detail=problem.message)
    return [schemas.DocumentAiModel(id=o.id, name=o.name, recommended=o.recommended) for o in options]


@router.delete("/document-ai/readers/{reader_key}/key", response_model=schemas.DocumentAi)
def remove_reader_key(reader_key: str, db: Session = Depends(database.get_db),
                      current_user: models.User = Depends(get_current_user)):
    """Forget the key. If this AI was reading documents, reading stops until a key is entered."""
    require_admin_user(current_user)
    reader = _keyed_reader(reader_key)
    saved_setup.save_key(db, reader.key, None, current_user)
    db.commit()
    return _choice(db)


# ---------------------------------------------------------------- the list of documents (admins)

def _now() -> datetime.datetime:
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


def _type_out(row: models.DocumentType) -> schemas.DocumentTypeOut:
    return schemas.DocumentTypeOut(
        key=row.key, name=row.name, description=row.description or "", also_called=row.also_called or [],
        fields=[schemas.DocumentTypeField(**f) for f in row.fields or []], position=row.position or 0,
        updated_at=row.updated_at, updated_by=row.updated_by.name if row.updated_by else None,
    )


def _active_rows(db: Session):
    return (db.query(models.DocumentType).filter(models.DocumentType.archived_at.is_(None))
            .order_by(models.DocumentType.position, models.DocumentType.name).all())


def _bad(message: str, status: int = 400):
    raise HTTPException(status_code=status, detail=message)


def _apply(db: Session, row: models.DocumentType, payload: schemas.DocumentTypeIn, user: models.User) -> None:
    """Check what an admin typed and put it on the row. Field keys never change once made,
    so readings done earlier still line up with the template."""
    name = " ".join(payload.name.split())
    if not name:
        _bad("Give the document a name.")
    if len(name) > 100:
        _bad("Keep the name under 100 characters.")
    other_names = []
    for a in payload.also_called:
        a = " ".join(a.split())
        if a and a.lower() not in (n.lower() for n in [name, *other_names]):
            other_names.append(a[:100])
    if len(other_names) > 20:
        _bad("Give it at most 20 other names.")

    # Staff ask by name, so a name can point to only one document.
    for other in _active_rows(db):
        if other.key == row.key:
            continue
        taken = set(names_of(from_row(other)))
        clash = next((n for n in (name, *other_names) if plain(n) in taken), None)
        if clash:
            _bad(f"“{clash}” already means {other.name}. Use a different name.", 409)

    if len(payload.fields) > MAX_FIELDS:
        _bad(f"A document can have at most {MAX_FIELDS} fields.")
    old_keys = {f["key"] for f in row.fields or []}
    fields, labels, keys = [], set(), set()
    for f in payload.fields:
        label = " ".join(f.label.split())
        if not label:
            _bad("Every field needs a name.")
        if label.lower() in labels:
            _bad(f"Two fields are called “{label}”. Give each field its own name.")
        labels.add(label.lower())
        if f.type not in FIELD_TYPES:
            _bad("Choose what kind of value each field holds.")
        if f.lead and f.lead not in LEAD_DETAILS:
            _bad("A field can only be compared with the lead's name, first name or last name.")
        key = f.key if f.key in old_keys and f.key not in keys else None
        if key is None:
            base = slug(label)
            key, n = base, 2
            while key in keys or key in old_keys:
                key, n = f"{base}_{n}", n + 1
        keys.add(key)
        fields.append({"key": key, "label": label[:80], "type": f.type, "hint": " ".join(f.hint.split())[:300],
                       "lead": f.lead or None, "must_be_future": bool(f.must_be_future and f.type == "date"),
                       "example": " ".join(f.example.split())[:200]})

    row.name, row.also_called, row.fields = name, other_names, fields
    row.description = " ".join(payload.description.split())[:500] or None
    row.updated_at, row.updated_by_user_id = _now(), user.id


@router.get("/document-types", response_model=List[schemas.DocumentTypeOut])
def list_document_types(db: Session = Depends(database.get_db), current_user: models.User = Depends(get_current_user)):
    """The documents staff can ask for, with everything an admin can change."""
    require_admin_user(current_user)
    return [_type_out(r) for r in _active_rows(db)]


@router.post("/document-types", response_model=schemas.DocumentTypeOut, status_code=201)
def add_document_type(payload: schemas.DocumentTypeIn, db: Session = Depends(database.get_db),
                      current_user: models.User = Depends(get_current_user)):
    require_admin_user(current_user)
    base = slug(payload.name)
    key, n = base, 2
    while db.get(models.DocumentType, key):  # removed ones keep their key too
        key, n = f"{base}_{n}", n + 1
    last = max((r.position or 0 for r in _active_rows(db)), default=-1)
    row = models.DocumentType(key=key, position=last + 1)
    _apply(db, row, payload, current_user)
    db.add(row)
    db.commit()
    db.refresh(row)
    return _type_out(row)


def _active_row(db: Session, key: str) -> models.DocumentType:
    row = db.get(models.DocumentType, key)
    if not row or row.archived_at:
        raise HTTPException(status_code=404, detail="That document isn't on the list any more. Reload the page.")
    return row


@router.put("/document-types/{key}", response_model=schemas.DocumentTypeOut)
def change_document_type(key: str, payload: schemas.DocumentTypeIn, db: Session = Depends(database.get_db),
                         current_user: models.User = Depends(get_current_user)):
    """Applies to documents read from now on. Readings already done keep what they found."""
    require_admin_user(current_user)
    row = _active_row(db, key)
    _apply(db, row, payload, current_user)
    db.commit()
    db.refresh(row)
    return _type_out(row)


@router.delete("/document-types/{key}", status_code=204)
def remove_document_type(key: str, db: Session = Depends(database.get_db),
                         current_user: models.User = Depends(get_current_user)):
    """Off the list for new requests. Documents asked for earlier keep their name and readings."""
    require_admin_user(current_user)
    row = _active_row(db, key)
    row.archived_at = row.updated_at = _now()
    row.updated_by_user_id = current_user.id
    db.commit()
    return Response(status_code=204)


@router.put("/document-type-order", response_model=List[schemas.DocumentTypeOut])
def order_document_types(payload: schemas.DocumentTypeOrder, db: Session = Depends(database.get_db),
                         current_user: models.User = Depends(get_current_user)):
    """The order of the choices in Request documents."""
    require_admin_user(current_user)
    rows = {r.key: r for r in _active_rows(db)}
    if sorted(payload.keys) != sorted(rows):
        raise HTTPException(status_code=409, detail="The list changed since you opened it. Reload the page.")
    for position, key in enumerate(payload.keys):
        rows[key].position = position
    db.commit()
    return [_type_out(r) for r in _active_rows(db)]
