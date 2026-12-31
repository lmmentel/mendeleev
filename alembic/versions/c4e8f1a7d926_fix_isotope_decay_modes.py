"""fix decay mode intensities and labels lost when importing NUBASE2020

Two parts of the NUBASE2020 entries were dropped when the table was filled:

- the exponent of intensities in scientific notation, e.g. ``SF=5.44e-5`` of
  U-238 was stored as 5.44 (%), 109 rows
- everything before the last number and particle in the label, e.g. ``B-2n=4.1``
  of Li-11 was stored as ``2n``, the label of direct 2-neutron emission, 352 rows
  (3 of them also lost the exponent)

The values below are copied from the NUBASE2020 file,
https://www-nds.iaea.org/amdc/ame2020/nubase_4.mas20.txt (Kondev2021).

Revision ID: c4e8f1a7d926
Revises: b7d2e4a8c615
Create Date: 2026-12-28 12:00:00.000000

"""

# revision identifiers, used by Alembic.
revision = "c4e8f1a7d926"
down_revision = "b7d2e4a8c615"
branch_labels = None
depends_on = None

import sqlalchemy as sa
from alembic import op

isotopes = sa.table(
    "isotopes",
    sa.column("id", sa.Integer),
    sa.column("atomic_number", sa.Integer),
    sa.column("mass_number", sa.Integer),
)

decay_modes = sa.table(
    "isotopedecaymodes",
    sa.column("isotope_id", sa.Integer),
    sa.column("mode", sa.String),
    sa.column("intensity", sa.Float),
)

# (atomic number, mass number, stored mode, intensity in NUBASE2020)
# the old values are the same numbers without the exponent
INTENSITIES = [
    (11, 30, "B-A", "5.5e-5"),
    (25, 48, "B+A", "6e-4"),
    (25, 54, "B-", "0.93e-4"),
    (25, 54, "e+", "1.28e-7"),
    (37, 76, "B+A", "3.8e-7"),
    (38, 76, "B+p", "3.4e-3"),
    (48, 99, "B+A", "1e-4"),
    (53, 113, "A", "3.310e-5"),
    (53, 114, "A", "7.7e-9"),
    (55, 119, "B+A", "2e-6"),
    (55, 120, "B+A", "2.0e-5"),
    (55, 120, "B+p", "7e-6"),
    (55, 122, "B+A", "2e-7"),
    (61, 132, "B+p", "5e-5"),
    (61, 143, "e+", "5.7e-6"),
    (61, 144, "e+", "8e-5"),
    (61, 145, "A", "2.8e-7"),
    (63, 148, "A", "9.4e-7"),
    (64, 149, "A", "4.3e-4"),
    (64, 151, "A", "1.1e-6"),
    (68, 156, "A", "1.2e-5"),
    (69, 157, "A", "7.5e-4"),
    (80, 181, "B+A", "9e-6"),
    (80, 182, "B+p", "1e-5"),
    (81, 182, "B+SF", "3.4e-6"),
    (80, 183, "B+p", "2.6e-4"),
    (78, 186, "A", "1.4e-4"),
    (78, 188, "A", "2.6e-5"),
    (80, 188, "A", "3.7e-5"),
    (79, 189, "A", "3e-5"),
    (79, 190, "A", "1e-6"),
    (83, 190, "B+SF", "6e-6"),
    (82, 194, "A", "7.3e-6"),
    (82, 196, "A", "3e-5"),
    (83, 202, "A", "1e-5"),
    (82, 210, "A", "1.9e-6"),
    (83, 210, "A", "13.2e-5"),
    (84, 215, "B-", "2.3e-4"),
    (88, 216, "EC", "1e-8"),
    (87, 221, "14C", "8.8e-11"),
    (88, 221, "14C", "1.2e-10"),
    (88, 222, "14C", "3.0e-8"),
    (88, 223, "14C", "8.9e-8"),
    (88, 224, "14C", "4.0e-9"),
    (89, 225, "14C", "5.3e-10"),
    (88, 226, "14C", "2.6e-9"),
    (90, 226, "18O", "3.2e-12"),
    (90, 228, "20O", "1.13e-11"),
    (89, 230, "B-SF", "1.2e-6"),
    (90, 230, "SF", "4e-12"),
    (90, 230, "24Ne", "5.8e-11"),
    (92, 230, "22Ne", "4.8e-12"),
    (91, 231, "SF", "3e-10"),
    (91, 231, "24Ne", "13.4e-10"),
    (91, 231, "23F", "9.9e-13"),
    (90, 232, "SF", "1.1e-9"),
    (90, 232, "26Ne", "2.78e-10"),
    (92, 232, "24Ne", "8.9e-10"),
    (92, 232, "SF", "2.7e-12"),
    (92, 232, "28Mg", "5e-12"),
    (92, 233, "SF", "6e-11"),
    (92, 233, "24Ne", "7.2e-11"),
    (92, 233, "28Mg", "1.3e-13"),
    (92, 234, "SF", "1.64e-9"),
    (92, 234, "28Mg", "1.4e-11"),
    (92, 234, "26Ne", "9e-12"),
    (92, 235, "SF", "7e-9"),
    (92, 235, "20Ne", "8e-10"),
    (92, 235, "25Ne", "8e-10"),
    (92, 235, "28Mg", "8e-10"),
    (91, 236, "B-SF", "6e-8"),
    (92, 236, "SF", "9.4e-8"),
    (94, 236, "SF", "1.9e-7"),
    (94, 236, "28Mg", "2e-12"),
    (95, 236, "A", "4.0e-3"),
    (93, 237, "SF", "2e-10"),
    (93, 237, "30Mg", "4e-12"),
    (91, 238, "B-SF", "2.6e-6"),
    (92, 238, "SF", "5.44e-5"),
    (92, 238, "2B-", "2.2e-10"),
    (94, 238, "SF", "1.9e-7"),
    (94, 238, "32Si", "1.4e-14"),
    (94, 238, "30Mg", "6e-15"),
    (95, 238, "A", "1.0e-4"),
    (94, 239, "SF", "3.1e-10"),
    (96, 239, "A", "6.2e-3"),
    (94, 240, "SF", "5.796e-6"),
    (94, 240, "34Si", "1.3e-11"),
    (95, 240, "A", "1.9e-4"),
    (96, 240, "SF", "3.9e-6"),
    (94, 241, "SF", "2.4e-14"),
    (95, 241, "SF", "3.6e-10"),
    (94, 242, "SF", "5.510e-4"),
    (96, 242, "SF", "6.2e-6"),
    (96, 242, "34Si", "1.1e-14"),
    (97, 242, "B+SF", "3e-5"),
    (95, 243, "SF", "3.7e-9"),
    (96, 243, "SF", "5.3e-9"),
    (94, 244, "2B-", "7.3e-9"),
    (96, 244, "SF", "1.37e-4"),
    (96, 245, "SF", "6.1e-7"),
    (98, 246, "SF", "2.4e-4"),
    (99, 248, "B+SF", "3.5e-4"),
    (97, 249, "SF", "47e-9"),
    (98, 249, "SF", "5.0e-7"),
    (99, 253, "SF", "8.7e-6"),
    (99, 254, "B-", "1.74e-4"),
    (99, 254, "SF", "3e-6"),
    (100, 255, "SF", "2.4e-5"),
]

# mode in NUBASE2020: {atomic number: [mass numbers]}
MODES = {
    "B-2n": {
        3: [11],
        4: [14],
        5: [14, 15, 17, 19, 20],
        6: [17, 18, 19, 20, 22],
        7: [18, 20, 21, 22, 23],
        9: [25, 26, 27, 29, 31],
        10: [27, 28, 29, 30, 31, 32, 34],
        11: [29, 30, 31, 32, 33, 34, 35, 37, 39],
        12: [33, 34, 35, 36, 37, 38, 40],
        13: [34, 35, 36, 37, 38, 39, 40, 41, 42, 43],
        14: [37, 39, 40, 41, 42, 43, 44, 45],
        15: [40, 41, 42, 43, 44, 45, 46, 47],
        16: [45, 46, 47, 48, 49],
        17: [46, 47, 48, 49, 50, 51, 52],
        18: [49, 50, 51, 52, 53, 54],
        19: [50, 51, 52, 53, 54, 55, 56, 57, 58, 59],
        20: [54, 55, 56, 57, 58, 59, 60, 61],
        21: [55, 56, 57, 58, 59, 60, 61, 62, 63],
        22: [59, 60, 61, 62, 63, 64, 65],
        23: [60, 61, 62, 63, 64, 65, 66, 67],
        24: [65, 66, 67, 68, 69, 70],
        25: [66, 67, 68, 69, 70, 71, 72],
        26: [69, 71, 72, 73, 74, 75],
        27: [70, 72, 73, 74, 75, 76, 77],
        28: [77, 78, 79, 80],
        29: [78, 79, 80, 81, 82, 83],
        30: [81, 82, 83, 84, 85],
        31: [82, 83, 84, 85, 86, 87],
        32: [85, 87, 88, 89, 90],
        33: [86, 87, 89, 90, 91, 92],
        34: [91, 92, 93, 94, 95],
        35: [92, 93, 94, 95, 96, 97, 98],
        36: [95, 97, 98, 99, 100, 101],
        37: [96, 97, 98, 99, 100, 101, 102, 103, 104],
        38: [103, 104, 105, 106, 107],
        39: [104, 105, 106, 107, 108, 109],
        40: [109, 110, 111, 112, 113],
        41: [108, 110, 111, 112, 113, 114, 115, 116],
        42: [115, 116, 117, 118, 119],
        43: [116, 117, 118, 119, 120, 121, 122],
        44: [114, 119, 121, 122, 123, 124, 125],
        45: [120, 122, 123, 124, 125, 126, 127, 128],
        46: [127, 129, 130, 131],
        47: [128, 130, 131, 132],
        48: [131, 132, 133, 134],
        49: [132, 133, 134, 135, 136, 137],
        50: [135, 136, 137, 138, 139, 140],
        51: [136, 137, 138, 139, 140, 141, 142],
        52: [141, 142, 143, 144, 145],
        53: [140, 142, 143, 144, 145, 146, 147],
        54: [145, 147, 148, 149, 150],
        55: [146, 148, 149, 150, 151],
        56: [153],
        57: [153, 154, 155],
    },
    "B-3n": {
        3: [11],
        5: [17, 19],
        7: [23],
        11: [31],
        27: [77],
    },
    "B-4n": {
        5: [17],
    },
    "B+2p": {
        13: [22],
        14: [22, 23],
        15: [26],
        16: [27],
        18: [31],
        20: [35],
        22: [39],
        24: [43],
        25: [46],
        26: [45, 46],
        27: [50],
        28: [50, 51],
        32: [60],
    },
    "B+3p": {
        18: [31],
        24: [43],
    },
    "24Ne+26Ne": {
        90: [232],
        92: [234],
    },
    "28Mg+30Mg": {
        94: [238],
    },
}

# mode stored instead of the one in NUBASE2020
OLD_MODES = {
    "B-2n": "2n",
    "B-3n": "3n",
    "B-4n": "4n",
    "B+2p": "2p",
    "B+3p": "3p",
    "24Ne+26Ne": "26Ne",
    "28Mg+30Mg": "30Mg",
}

# Ar-31 and Fe-45 also have a direct 2p mode, which was stored correctly.
# These are the intensities of their B+2p modes.
B2P_INTENSITIES = {(18, 31): 9.0, (26, 45): 7.8}


def _update(atomic_number, mass_number, mode, values, intensity=None):
    isotope_id = (
        sa.select(isotopes.c.id)
        .where(
            isotopes.c.atomic_number == atomic_number,
            isotopes.c.mass_number == mass_number,
        )
        .scalar_subquery()
    )
    query = decay_modes.update().where(
        decay_modes.c.isotope_id == isotope_id, decay_modes.c.mode == mode
    )
    if intensity is not None:
        query = query.where(decay_modes.c.intensity == intensity)
    op.execute(query.values(values))


def _rename_modes(old_to_new):
    for new, elements in MODES.items():
        old = OLD_MODES[new]
        source, target = (old, new) if old_to_new else (new, old)
        for z, mass_numbers in elements.items():
            for a in mass_numbers:
                intensity = B2P_INTENSITIES.get((z, a)) if new == "B+2p" else None
                _update(z, a, source, {"mode": target}, intensity)


def upgrade():
    for z, a, mode, intensity in INTENSITIES:
        _update(z, a, mode, {"intensity": float(intensity)})
    _rename_modes(old_to_new=True)


def downgrade():
    _rename_modes(old_to_new=False)
    for z, a, mode, intensity in INTENSITIES:
        _update(z, a, mode, {"intensity": float(intensity.split("e")[0])})
