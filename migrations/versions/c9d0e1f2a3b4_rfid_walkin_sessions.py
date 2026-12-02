"""add RFID walk-in parking sessions

Revision ID: c9d0e1f2a3b4
Revises: b7c8d9e0f1a2
Create Date: 2026-10-31

Additive migration only. Existing users, vehicles and bookings remain intact.
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy import inspect


revision = "c9d0e1f2a3b4"
down_revision = "b7c8d9e0f1a2"
branch_labels = None
depends_on = None


def _inspector():
    return inspect(op.get_bind())


def _has_column(table_name, column_name):
    return any(
        column["name"] == column_name
        for column in _inspector().get_columns(table_name)
    )


def _has_index(table_name, index_name):
    return any(
        index["name"] == index_name
        for index in _inspector().get_indexes(table_name)
    )


def _has_foreign_key(table_name, constraint_name):
    return any(
        foreign_key.get("name") == constraint_name
        for foreign_key in _inspector().get_foreign_keys(table_name)
    )


def upgrade():
    # The first RFID rollout created some objects before the migration was
    # recorded. Keep this migration safe to resume on that database state.
    if not _has_column("vehicles", "rfid_status"):
        op.add_column(
            "vehicles",
            sa.Column(
                "rfid_status",
                sa.String(length=10),
                nullable=False,
                server_default="ACTIVE",
            ),
        )

    if not _inspector().has_table("parking_sessions"):
        op.create_table(
            "parking_sessions",
            sa.Column("id", sa.Integer(), nullable=False),
            sa.Column("vehicle_id", sa.Integer(), nullable=False),
            sa.Column("slot_id", sa.Integer(), nullable=False),
            sa.Column("entry_type", sa.String(length=10), nullable=False),
            sa.Column("status", sa.String(length=20), nullable=False),
            sa.Column("payment_status", sa.String(length=20), nullable=False),
            sa.Column("entry_time", sa.DateTime(), nullable=False),
            sa.Column("exit_time", sa.DateTime(), nullable=True),
            sa.Column("exit_requested_at", sa.DateTime(), nullable=True),
            sa.Column("duration_minutes", sa.Integer(), nullable=True),
            sa.Column("parking_fee", sa.Numeric(10, 2), nullable=True),
            sa.Column("entry_device_id", sa.String(length=50), nullable=True),
            sa.Column("exit_device_id", sa.String(length=50), nullable=True),
            sa.Column("payment_transaction_id", sa.String(length=64), nullable=True),
            sa.Column("created_at", sa.DateTime(), nullable=False),
            sa.ForeignKeyConstraint(
                ["vehicle_id"], ["vehicles.id"], name="fk_sessions_vehicle_id"
            ),
            sa.ForeignKeyConstraint(
                ["slot_id"], ["parking_slots.id"], name="fk_sessions_slot_id"
            ),
            sa.PrimaryKeyConstraint("id"),
        )

    for index_name, column_name in (
        ("ix_parking_sessions_vehicle_id", "vehicle_id"),
        ("ix_parking_sessions_slot_id", "slot_id"),
        ("ix_parking_sessions_status", "status"),
    ):
        if not _has_index("parking_sessions", index_name):
            op.create_index(index_name, "parking_sessions", [column_name], unique=False)

    if not _has_column("entry_logs", "session_id"):
        op.add_column(
            "entry_logs",
            sa.Column("session_id", sa.Integer(), nullable=True),
        )
    if not _has_index("entry_logs", "ix_entry_logs_session_id"):
        op.create_index(
            "ix_entry_logs_session_id", "entry_logs", ["session_id"], unique=False
        )
    if not _has_foreign_key("entry_logs", "fk_entry_logs_session_id"):
        op.create_foreign_key(
            "fk_entry_logs_session_id",
            "entry_logs",
            "parking_sessions",
            ["session_id"],
            ["id"],
        )

    if not _has_column("exit_logs", "session_id"):
        op.add_column(
            "exit_logs",
            sa.Column("session_id", sa.Integer(), nullable=True),
        )
    if not _has_index("exit_logs", "ix_exit_logs_session_id"):
        op.create_index(
            "ix_exit_logs_session_id", "exit_logs", ["session_id"], unique=False
        )
    if not _has_foreign_key("exit_logs", "fk_exit_logs_session_id"):
        op.create_foreign_key(
            "fk_exit_logs_session_id",
            "exit_logs",
            "parking_sessions",
            ["session_id"],
            ["id"],
        )

    if not _has_column("gate_commands", "session_id"):
        op.add_column(
            "gate_commands",
            sa.Column("session_id", sa.Integer(), nullable=True),
        )
    if not _has_index("gate_commands", "ix_gate_commands_session_id"):
        op.create_index(
            "ix_gate_commands_session_id", "gate_commands", ["session_id"], unique=False
        )
    if not _has_foreign_key("gate_commands", "fk_gate_commands_session_id"):
        op.create_foreign_key(
            "fk_gate_commands_session_id",
            "gate_commands",
            "parking_sessions",
            ["session_id"],
            ["id"],
        )


def downgrade():
    op.drop_constraint(
        "fk_gate_commands_session_id",
        "gate_commands",
        type_="foreignkey",
    )
    op.drop_index("ix_gate_commands_session_id", table_name="gate_commands")
    op.drop_column("gate_commands", "session_id")

    op.drop_constraint(
        "fk_exit_logs_session_id",
        "exit_logs",
        type_="foreignkey",
    )
    op.drop_index("ix_exit_logs_session_id", table_name="exit_logs")
    op.drop_column("exit_logs", "session_id")

    op.drop_constraint(
        "fk_entry_logs_session_id",
        "entry_logs",
        type_="foreignkey",
    )
    op.drop_index("ix_entry_logs_session_id", table_name="entry_logs")
    op.drop_column("entry_logs", "session_id")

    op.drop_index(
        "ix_parking_sessions_status", table_name="parking_sessions"
    )
    op.drop_index(
        "ix_parking_sessions_slot_id", table_name="parking_sessions"
    )
    op.drop_index(
        "ix_parking_sessions_vehicle_id", table_name="parking_sessions"
    )
    op.drop_table("parking_sessions")
    op.drop_column("vehicles", "rfid_status")
