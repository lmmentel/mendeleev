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


@pytest.mark.parametrize(
    "symbol, mass_number, mode, intensity",
    [
        ("Na", 30, "B-A", 5.5e-5),
        ("Ra", 226, "14C", 2.6e-9),
        ("U", 235, "SF", 7e-9),
        ("U", 238, "SF", 5.44e-5),
        ("U", 238, "2B-", 2.2e-10),
        ("Pu", 240, "SF", 5.796e-6),
    ],
)
def test_decay_mode_small_intensities(symbol, mass_number, mode, intensity):
    """NUBASE2020 gives these intensities (in %) in scientific notation."""
    modes = {m.mode: m.intensity for m in isotope(symbol, mass_number).decay_modes}
    assert modes[mode] == pytest.approx(intensity, abs=0)


@pytest.mark.parametrize(
    "symbol, mass_number, expected",
    [
        ("Li", 11, {"B-n": 86.3, "B-2n": 4.1, "B-3n": 1.9}),
        ("Ar", 31, {"B+2p": 9.0, "B+3p": 0.07, "2p": 0.0006}),
        ("Fe", 45, {"2p": 70.0, "B+2p": 7.8}),
        ("He", 5, {"n": 100.0}),
        ("He", 10, {"2n": 100.0}),
    ],
)
def test_beta_delayed_and_direct_emission(symbol, mass_number, expected):
    """Beta-delayed emission is a different decay mode than direct emission."""
    modes = {m.mode: m.intensity for m in isotope(symbol, mass_number).decay_modes}
    assert {k: v for k, v in modes.items() if k in expected} == expected
    assert not {"2n", "3n", "2p", "3p"} & (modes.keys() - expected.keys())
