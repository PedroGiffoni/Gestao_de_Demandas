"""Store monthly report metadata on cards."""

import sqlalchemy as sa
from alembic import op

revision = "0045"
down_revision = "0044"
branch_labels = None
depends_on = None


def upgrade():
    for name, length in (("report_os", 100), ("report_project", 200), ("report_service", 200)):
        op.add_column("tasks", sa.Column(name, sa.String(length), nullable=True))


def downgrade():
    for name in ("report_service", "report_project", "report_os"):
        op.drop_column("tasks", name)
