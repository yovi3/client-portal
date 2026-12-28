"""Reading uploaded documents with AI: the queue, the reading itself, and the checks.

An upload only puts the document in line, so the person uploading never waits for AI and
an AI outage never costs an upload. The line is the document_readings table, so a restart
loses nothing. A worker in the backend takes one document at a time.

Nothing AI reads is used anywhere until a staff member has checked and confirmed it.
Document contents are never logged.
"""
import asyncio
import datetime
import logging
import os
import re
from typing import Awaitable, Callable, List, Optional

from sqlalchemy.orm import Session

from .. import database, models
from ..config import get_settings
from .document_readers import DocumentFile, ReaderError, ReadResult, active_reader, get_reader
from .document_templates import DocumentTemplate, TemplateField, get_template

logger = logging.getLogger(__name__)
settings = get_settings()

MAX_ATTEMPTS = 3
STUCK_AFTER = datetime.timedelta(minutes=15)  # a reading this old was cut off by a restart
IDLE_SECONDS = 3
MAX_VALUE = 2000


def _now() -> datetime.datetime:
    # Times are stored as UTC without a zone.
    return datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)


# ---------------------------------------------------------------- the line

def latest(item: models.FileRequestItem) -> Optional[models.DocumentReading]:
    return item.readings[-1] if item.readings else None


def queue_after_upload(db: Session, item: models.FileRequestItem) -> None:
    """A file arrived. Put the document in line, or give one already waiting a little
    longer, so the front and back of a card are read together. The caller commits."""
    reader = active_reader(db)
    template = get_template(db, item.template_key)
    if reader is None or template is None or template.archived or not template.reads:
        return
    run_after = _now() + datetime.timedelta(seconds=settings.document_reading_delay_seconds)
    # One step, so a reading the worker takes at this very moment isn't mistaken for waiting.
    waiting = (db.query(models.DocumentReading)
               .filter(models.DocumentReading.item_id == item.id, models.DocumentReading.status == "queued")
               .update({models.DocumentReading.run_after: run_after}, synchronize_session=False))
    if not waiting:
        db.add(models.DocumentReading(item_id=item.id, template_key=item.template_key, reader=reader.key,
                                      status="queued", run_after=run_after))


def queue_now(db: Session, item: models.FileRequestItem, user: models.User) -> models.DocumentReading:
    """Staff asked for a reading. Replaces one still waiting. The caller commits."""
    reader = active_reader(db)
    if reader is None:
        raise ReaderError("Reading documents with AI is turned off.")
    (db.query(models.DocumentReading)
     .filter(models.DocumentReading.item_id == item.id, models.DocumentReading.status == "queued")
     .delete(synchronize_session=False))
    reading = models.DocumentReading(item_id=item.id, template_key=item.template_key, reader=reader.key,
                                     status="queued", run_after=_now(), requested_by_user_id=user.id)
    db.add(reading)
    return reading


def _take_next(db: Session) -> Optional[int]:
    """Claim the next document. Safe with several backend processes: only one gets it."""
    now = _now()
    cut_off = (models.DocumentReading.status == "reading", models.DocumentReading.started_at < now - STUCK_AFTER)
    db.query(models.DocumentReading).filter(*cut_off, models.DocumentReading.attempts >= MAX_ATTEMPTS).update(
        {models.DocumentReading.status: "failed", models.DocumentReading.finished_at: now,
         models.DocumentReading.error: "The reading was interrupted. Try again."}, synchronize_session=False)
    db.query(models.DocumentReading).filter(*cut_off).update(
        {models.DocumentReading.status: "queued"}, synchronize_session=False)
    db.commit()
    row = (db.query(models.DocumentReading.id)
           .filter(models.DocumentReading.status == "queued", models.DocumentReading.run_after <= now)
           .order_by(models.DocumentReading.run_after, models.DocumentReading.id).first())
    if row is None:
        return None
    taken = (db.query(models.DocumentReading)
             .filter(models.DocumentReading.id == row.id, models.DocumentReading.status == "queued")
             .update({models.DocumentReading.status: "reading", models.DocumentReading.started_at: now,
                      models.DocumentReading.attempts: models.DocumentReading.attempts + 1},
                     synchronize_session=False))
    db.commit()
    return row.id if taken else None


# ---------------------------------------------------------------- the reading

def read_next() -> Optional[int]:
    """Read one waiting document. Returns its conversation id, or None when none waits."""
    db = database.SessionLocal()
    try:
        reading_id = _take_next(db)
        if reading_id is None:
            return None
        reading = db.get(models.DocumentReading, reading_id)
        template = get_template(db, reading.template_key)
        reader = get_reader(db, reading.reader)
        conversation_id = reading.item.request.conversation_id
        files = [DocumentFile(id=f.id, name=f.original_name, path=f.stored_path, content_type=f.content_type)
                 for f in sorted(reading.item.files, key=lambda f: f.id)]
        reading.file_ids = [f.id for f in files]
        db.commit()  # nothing stays locked while the AI works

        try:
            if reader is None:
                raise ReaderError("The AI chosen for this document is no longer turned on.")
            if template is None or not template.reads:
                raise ReaderError("This kind of document has nothing for AI to find. An admin can add fields in Admin settings.")
            if not files or not all(os.path.exists(f.path) for f in files):
                raise ReaderError("The uploaded file is missing on the server.")
            result = reader.read(files, template)
        except ReaderError as problem:
            _not_read(db, reading, problem.message, problem.retry)
        except Exception as problem:
            # Only the kind of error: its message could repeat what the document says.
            logger.error("Reading %s failed: %s", reading_id, type(problem).__name__)
            _not_read(db, reading, "Something went wrong while reading this document.", retry=True)
        else:
            _save(db, reading, template, result, {f.id for f in files})
        db.commit()
        return conversation_id
    finally:
        db.close()


def _not_read(db: Session, reading: models.DocumentReading, message: str, retry: bool) -> None:
    if retry and reading.attempts < MAX_ATTEMPTS:
        reading.status = "queued"
        reading.run_after = _now() + datetime.timedelta(minutes=reading.attempts)
        return
    reading.status, reading.error, reading.finished_at = "failed", message[:300], _now()
    _event(db, reading, "read_failed")


def _save(db: Session, reading: models.DocumentReading, template: DocumentTemplate, result: ReadResult,
          file_ids: set) -> None:
    """Keep only what the template asks for, whatever the AI sent back."""
    fields = []
    for f in template.fields:
        found = result.fields.get(f.key)
        value = tidy(f, found.value) if found else None
        fields.append({
            "key": f.key, "label": f.label, "type": f.type, "ai_value": value, "value": value,
            "file_id": found.file_id if value and found.file_id in file_ids else None,
            "page": found.page if value and found.page and found.page > 0 else None,
            "quote": (found.quote or "").strip()[:500] or None if value else None,
            "unclear": bool(found.unclear) if value else False,
        })
    reading.fields, reading.model = fields, result.model
    reading.matches, reading.readable = result.matches, result.readable
    reading.note = (result.note or "").strip()[:500] or None
    reading.status, reading.error, reading.finished_at = "ready", None, _now()
    _event(db, reading, "read")


def _event(db: Session, reading: models.DocumentReading, kind: str, user: Optional[models.User] = None) -> None:
    db.add(models.FileRequestEvent(request_id=reading.item.request_id, kind=kind, detail=reading.item.name[:300],
                                   user_id=user.id if user else None))


# ---------------------------------------------------------------- staff check it

def confirm(db: Session, reading: models.DocumentReading, values: dict, user: models.User) -> None:
    """Staff checked the values against the document. The caller commits."""
    template = get_template(db, reading.template_key)
    by_key = {f.key: f for f in template.fields} if template else {}
    fields = []
    for saved in reading.fields or []:
        row = dict(saved)
        if row["key"] in values:
            field = by_key.get(row["key"]) or TemplateField(row["key"], row["label"], row["type"])
            row["value"] = tidy(field, values[row["key"]])
        fields.append(row)
    reading.fields = fields  # a new list, so the change is noticed and saved
    reading.status, reading.confirmed_at, reading.confirmed_by_user_id = "confirmed", _now(), user.id
    _event(db, reading, "confirmed", user)


# ---------------------------------------------------------------- tidying and checking values

_DATE_FORMATS = ("%m/%d/%Y", "%m-%d-%Y", "%Y-%m-%d", "%m.%d.%Y", "%B %d, %Y", "%b %d, %Y", "%b %d %Y", "%m/%d/%y", "%m-%d-%y")


def parse_date(value: str) -> Optional[datetime.date]:
    for pattern in _DATE_FORMATS:
        try:
            return datetime.datetime.strptime(value.strip(), pattern).date()
        except ValueError:
            continue
    return None


def tidy(field: TemplateField, value: Optional[str]) -> Optional[str]:
    """One spelling per kind of value. What can't be understood is kept as it was."""
    if value is None:
        return None
    value = str(value).strip()[:MAX_VALUE]
    if field.type != "long_text":
        value = " ".join(value.split())
    if field.type == "date" and value:
        day = parse_date(value)
        # A two-digit year is left alone: 04/12/31 could be a birth date or an expiry date.
        if day and re.search(r"\d{4}", value):
            value = day.strftime("%m/%d/%Y")
    if field.type == "vin":
        value = value.upper().replace(" ", "")
    return value or None


_VIN_VALUES = dict(zip("ABCDEFGHJKLMNPRSTUVWXYZ", (1, 2, 3, 4, 5, 6, 7, 8, 1, 2, 3, 4, 5, 7, 9, 2, 3, 4, 5, 6, 7, 8, 9)))
_VIN_VALUES.update({str(d): d for d in range(10)})
_VIN_WEIGHTS = (8, 7, 6, 5, 4, 3, 2, 10, 0, 9, 8, 7, 6, 5, 4, 3, 2)


def vin_problem(vin: str) -> Optional[str]:
    """US and Canadian VINs carry a check digit, which catches most misread characters."""
    if len(vin) != 17:
        return f"A VIN has 17 characters; this has {len(vin)}."
    if any(c not in _VIN_VALUES for c in vin):
        return "A VIN never has the letters I, O or Q."
    rest = sum(_VIN_VALUES[c] * w for c, w in zip(vin, _VIN_WEIGHTS)) % 11
    if vin[8] != ("X" if rest == 10 else str(rest)):
        return "This VIN doesn't add up. A character may be misread."
    return None


def _same(a: str, b: str) -> bool:
    words = lambda text: set(re.findall(r"\w+", text.lower()))  # noqa: E731
    return words(a) == words(b)


def warnings_for(template: Optional[DocumentTemplate], key: str, value: Optional[str],
                 lead: Optional[models.Lead]) -> List[str]:
    """What staff should look at twice. Worked out on every view, so it follows the lead."""
    field = next((f for f in template.fields if f.key == key), None) if template else None
    if field is None or not value:
        return []
    found = []
    if field.type == "date":
        day = parse_date(value)
        if day is None:
            found.append("This isn't a date. Use MM/DD/YYYY.")
        elif not re.search(r"\d{4}", value):
            found.append("Write the year with four digits.")
        elif field.must_be_future and day < datetime.date.today():
            found.append("This date has passed.")
    if field.type == "vin":
        problem = vin_problem(value)
        if problem:
            found.append(problem)
    if field.lead and lead:
        on_lead = lead.name if field.lead == "name" else getattr(lead, field.lead)
        if on_lead and not _same(on_lead, value):
            found.append(f"The lead says {on_lead}.")
    return found


# ---------------------------------------------------------------- the worker

async def worker(on_change: Callable[[int], Awaitable[None]]) -> None:
    """Runs as long as the backend does. on_change(conversation id): tell open screens."""
    while True:
        try:
            conversation_id = await asyncio.to_thread(read_next)
            if conversation_id is not None:
                await on_change(conversation_id)
                continue
        except asyncio.CancelledError:
            raise
        except Exception as problem:
            logger.error("The document reading worker hit a problem: %s", type(problem).__name__)
        await asyncio.sleep(IDLE_SECONDS)
