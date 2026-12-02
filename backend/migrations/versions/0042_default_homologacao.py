"""Rename the default review stage to Homologação."""

import sqlalchemy as sa
from alembic import op

revision = "0042"
down_revision = "0041"
branch_labels = None
depends_on = None


def rename_default_review(previous, title):
    columns = sa.table("kanban_columns", sa.column("key"), sa.column("title"))
    op.execute(
        columns.update()
        .where(columns.c.key == "review", columns.c.title == previous)
        .values(title=title)
    )


def upgrade():
    rename_default_review("Em revisão", "Homologação")


def downgrade():
    rename_default_review("Homologação", "Em revisão")
