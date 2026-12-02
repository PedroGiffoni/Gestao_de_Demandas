"""Add an editable Bloqueio column to each existing board."""

import sqlalchemy as sa
from alembic import op

revision = "0043"
down_revision = "0042"
branch_labels = None
depends_on = None


def upgrade():
    op.execute(sa.text("""
        INSERT INTO kanban_columns
            (board_id, key, title, is_system, category, workflow_order, view_order)
        SELECT b.id, 'custom_blocked', 'Bloqueio', FALSE, 'in_progress',
               COALESCE(MAX(c.workflow_order), 0) + 100,
               COALESCE(MAX(c.view_order), -1) + 1
        FROM boards b
        LEFT JOIN kanban_columns c ON c.board_id = b.id
        WHERE NOT EXISTS (
            SELECT 1 FROM kanban_columns existing
            WHERE existing.board_id = b.id
            AND (existing.key = 'custom_blocked' OR LOWER(TRIM(existing.title)) = 'bloqueio')
        )
        GROUP BY b.id
    """))


def downgrade():
    # Keep user-editable columns and any cards assigned to them.
    pass
