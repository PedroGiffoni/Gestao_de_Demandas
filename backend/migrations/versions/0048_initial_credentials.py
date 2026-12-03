"""Store the initial credential hash for account restoration."""

from alembic import op
import sqlalchemy as sa

revision = "0048"
down_revision = "0047"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("initial_username", sa.String(120), nullable=True))
    op.add_column("users", sa.Column("initial_password_hash", sa.Text(), nullable=True))
    op.execute("UPDATE users SET initial_username = username, initial_password_hash = password_hash")
    op.create_index("uq_users_initial_username", "users", ["initial_username"], unique=True)


def downgrade():
    op.drop_index("uq_users_initial_username", table_name="users")
    op.drop_column("users", "initial_username")
    op.drop_column("users", "initial_password_hash")
