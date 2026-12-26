import pytest

from mendeleev import isotope
from mendeleev.db import get_session
from mendeleev.models import Isotope


def test_get_isotope():
    # Hydrogen
    result = isotope(1, 1)
    assert result.atomic_number == 1
    assert result.mass_number == 1

    result = isotope("H", 3)
    assert result.atomic_number == 1
    assert result.mass_number == 3


def test_isotope_half_life_u():
    from pint import Quantity

    t = isotope("H", 3).half_life_u
    assert isinstance(t, Quantity)
    assert t.magnitude == 12.32
    assert str(t.units) == "year"


def test_isotope_half_life_u_none():
    assert isotope("H", 1).half_life_u is None


def test_isotopes_half_life_units():
    reference_units = (
        None,
        "asec",
        "day",
        "Eyear",
        "Gyear",
        "hour",
        "kyear",
        "minute",
        "msec",
        "Myear",
        "nsec",
        "psec",
        "Pyear",
        "sec",
        "Tyear",
        "usec",
        "year",
        "ysec",
        "Yyear",
        "zsec",
        "Zyear",
    )

    with get_session() as sess:
        units = sess.query(Isotope.half_life_unit).distinct().all()
    units = [u[0] for u in units]
    assert set(units) == set(reference_units)


@pytest.mark.parametrize(
    "mass_number, moment", [(39, 0.0603), (40, -0.0750), (41, 0.0734)]
)
def test_potassium_quadrupole_moments(mass_number, moment):
    """IAEA nuclear moments database, from INDC(NDS)-0833, in barn."""
    assert isotope("K", mass_number).quadrupole_moment == pytest.approx(moment)


def test_silver_109_g_factor():
    """Both stable silver isotopes have negative magnetic moments."""
    assert isotope("Ag", 107).g_factor < 0
    assert isotope("Ag", 109).g_factor == pytest.approx(-0.26102)
