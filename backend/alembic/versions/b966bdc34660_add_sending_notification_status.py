"""add sending notification status

Revision ID: b966bdc34660
Revises: fe8401181e6b
Create Date: 2026-12-04 12:16:54.438653

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b966bdc34660'
down_revision: Union[str, Sequence[str], None] = 'fe8401181e6b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.drop_constraint(
        "ck_notification_status",
        "notifications",
        type_="check"
    )

    op.create_check_constraint(
        "ck_notification_status",
        "notifications",
        "status IN ('PENDING', 'SENDING', 'SENT', 'FAILED')"
    )


def downgrade() -> None:
    op.drop_constraint(
        "ck_notification_status",
        "notifications",
        type_="check"
    )
