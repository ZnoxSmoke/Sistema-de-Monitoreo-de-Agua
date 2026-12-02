"""capacidad: estándar único de 0.5 a 6 L

Se elimina el perfil `real` (450–2500 L): el proyecto trabaja solo con recipientes de
0.5 a 6 L. Si existe una configuración fuera de ese rango, la migración falla y no
cambia nada: corrige o elimina esa configuración desde el setup antes de migrar.

Revision ID: 0003_capacidad_estandar
Revises: 0002_capacidad_banco
Create Date: 2026-12-01

"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003_capacidad_estandar"
down_revision: str | Sequence[str] | None = "0002_capacidad_banco"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("capacity_range", "container_config", type_="check")
    op.create_check_constraint("capacity_range", "container_config", "capacity_l BETWEEN 0.5 AND 6")


def downgrade() -> None:
    op.drop_constraint("capacity_range", "container_config", type_="check")
    op.create_check_constraint(
        "capacity_range", "container_config", "capacity_l BETWEEN 0.5 AND 2500"
    )
