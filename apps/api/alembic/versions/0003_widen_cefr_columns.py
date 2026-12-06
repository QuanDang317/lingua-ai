"""Widen short VARCHAR columns (cefr_equivalent, cefr_estimate, exam_system, exam code, score display) for PostgreSQL compatibility.

Revision ID: 0003_widen_cefr_columns
Revises: 0002_add_generated_exercises
Create Date: 2026-12-06 15:20:00
"""

from alembic import op
import sqlalchemy as sa

revision = "0003_widen_cefr_columns"
down_revision = "0002_add_generated_exercises"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("proficiency_levels") as batch_op:
        batch_op.alter_column(
            "cefr_equivalent",
            existing_type=sa.String(length=20),
            type_=sa.String(length=100),
            existing_nullable=True,
        )
    with op.batch_alter_table("skill_assessments") as batch_op:
        batch_op.alter_column(
            "cefr_estimate",
            existing_type=sa.String(length=20),
            type_=sa.String(length=100),
            existing_nullable=True,
        )
    with op.batch_alter_table("exam_modules") as batch_op:
        batch_op.alter_column(
            "exam_system",
            existing_type=sa.String(length=50),
            type_=sa.String(length=120),
            existing_nullable=False,
        )
        batch_op.alter_column(
            "code",
            existing_type=sa.String(length=60),
            type_=sa.String(length=100),
            existing_nullable=False,
        )
    with op.batch_alter_table("exam_attempts") as batch_op:
        batch_op.alter_column(
            "converted_score_display",
            existing_type=sa.String(length=60),
            type_=sa.String(length=120),
            existing_nullable=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("exam_attempts") as batch_op:
        batch_op.alter_column(
            "converted_score_display",
            existing_type=sa.String(length=120),
            type_=sa.String(length=60),
            existing_nullable=False,
        )
    with op.batch_alter_table("exam_modules") as batch_op:
        batch_op.alter_column(
            "code",
            existing_type=sa.String(length=100),
            type_=sa.String(length=60),
            existing_nullable=False,
        )
        batch_op.alter_column(
            "exam_system",
            existing_type=sa.String(length=120),
            type_=sa.String(length=50),
            existing_nullable=False,
        )
    with op.batch_alter_table("skill_assessments") as batch_op:
        batch_op.alter_column(
            "cefr_estimate",
            existing_type=sa.String(length=100),
            type_=sa.String(length=20),
            existing_nullable=True,
        )
    with op.batch_alter_table("proficiency_levels") as batch_op:
        batch_op.alter_column(
            "cefr_equivalent",
            existing_type=sa.String(length=100),
            type_=sa.String(length=20),
            existing_nullable=True,
        )
