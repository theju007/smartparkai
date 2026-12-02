"""baseline existing SmartPark AI schema

Revision ID: 622cce144e59
Revises:
Create Date: 2026-10-31

The live MySQL database was already stamped with this revision before the
migration history was added to the repository. This empty baseline lets
Alembic apply later additive migrations without recreating existing tables.
"""

revision = "622cce144e59"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    pass


def downgrade():
    pass
