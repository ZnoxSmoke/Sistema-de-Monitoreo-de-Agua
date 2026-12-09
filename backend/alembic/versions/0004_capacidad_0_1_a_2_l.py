"""capacidad: ajusta rango de 0.5-6 L a 0.1-2 L

Cambia el CHECK constraint de capacity_l de BETWEEN 0.5 AND 6 a BETWEEN 0.1 AND 2.

Revision ID: 0004_capacidad_0_1_a_2
Revises: 0003_capacidad_estandar
Create Date: 2026-12-08

"""

from collections.abc import Sequence

from alembic import op

revision: str = "0004_capacidad_0_1_a_2"
down_revision: str | Sequence[str] | None = "0003_capacidad_estandar"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.drop_constraint("capacity_range", "container_config", type_="check")
    op.create_check_constraint("capacity_range", "container_config", "capacity_l BETWEEN 0.1 AND 2")


def downgrade() -> None:
    op.drop_constraint("capacity_range", "container_config", type_="check")
    op.create_check_constraint("capacity_range", "container_config", "capacity_l BETWEEN 0.5 AND 6")
