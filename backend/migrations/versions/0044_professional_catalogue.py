"""Add professional profile fields to the supplier catalogue."""

from alembic import op
import sqlalchemy as sa

revision = "0044"
down_revision = "0043"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("suppliers", sa.Column("email", sa.String(254), nullable=True))
    op.add_column("suppliers", sa.Column("seniority", sa.String(80), nullable=True))


def downgrade():
    op.drop_column("suppliers", "seniority")
    op.drop_column("suppliers", "email")
