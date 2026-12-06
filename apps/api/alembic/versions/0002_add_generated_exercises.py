"""Add generated_exercises table for persisted AI-generated exercises.

Revision ID: 0002_add_generated_exercises
Revises: 0001_initial_linguaai_schema
Create Date: 2026-12-06
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "0002_add_generated_exercises"
down_revision: Union[str, None] = "0001_initial_linguaai_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if inspector.has_table("generated_exercises"):
        return

    json_type = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")
    op.create_table(
        "generated_exercises",
        sa.Column("id", sa.String(length=80), nullable=False),
        sa.Column("user_id", sa.Uuid(as_uuid=True), nullable=False),
        sa.Column("language_code", sa.String(length=10), nullable=False),
        sa.Column("skill_type", sa.String(length=20), nullable=False),
        sa.Column("level_code", sa.String(length=60), nullable=False),
        sa.Column("topic", sa.String(length=255), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("payload_json", json_type, nullable=False),
        sa.Column("provider_name", sa.String(length=40), nullable=False, server_default="gemini"),
        sa.Column("model_name", sa.String(length=80), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("completion_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_tokens", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("latency_ms", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_generated_exercises_user_id", "generated_exercises", ["user_id"])
    op.create_index("ix_generated_exercises_language_code", "generated_exercises", ["language_code"])
    op.create_index("ix_generated_exercises_skill_type", "generated_exercises", ["skill_type"])
    op.create_index("ix_generated_exercises_content_hash", "generated_exercises", ["content_hash"])
    op.create_index(
        "ix_generated_exercises_user_skill_lang",
        "generated_exercises",
        ["user_id", "skill_type", "language_code"],
    )


def downgrade() -> None:
    bind = op.get_bind()
    inspector = sa.inspect(bind)
    if not inspector.has_table("generated_exercises"):
        return

    op.drop_index("ix_generated_exercises_user_skill_lang", table_name="generated_exercises")
    op.drop_index("ix_generated_exercises_content_hash", table_name="generated_exercises")
    op.drop_index("ix_generated_exercises_skill_type", table_name="generated_exercises")
    op.drop_index("ix_generated_exercises_language_code", table_name="generated_exercises")
    op.drop_index("ix_generated_exercises_user_id", table_name="generated_exercises")
    op.drop_table("generated_exercises")
