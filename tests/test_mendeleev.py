import numpy as np
import pytest
from mendeleev.fetch import fetch_ionization_energies
from mendeleev.mendeleev import deltaN, element, isotope


def test_deltaN():
    assert isinstance(deltaN("H", "O"), float)
    assert isinstance(deltaN("Na", "Cl"), float)
    assert isinstance(deltaN(11, 17), float)


def test_deltaN_sign_symmetry():
    assert deltaN("O", "H") == pytest.approx(-deltaN("H", "O"))


def test_deltaN_charged():
    # charge1=1 needs IE1 and IE2 of O (both present); H stays neutral
    assert isinstance(deltaN("O", "H", charge1=1), float)


def test_deltaN_missing_hardness_returns_none():
    # Ne has no stored electron affinity, so its hardness is undefined
    assert deltaN("H", "Ne") is None


def test_deltaN_missing_is_zero_false():
    # With missingIsZero=False chi(Ne) = IE1/2 (missing EA treated as zero),
    # but deltaN is still None because Ne's hardness is undefined (missing EA)
    assert deltaN("H", "Ne", missingIsZero=False) is None


def test_deltaN_missing_is_zero_default_matches_true():
    assert deltaN("H", "Ne") == deltaN("H", "Ne", missingIsZero=True)


@pytest.mark.parametrize("int_type", [np.int32, np.int64, np.uint8])
def test_numpy_integer_identifiers(int_type):
    assert element(int_type(26)).symbol == "Fe"
    assert [e.symbol for e in element([int_type(26), int_type(27)])] == ["Fe", "Co"]
    assert isotope(int_type(26), 56).mass_number == 56
    assert isotope("Fe", int_type(56)).mass_number == 56
    fe = element("Fe")
    assert fe.zeff(int_type(3), "d") == fe.zeff(3, "d")
    assert fe.electronegativity_li_xue(int_type(2)) == fe.electronegativity_li_xue(2)
    assert list(fetch_ionization_energies(int_type(2)).columns) == ["IE2"]
    assert list(fetch_ionization_energies([int_type(2)]).columns) == ["IE2"]
