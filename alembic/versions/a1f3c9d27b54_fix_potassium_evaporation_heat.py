"""fix potassium evaporation heat

The stored evaporation heat of K was 2.33 kJ/mol (its heat of fusion), then
79.0 (the old thermal conductivity value moved over). Use the enthalpy of
vaporization from the NIST-JANAF table K-001 (Chase 1998): the liquid -> ideal
gas step at 1039.54 K is H-H(298.15) = 104.410 - 24.854 = 79.556 kJ/mol.

Revision ID: a1f3c9d27b54
Revises: 00d5e4e8fba1
Create Date: 2026-12-25 21:00:00.000000

"""

# revision identifiers, used by Alembic.
revision = "a1f3c9d27b54"
down_revision = "00d5e4e8fba1"
branch_labels = None
depends_on = None

import sqlalchemy as sa
from alembic import op

CITATION = "chase1998janaf"
NEW_VALUE = 79.556
OLD_VALUE = 79.0

elements = sa.table(
    "elements",
    sa.column("atomic_number", sa.Integer),
    sa.column("evaporation_heat", sa.Float),
)
propertymetadata = sa.table(
    "propertymetadata",
    sa.column("attribute_name", sa.String),
    sa.column("class_name", sa.String),
    sa.column("citation_keys", sa.String),
)


def _set(value, citation):
    op.execute(
        elements.update()
        .where(elements.c.atomic_number == 19)
        .values(evaporation_heat=value)
    )
    op.execute(
        propertymetadata.update()
        .where(
            sa.and_(
                propertymetadata.c.attribute_name == "evaporation_heat",
                propertymetadata.c.class_name == "Element",
            )
        )
        .values(citation_keys=citation)
    )


def upgrade():
    _set(NEW_VALUE, CITATION)


def downgrade():
    _set(OLD_VALUE, None)
