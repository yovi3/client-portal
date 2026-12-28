"""documents to ask for, with their templates, kept in the database

Revision ID: f7a8b9c0d1e2
Revises: e1f2a3b4c5d6
Create Date: 2026-12-17 12:00:00.000000

The list of documents staff ask leads for, and the fields AI finds in each, moves from
the code into document_types, so admins can add, change and remove them in Settings.
The list a portal starts with is put in here. Nothing existing changes.
"""
import datetime
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "f7a8b9c0d1e2"
down_revision: Union[str, None] = "e1f2a3b4c5d6"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

# The starting list as it was on 2026-12-17. Copied here, not imported, so this
# migration gives the same result however the code changes later.
FIELD = lambda key, label, type="text", hint="", lead=None, must_be_future=False, example="": {  # noqa: E731
    "key": key, "label": label, "type": type, "hint": hint, "lead": lead, "must_be_future": must_be_future, "example": example}

STARTING_LIST = [
    {"key": "drivers_license", "name": "Driver's license",
     "description": "A US driver's license or state ID card, front or front and back.",
     "also_called": ["drivers license", "driver license", "license", "state id", "id card", "photo id"],
     "fields": [
         FIELD("first_name", "First name", lead="first_name", example="Jane"),
         FIELD("last_name", "Last name", lead="last_name", example="Sample"),
         FIELD("date_of_birth", "Date of birth", "date", example="04/12/1988"),
         FIELD("license_number", "License number", example="S0000 12345 67890"),
         FIELD("state", "State", hint="The state that issued it, two letters", example="NJ"),
         FIELD("address", "Address", example="12 Example Street, Hackensack, NJ 07601"),
         FIELD("issue_date", "Issued", "date", example="04/12/2023"),
         FIELD("expiration_date", "Expires", "date", must_be_future=True, example="04/12/2031"),
     ]},
    {"key": "car_insurance_card", "name": "Car insurance card",
     "description": "A car insurance identification card, or the declarations page of a car insurance policy.",
     "also_called": ["auto insurance card", "auto insurance", "car insurance"],
     "fields": [
         FIELD("insurance_company", "Insurance company", example="Example Mutual Insurance"),
         FIELD("policy_number", "Policy number", example="EX-1234567"),
         FIELD("insured_name", "Insured person", lead="name", example="Jane Sample"),
         FIELD("effective_date", "Policy starts", "date", example="01/01/2026"),
         FIELD("expiration_date", "Policy ends", "date", example="01/01/2027"),
         FIELD("vehicle", "Vehicle", hint="Year, make and model", example="2021 Example Sedan"),
         FIELD("vin", "VIN", "vin", hint="Vehicle identification number, 17 characters", example="1M8GDM9AXKP042788"),
         FIELD("claims_phone", "Claims phone", example="(800) 555-0100"),
     ]},
    {"key": "health_insurance_card", "name": "Health insurance card (front and back)",
     "description": "A US health insurance member card, Medicare card or Medicaid card, front and back.",
     "also_called": ["health insurance card", "health insurance", "medical insurance card", "medicare card", "medicaid card"],
     "fields": [
         FIELD("insurance_company", "Insurance company", example="Example Health Plan"),
         FIELD("plan_name", "Plan", example="Example PPO"),
         FIELD("member_name", "Member name", lead="name", example="Jane Sample"),
         FIELD("member_id", "Member ID", example="XYZ000012345"),
         FIELD("group_number", "Group number", example="000987"),
         FIELD("rx_bin", "RxBIN", example="000000"),
         FIELD("rx_pcn", "RxPCN", example="TEST"),
         FIELD("member_services_phone", "Member services phone", example="(800) 555-0123"),
     ]},
    {"key": "police_report", "name": "Police report",
     "description": "A police report about a motor vehicle crash or another incident.",
     "also_called": ["police accident report", "accident report", "crash report"],
     "fields": [
         FIELD("report_number", "Report number", example="2026-000123"),
         FIELD("police_department", "Police department", example="Example Township Police"),
         FIELD("accident_date", "Date of accident", "date", example="11/03/2026"),
         FIELD("accident_time", "Time of accident", example="5:40 PM"),
         FIELD("location", "Location", example="Main Street and 2nd Avenue, Example Township, NJ"),
         FIELD("officer", "Officer", hint="Name and badge number", example="Ofc. A. Example, badge 000"),
         FIELD("other_driver", "Other driver", hint="The other driver's name", example="John Placeholder"),
         FIELD("other_insurance", "Other driver's insurance", hint="Company and policy number", example="Example Casualty, 000-11-222"),
         FIELD("injuries", "Injuries reported", "long_text", hint="Who was hurt and how, as the report says it",
               example="Driver 1 reported neck pain."),
         FIELD("summary", "What happened", "long_text", hint="Two or three sentences, only what the report says",
               example="Vehicle 2 struck vehicle 1 from behind at a red light."),
     ]},
    {"key": "accident_photos", "name": "Photos of the accident", "description": "Photos of the vehicles or the place of the accident.",
     "also_called": [], "fields": []},
    {"key": "injury_photos", "name": "Photos of injuries", "description": "Photos of the person's injuries.",
     "also_called": [], "fields": []},
    {"key": "medical_bills", "name": "Medical bills", "description": "Bills from doctors, hospitals or therapists.",
     "also_called": [], "fields": []},
]


def upgrade() -> None:
    types = op.create_table(
        "document_types",
        sa.Column("key", sa.String(), primary_key=True),
        sa.Column("name", sa.String(), nullable=False),
        sa.Column("description", sa.String(), nullable=True),
        sa.Column("also_called", sa.JSON(), nullable=True),
        sa.Column("fields", sa.JSON(), nullable=True),
        sa.Column("position", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("archived_at", sa.DateTime(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.Column("updated_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
    )
    op.bulk_insert(types, [dict(row, position=i) for i, row in enumerate(STARTING_LIST)])
    settings = sa.table("app_settings", sa.column("key", sa.String), sa.column("value", sa.String),
                        sa.column("updated_at", sa.DateTime))
    op.bulk_insert(settings, [{"key": "document_types_seeded", "value": "yes",
                               "updated_at": datetime.datetime.now(datetime.timezone.utc).replace(tzinfo=None)}])


def downgrade() -> None:
    op.execute("DELETE FROM app_settings WHERE key = 'document_types_seeded'")
    op.drop_table("document_types")
