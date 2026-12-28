"""Kinds of documents and their templates: what to ask leads for, and what to look for.

The list lives in the database (models.DocumentType) and admins change it in Admin settings.
The same list fills the choices in Request documents, so a document asked for by name
is the template AI reads it with. A kind without fields is asked for but not read.
Templates belong to the portal, not to any AI, so changing the AI changes nothing here.

Field types: text, long_text, date (MM/DD/YYYY), vin.
lead: the lead detail this value is compared with, so staff see a difference at once.
must_be_future: a date that should not have passed (a license that is still valid).
example: what the test reader answers. Always made up.
"""
import datetime
import logging
import re
from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from sqlalchemy.exc import IntegrityError, OperationalError, ProgrammingError
from sqlalchemy.orm import Session

from .. import models

logger = logging.getLogger(__name__)

FIELD_TYPES = ("text", "long_text", "date", "vin")
LEAD_DETAILS = ("name", "first_name", "last_name")
MAX_FIELDS = 30
SEEDED = "document_types_seeded"  # app_settings: the starting list was put in once


@dataclass(frozen=True)
class TemplateField:
    key: str
    label: str
    type: str = "text"
    hint: str = ""  # tells AI what is meant when the label isn't enough
    lead: Optional[str] = None  # first_name, last_name or name
    must_be_future: bool = False
    example: str = ""


@dataclass(frozen=True)
class DocumentTemplate:
    key: str
    name: str
    description: str  # tells AI what the document should be
    fields: Tuple[TemplateField, ...]
    # Other ways staff type this document's name in a request. Leave out names that could
    # mean two documents ("insurance card" is a car or a health one): staff pick those.
    also_called: Tuple[str, ...] = field(default=())
    position: int = 0
    archived: bool = False

    @property
    def reads(self) -> bool:
        """AI reads this kind of document: it has something to find."""
        return bool(self.fields)


F = TemplateField

# The list a new portal starts with. After that the database is the list.
DEFAULTS: Tuple[DocumentTemplate, ...] = (
    DocumentTemplate(
        key="drivers_license",
        name="Driver's license",
        description="A US driver's license or state ID card, front or front and back.",
        also_called=("drivers license", "driver license", "license", "state id", "id card", "photo id"),
        fields=(
            F("first_name", "First name", lead="first_name", example="Jane"),
            F("last_name", "Last name", lead="last_name", example="Sample"),
            F("date_of_birth", "Date of birth", "date", example="04/12/1988"),
            F("license_number", "License number", example="S0000 12345 67890"),
            F("state", "State", hint="The state that issued it, two letters", example="NJ"),
            F("address", "Address", example="12 Example Street, Hackensack, NJ 07601"),
            F("issue_date", "Issued", "date", example="04/12/2023"),
            F("expiration_date", "Expires", "date", must_be_future=True, example="04/12/2031"),
        ),
    ),
    DocumentTemplate(
        key="car_insurance_card",
        name="Car insurance card",
        description="A car insurance identification card, or the declarations page of a car insurance policy.",
        also_called=("auto insurance card", "auto insurance", "car insurance"),
        fields=(
            F("insurance_company", "Insurance company", example="Example Mutual Insurance"),
            F("policy_number", "Policy number", example="EX-1234567"),
            F("insured_name", "Insured person", lead="name", example="Jane Sample"),
            F("effective_date", "Policy starts", "date", example="01/01/2026"),
            F("expiration_date", "Policy ends", "date", example="01/01/2027"),
            F("vehicle", "Vehicle", hint="Year, make and model", example="2021 Example Sedan"),
            F("vin", "VIN", "vin", hint="Vehicle identification number, 17 characters", example="1M8GDM9AXKP042788"),
            F("claims_phone", "Claims phone", example="(800) 555-0100"),
        ),
    ),
    DocumentTemplate(
        key="health_insurance_card",
        name="Health insurance card (front and back)",
        description="A US health insurance member card, Medicare card or Medicaid card, front and back.",
        also_called=("health insurance card", "health insurance", "medical insurance card", "medicare card", "medicaid card"),
        fields=(
            F("insurance_company", "Insurance company", example="Example Health Plan"),
            F("plan_name", "Plan", example="Example PPO"),
            F("member_name", "Member name", lead="name", example="Jane Sample"),
            F("member_id", "Member ID", example="XYZ000012345"),
            F("group_number", "Group number", example="000987"),
            F("rx_bin", "RxBIN", example="000000"),
            F("rx_pcn", "RxPCN", example="TEST"),
            F("member_services_phone", "Member services phone", example="(800) 555-0123"),
        ),
    ),
    DocumentTemplate(
        key="police_report",
        name="Police report",
        description="A police report about a motor vehicle crash or another incident.",
        also_called=("police accident report", "accident report", "crash report"),
        fields=(
            F("report_number", "Report number", example="2026-000123"),
            F("police_department", "Police department", example="Example Township Police"),
            F("accident_date", "Date of accident", "date", example="11/03/2026"),
            F("accident_time", "Time of accident", example="5:40 PM"),
            F("location", "Location", example="Main Street and 2nd Avenue, Example Township, NJ"),
            F("officer", "Officer", hint="Name and badge number", example="Ofc. A. Example, badge 000"),
            F("other_driver", "Other driver", hint="The other driver's name", example="John Placeholder"),
            F("other_insurance", "Other driver's insurance", hint="Company and policy number", example="Example Casualty, 000-11-222"),
            F("injuries", "Injuries reported", "long_text", hint="Who was hurt and how, as the report says it",
              example="Driver 1 reported neck pain."),
            F("summary", "What happened", "long_text", hint="Two or three sentences, only what the report says",
              example="Vehicle 2 struck vehicle 1 from behind at a red light."),
        ),
    ),
    # Asked for, but nothing for AI to find until an admin adds fields.
    DocumentTemplate(key="accident_photos", name="Photos of the accident", description="Photos of the vehicles or the place of the accident.", fields=()),
    DocumentTemplate(key="injury_photos", name="Photos of injuries", description="Photos of the person's injuries.", fields=()),
    DocumentTemplate(key="medical_bills", name="Medical bills", description="Bills from doctors, hospitals or therapists.", fields=()),
)


def plain(name: str) -> str:
    """A name as staff might type it: no case, punctuation or words in brackets."""
    name = re.sub(r"\(.*?\)", " ", (name or "").lower().replace("’", "'")).replace("'", "")
    return " ".join(re.sub(r"[^a-z0-9]+", " ", name).split())


def slug(text: str) -> str:
    return plain(text).replace(" ", "_")[:60] or "document"


# ---------------------------------------------------------------- database rows <-> templates

def field_to_json(f: TemplateField) -> dict:
    return {"key": f.key, "label": f.label, "type": f.type, "hint": f.hint, "lead": f.lead,
            "must_be_future": f.must_be_future, "example": f.example}


def from_row(row: models.DocumentType) -> DocumentTemplate:
    return DocumentTemplate(
        key=row.key, name=row.name, description=row.description or "",
        also_called=tuple(row.also_called or ()), position=row.position or 0, archived=row.archived_at is not None,
        fields=tuple(TemplateField(key=f["key"], label=f["label"], type=f.get("type") or "text", hint=f.get("hint") or "",
                                   lead=f.get("lead") or None, must_be_future=bool(f.get("must_be_future")),
                                   example=f.get("example") or "") for f in row.fields or ()),
    )


def default_rows() -> List[dict]:
    """The starting list as table rows (also used by the migration)."""
    return [{"key": t.key, "name": t.name, "description": t.description, "also_called": list(t.also_called),
             "fields": [field_to_json(f) for f in t.fields], "position": i} for i, t in enumerate(DEFAULTS)]


def ensure_defaults(db: Session) -> None:
    """Put the starting list in an empty portal, once. A list an admin emptied stays empty."""
    try:
        if db.get(models.AppSetting, SEEDED):
            return
        if not db.query(models.DocumentType).first():
            db.add_all(models.DocumentType(**row) for row in default_rows())
        db.add(models.AppSetting(key=SEEDED, value="yes",
                                 updated_at=datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)))
        db.commit()
    except IntegrityError:
        db.rollback()  # another process put it in at the same moment
    except (OperationalError, ProgrammingError):
        db.rollback()
        logger.warning("Document types aren't in the database yet. Run: alembic upgrade head")


# ---------------------------------------------------------------- finding templates

def get_template(db: Session, key: Optional[str]) -> Optional[DocumentTemplate]:
    """The template with this key, removed ones too: earlier readings still need it."""
    row = db.get(models.DocumentType, key) if key else None
    return from_row(row) if row else None


def active_templates(db: Session) -> List[DocumentTemplate]:
    """Every kind staff can ask for now, in the order admins set."""
    rows = (db.query(models.DocumentType).filter(models.DocumentType.archived_at.is_(None))
            .order_by(models.DocumentType.position, models.DocumentType.name).all())
    return [from_row(r) for r in rows]


def names_of(t: DocumentTemplate) -> List[str]:
    return [n for n in (plain(t.name), *(plain(a) for a in t.also_called)) if n]


def template_for_name(db: Session, name: str) -> Optional[str]:
    """The kind of document staff asked for by name. None: not on the list."""
    wanted = plain(name)
    if not wanted:
        return None
    return next((t.key for t in active_templates(db) if wanted in names_of(t)), None)
