"""fix quadrupole moments of K-39, K-40, K-41 and the g-factor sign of Ag-109

The stored quadrupole moments of the three potassium isotopes were ten times
too large. The IAEA nuclear moments database recommends +0.0603(6), -0.0750(8)
and +0.0734(7) b, from INDC(NDS)-0833 (Stone2021table).

The magnetic moment of Ag-109 is negative, -0.130547(8) nuclear magnetons in
the same database (spin 1/2). Only the sign of the stored g-factor is changed.

https://www-nds.iaea.org/nuclearmoments/

Revision ID: b7d2e4a8c615
Revises: a1f3c9d27b54
Create Date: 2026-12-25 23:55:00.000000

"""

# revision identifiers, used by Alembic.
revision = "b7d2e4a8c615"
down_revision = "a1f3c9d27b54"
branch_labels = None
depends_on = None

import sqlalchemy as sa
from alembic import op

isotopes = sa.table(
    "isotopes",
    sa.column("atomic_number", sa.Integer),
    sa.column("mass_number", sa.Integer),
    sa.column("g_factor", sa.Float),
    sa.column("quadrupole_moment", sa.Float),
    sa.column("quadrupole_moment_uncertainty", sa.Float),
)

# mass number: (new value, new uncertainty, old value, old uncertainty)
POTASSIUM = {
    39: (0.0603, 0.0006, 0.6029999852180481, 0.006000000052154064),
    40: (-0.0750, 0.0008, -0.75, 0.00800000037997961),
    41: (0.0734, 0.0007, 0.734000027179718, 0.007000000216066837),
}


def _set(atomic_number, mass_number, **values):
    op.execute(
        isotopes.update()
        .where(
            sa.and_(
                isotopes.c.atomic_number == atomic_number,
                isotopes.c.mass_number == mass_number,
            )
        )
        .values(**values)
    )


def upgrade():
    for a, (q, dq, _, _) in POTASSIUM.items():
        _set(19, a, quadrupole_moment=q, quadrupole_moment_uncertainty=dq)
    _set(47, 109, g_factor=-0.26102)


def downgrade():
    for a, (_, _, q, dq) in POTASSIUM.items():
        _set(19, a, quadrupole_moment=q, quadrupole_moment_uncertainty=dq)
    _set(47, 109, g_factor=0.2610200047492981)
