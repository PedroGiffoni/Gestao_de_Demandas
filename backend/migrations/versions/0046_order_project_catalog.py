"""Create and populate the work order and project catalog."""

import sqlalchemy as sa
from alembic import op

revision = "0046"
down_revision = "0045"
branch_labels = None
depends_on = None

ORDERS = [
    (1, 'OS 01', 'Mapeamento'),
    (2, 'OS 02', 'Governança de Dados'),
    (3, 'OS 03', 'Capacita Dados'),
    (4, 'OS 04', 'MVP Parceiros de Negócio'),
    (5, 'OS 05', 'Sustentação de BI'),
    (6, 'OS 06', 'Gestão da Estratégia'),
]
PROJECTS = [
    (5, 'CDI'),
    (3, 'Capacita Dados (trilha)'),
    (5, 'Clientes Atendidos'),
    (5, 'Compras Públicas'),
    (5, 'Conecta CAF'),
    (5, 'Diagnóstico UGS'),
    (5, 'Educação Empreendedora'),
    (5, 'FLUIG Jurídico'),
    (5, 'Farol Estratégico'),
    (4, 'Gestão de Documentos'),
    (5, 'Gestão de Iniciativas (UIEO)'),
    (5, 'Gestão de Pessoas e Ponto'),
    (5, 'Governança e Repositório'),
    (5, 'Intranet / HUB de Inteligência'),
    (5, 'Marketing Cloud'),
    (4, 'Mensageria'),
    (5, 'OS Manager'),
    (5, 'PM Canvas'),
    (5, 'Planeja'),
    (5, 'SebraeTec'),
    (5, 'Territórios (plataforma)'),
    (5, 'Visão Territorial'),
]


def upgrade():
    orders = op.create_table(
        "catalog_orders",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("code", sa.String(100), nullable=False, unique=True),
        sa.Column("name", sa.String(160), nullable=False),
    )
    projects = op.create_table(
        "catalog_projects",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("order_id", sa.Integer(), sa.ForeignKey("catalog_orders.id"), nullable=False),
        sa.UniqueConstraint("order_id", "name"),
    )
    op.create_index("ix_catalog_projects_order_id", "catalog_projects", ["order_id"])
    op.bulk_insert(orders, [dict(code=code, name=name) for _, code, name in ORDERS])
    op.bulk_insert(projects, [dict(order_id=order_id, name=name) for order_id, name in PROJECTS])
    op.execute("ALTER TABLE tasks ADD COLUMN project_id INTEGER REFERENCES catalog_projects(id)")
    op.create_index("ix_tasks_project_id", "tasks", ["project_id"])
    op.execute("""
        UPDATE tasks SET project_id = (
            SELECT p.id FROM catalog_projects p
            JOIN catalog_orders o ON o.id = p.order_id
            WHERE p.name = tasks.report_project
              AND (o.code = tasks.report_os OR o.code || ' – ' || o.name = tasks.report_os)
        )
        WHERE report_os IS NOT NULL AND report_project IS NOT NULL
    """)


def downgrade():
    op.drop_index("ix_tasks_project_id", table_name="tasks")
    op.drop_column("tasks", "project_id")
    op.drop_index("ix_catalog_projects_order_id", table_name="catalog_projects")
    op.drop_table("catalog_projects")
    op.drop_table("catalog_orders")
