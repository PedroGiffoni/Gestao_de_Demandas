"""Number activities independently in each board."""

from alembic import op
import sqlalchemy as sa

revision = "0049"
down_revision = "0048"
branch_labels = None
depends_on = None


def task_batch_options():
    bind = op.get_bind()
    if bind.dialect.name != "sqlite":
        return {}
    return {"table_args": tuple(
        sa.CheckConstraint(check["sqltext"])
        for check in sa.inspect(bind).get_check_constraints("tasks")
        if not check["name"]
    )}


def upgrade():
    op.create_table(
        "activity_counters",
        sa.Column("board_id", sa.Integer(), sa.ForeignKey("boards.id"), primary_key=True),
        sa.Column("last_number", sa.Integer(), nullable=False),
    )
    op.add_column("tasks", sa.Column("activity_number", sa.Integer(), nullable=True))
    op.execute("""
        WITH numbered AS (
            SELECT id, ROW_NUMBER() OVER (PARTITION BY board_id ORDER BY id) AS number
            FROM tasks
        )
        UPDATE tasks SET activity_number = numbered.number
        FROM numbered WHERE tasks.id = numbered.id
    """)
    op.execute("""
        INSERT INTO activity_counters (board_id, last_number)
        SELECT board_id, MAX(activity_number) FROM tasks GROUP BY board_id
    """)
    with op.batch_alter_table("tasks", **task_batch_options()) as batch:
        batch.alter_column("activity_number", existing_type=sa.Integer(), nullable=False)
        batch.create_index("uq_tasks_board_activity_number", ["board_id", "activity_number"], unique=True)


def downgrade():
    with op.batch_alter_table("tasks", **task_batch_options()) as batch:
        batch.drop_index("uq_tasks_board_activity_number")
        batch.drop_column("activity_number")
    op.drop_table("activity_counters")
