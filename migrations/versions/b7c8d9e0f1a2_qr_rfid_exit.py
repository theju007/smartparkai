"""add QR/RFID exit audit fields

Revision ID: b7c8d9e0f1a2
Revises: a1b2c3d4e5f6
Create Date: 2026-10-31

Additive migration only. Existing booking and exit records are preserved.
"""

from alembic import op
import sqlalchemy as sa


revision = "b7c8d9e0f1a2"
down_revision = "a1b2c3d4e5f6"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "bookings",
        sa.Column("exit_recorded_at", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "bookings",
        sa.Column("exit_method", sa.String(length=10), nullable=True),
    )

    op.add_column(
        "exit_logs",
        sa.Column("booking_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "exit_logs",
        sa.Column("method", sa.String(length=10), nullable=True),
    )
    op.add_column(
        "exit_logs",
        sa.Column("duration_minutes", sa.Integer(), nullable=True),
    )
    op.create_index(
        "ix_exit_logs_booking_id",
        "exit_logs",
        ["booking_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_exit_logs_booking_id",
        "exit_logs",
        "bookings",
        ["booking_id"],
        ["id"],
    )


def downgrade():
    op.drop_constraint(
        "fk_exit_logs_booking_id",
        "exit_logs",
        type_="foreignkey",
    )
    op.drop_index("ix_exit_logs_booking_id", table_name="exit_logs")
    op.drop_column("exit_logs", "duration_minutes")
    op.drop_column("exit_logs", "method")
    op.drop_column("exit_logs", "booking_id")
    op.drop_column("bookings", "exit_method")
    op.drop_column("bookings", "exit_recorded_at")
