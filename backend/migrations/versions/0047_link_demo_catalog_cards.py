"""Link the demonstration backlog to the approved work catalog."""

from alembic import op
from sqlalchemy import text

revision = "0047"
down_revision = "0046"
branch_labels = None
depends_on = None

MAPPING = {
    "Observatório de atendimento": "Clientes Atendidos",
    "Radar de carteira": "Visão Territorial",
    "Monitor de qualidade": "Governança e Repositório",
    "Monitor de metas": "Farol Estratégico",
    "Previsão de demanda": "CDI",
}


def upgrade():
    db = op.get_bind()
    for original, project in MAPPING.items():
        identity = db.execute(text("""
            SELECT p.id FROM catalog_projects p JOIN catalog_orders o ON o.id = p.order_id
            WHERE o.code = 'OS 05' AND p.name = :project
        """), {"project": project}).scalar_one()
        db.execute(text("""
            UPDATE tasks
            SET project_id = :identity, report_os = 'OS 05', report_project = :project,
                version = version + 1
            WHERE project_id IS NULL AND report_os = 'Planejamento interno'
              AND report_project = :original AND title LIKE 'Produtos de dados · %'
        """), {"identity": identity, "project": project, "original": original})


def downgrade():
    # Retain confirmed catalog associations if this data-only revision is rolled back.
    pass
