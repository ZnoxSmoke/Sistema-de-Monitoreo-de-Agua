"""capacidad: el CHECK cubre el perfil banco de pruebas (0.5–6 L)

El rango del perfil activo lo valida la API (`real` 450–2500 L por defecto, `banco`
0.5–6 L). La base solo garantiza que la capacidad esté entre 0.5 y 2500 L.

Revision ID: 0002_capacidad_banco
Revises: 402f5c2e020e
Create Date: 2026-11-29

"""

from collections.abc import Sequence

from alembic import op

revision: str = "0002_capacidad_banco"
down_revision: str | Sequence[str] | None = "402f5c2e020e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("capacity_range", "container_config", type_="check")
    op.create_check_constraint(
        "capacity_range", "container_config", "capacity_l BETWEEN 0.5 AND 2500"
    )


def downgrade() -> None:
    # Falla si existe una configuración del perfil banco (< 450 L): bórrala antes de bajar.
    op.drop_constraint("capacity_range", "container_config", type_="check")
    op.create_check_constraint(
        "capacity_range", "container_config", "capacity_l BETWEEN 450 AND 2500"
    )
