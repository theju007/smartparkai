"""secure QR entry tokens and gate commands

Revision ID: a1b2c3d4e5f6
Revises: 622cce144e59
Create Date: 2026-10-31

Additive migration only. Existing bookings, users, vehicles, slots and
payments are preserved.
"""

from alembic import op
import sqlalchemy as sa


revision = "a1b2c3d4e5f6"
down_revision = "622cce144e59"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "bookings",
        sa.Column("qr_token_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "bookings",
        sa.Column("qr_token_created_at", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "bookings",
        sa.Column("entry_recorded_at", sa.DateTime(), nullable=True),
    )
    op.add_column(
        "bookings",
        sa.Column("entry_method", sa.String(length=10), nullable=True),
    )
    op.create_index(
        "ix_bookings_qr_token_hash",
        "bookings",
        ["qr_token_hash"],
        unique=True,
    )

    op.add_column(
        "entry_logs",
        sa.Column("booking_id", sa.Integer(), nullable=True),
    )
    op.add_column(
        "entry_logs",
        sa.Column("method", sa.String(length=10), nullable=True),
    )
    op.create_index(
        "ix_entry_logs_booking_id",
        "entry_logs",
        ["booking_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_entry_logs_booking_id",
        "entry_logs",
        "bookings",
        ["booking_id"],
        ["id"],
    )

    op.create_table(
        "gate_commands",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("device_id", sa.String(length=50), nullable=False),
        sa.Column("command", sa.String(length=30), nullable=False),
        sa.Column("booking_id", sa.Integer(), nullable=True),
        sa.Column(
            "status",
            sa.Enum(
                "PENDING",
                "SENT",
                "ACKED",
                "FAILED",
                "EXPIRED",
                name="gate_command_status",
            ),
            nullable=False,
        ),
        sa.Column("message", sa.String(length=255), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("delivered_at", sa.DateTime(), nullable=True),
        sa.Column("acked_at", sa.DateTime(), nullable=True),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ["booking_id"],
            ["bookings.id"],
            name="fk_gate_commands_booking_id",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_gate_commands_device_id",
        "gate_commands",
        ["device_id"],
        unique=False,
    )
    op.create_index(
        "ix_gate_commands_booking_id",
        "gate_commands",
        ["booking_id"],
        unique=False,
    )
    op.create_index(
        "ix_gate_commands_status",
        "gate_commands",
        ["status"],
        unique=False,
    )


def downgrade():
    op.drop_index("ix_gate_commands_status", table_name="gate_commands")
    op.drop_index("ix_gate_commands_booking_id", table_name="gate_commands")
    op.drop_index("ix_gate_commands_device_id", table_name="gate_commands")
    op.drop_table("gate_commands")

    op.drop_constraint(
        "fk_entry_logs_booking_id",
        "entry_logs",
        type_="foreignkey",
    )
    op.drop_index("ix_entry_logs_booking_id", table_name="entry_logs")
    op.drop_column("entry_logs", "method")
    op.drop_column("entry_logs", "booking_id")

    op.drop_index("ix_bookings_qr_token_hash", table_name="bookings")
    op.drop_column("bookings", "entry_method")
    op.drop_column("bookings", "entry_recorded_at")
    op.drop_column("bookings", "qr_token_created_at")
    op.drop_column("bookings", "qr_token_hash")
