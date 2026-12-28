"""documents read by AI: readings to check, and firm-wide settings

Revision ID: e1f2a3b4c5d6
Revises: d0e1f2a3b4c5
Create Date: 2026-12-16 12:00:00.000000

A requested document can have a template (the list of fields to find in it). When its
files arrive, the chosen AI fills the template in and staff check the result against
the document. Every reading is kept. app_settings holds choices made for the whole
firm, such as which AI reads documents. Nothing existing changes.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "e1f2a3b4c5d6"
down_revision: Union[str, None] = "d0e1f2a3b4c5"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "app_settings",
        sa.Column("key", sa.String(), primary_key=True),
        sa.Column("value", sa.String(), nullable=True),
        sa.Column("updated_at", sa.DateTime(), nullable=True),
        sa.Column("updated_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
    )

    op.add_column("file_request_items", sa.Column("template_key", sa.String(), nullable=True))

    op.create_table(
        "document_readings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("item_id", sa.Integer(), sa.ForeignKey("file_request_items.id"), nullable=False),
        sa.Column("template_key", sa.String(), nullable=False),
        sa.Column("reader", sa.String(), nullable=False),
        sa.Column("model", sa.String(), nullable=True),
        sa.Column("status", sa.String(), nullable=False, server_default="queued"),
        sa.Column("attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("run_after", sa.DateTime(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.Column("file_ids", sa.JSON(), nullable=True),
        sa.Column("matches", sa.Boolean(), nullable=True),
        sa.Column("readable", sa.Boolean(), nullable=True),
        sa.Column("note", sa.String(), nullable=True),
        sa.Column("fields", sa.JSON(), nullable=True),
        sa.Column("error", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=True),
        sa.Column("requested_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
        sa.Column("confirmed_at", sa.DateTime(), nullable=True),
        sa.Column("confirmed_by_user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=True),
    )
    op.create_index("ix_document_readings_id", "document_readings", ["id"])
    op.create_index("ix_document_readings_item_id", "document_readings", ["item_id"])
    op.create_index("ix_document_readings_status", "document_readings", ["status"])


def downgrade() -> None:
    op.drop_table("document_readings")
    with op.batch_alter_table("file_request_items") as batch:
        batch.drop_column("template_key")
    op.drop_table("app_settings")
