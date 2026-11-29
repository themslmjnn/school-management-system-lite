"""16_update_emailtype_enum

Revision ID: 30cd5e618831
Revises: d9a14df1ceb6
Create Date: 2026-11-29 12:16:46.045795

"""

from collections.abc import Sequence

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "30cd5e618831"
down_revision: str | Sequence[str] | None = "d9a14df1ceb6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade schema."""
    op.execute(
        "ALTER TYPE emailtype RENAME VALUE 'EMAIL_CHANGE_CONFIRMATION' TO 'EMAIL_CHANGED_NOTIFICATION'"
    )


def downgrade() -> None:
    """Downgrade schema."""
    op.execute(
        "ALTER TYPE emailtype RENAME VALUE 'EMAIL_CHANGED_NOTIFICATION' TO 'EMAIL_CHANGE_CONFIRMATION'"
    )
