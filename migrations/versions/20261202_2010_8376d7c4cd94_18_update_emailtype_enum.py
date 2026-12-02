"""18_update_emailtype_enum

Revision ID: 8376d7c4cd94
Revises: 71737065293b
Create Date: 2026-12-02 20:10:45.576000

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "8376d7c4cd94"
down_revision: str | Sequence[str] | None = "71737065293b"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute(
        "ALTER TYPE emailtype RENAME VALUE 'SELF_PROFILE_UPDATING' TO 'ACCOUNT_ACTIVATED'"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(
        "ALTER TYPE emailtype RENAME VALUE 'ACCOUNT_ACTIVATED' TO 'SELF_PROFILE_UPDATING'"
    )
