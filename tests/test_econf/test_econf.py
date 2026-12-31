import warnings

import pytest

from mendeleev import element, get_all_elements
from mendeleev.ion import Ion
from mendeleev.econf import (
    ConfigurationModel,
    ElectronicConfiguration,
    Orbital,
    Subshell,
)


def test_parse():
    confs = ["1s", "1s2", "1s2 2s1", "1s2 2s2", "1s2 2s2 2p"]
    ans = ["1s1", "1s2", "1s2 2s1", "1s2 2s2", "1s2 2s2 2p1"]
    for c, a in zip(confs, ans):
        assert str(ElectronicConfiguration(c)) == a


@pytest.mark.parametrize("fmt", ["plain", "compact", "unicode", "latex"])
def test_roundtrip(fmt):
    ec = ElectronicConfiguration("[Xe] 4f14 5d10 6s2 6p4")
    text = ec.to_str(fmt)
    if fmt == "latex":
        assert "^{14}" in text
    assert ElectronicConfiguration(text) == ec


@pytest.mark.parametrize("bad", ["2s3", "1s2 1s1", "xyz", "1p1", "[Ar] [Ne]", "3d11"])
def test_strict(bad):
    with pytest.raises(ValueError):
        ElectronicConfiguration(bad)


def test_non_strict():
    assert ElectronicConfiguration("2s3", strict=False)["2s"].electrons == 3


def test_all_db_strings_parse():
    for elm in get_all_elements():
        ec = elm.ec
        assert ec.ne() == elm.atomic_number


def test_madelung_neutral_count_and_exceptions():
    for z in range(1, 119):
        assert ElectronicConfiguration.from_madelung(z).ne() == z
    assert str(ElectronicConfiguration.from_madelung(24).valence) == "4s2 3d4"


def test_equality_ignores_order_and_immutable():
    a = ElectronicConfiguration("[Ar] 3d10 4s2")
    b = ElectronicConfiguration("[Ar] 4s2 3d10")
    assert a == b and hash(a) == hash(b)
    assert str(a) != str(b)
    with pytest.raises(AttributeError):
        a.foo = 1


def test_collection_protocol():
    ec = ElectronicConfiguration("1s2 2s1")
    assert len(ec) == 2
    assert "2s" in ec and "2p" not in ec
    assert 5 not in ec and None not in ec
    assert ec["2s"] == Subshell(2, Orbital.s, 1)
    assert ec[(1, "s")].is_full
    assert dict(ec.conf) == {(1, "s"): 2, (2, "s"): 1}


def test_largest_core():
    assert ElectronicConfiguration("1s").core is None
    data = [
        ("[He] 2s2", "He"),
        ("[Ne] 3s2 3p2", "Ne"),
        ("[Ar] 3d10 4s2 4p4", "Ar"),
        ("[Kr] 5s2", "Kr"),
        ("[Xe] 4f14 5d10 6s2 6p4", "Xe"),
        ("[Rn] 7s2", "Rn"),
        ("[Og] 8s1", "Og"),
    ]
    for conf, symbol in data:
        assert ElectronicConfiguration(conf).core_symbol == symbol


def test_valence_ordered_and_deprecated_aliases():
    ec = ElectronicConfiguration("[Ar] 3d6 4s2")
    assert str(ec.valence) == "3d6 4s2"
    with pytest.warns(DeprecationWarning):
        assert ec.get_valence() == ec.valence
    with pytest.warns(DeprecationWarning):
        assert ec.get_largest_core()[0] == "Ar"


def test_compact_format():
    assert ElectronicConfiguration("1s2 2s2 2p6 3s1").to_str("compact") == "[Ne] 3s1"


@pytest.mark.parametrize("z", range(1, 119))
def test_nvalence_inference_matches_element(z):
    if z in (71, 103):
        pytest.skip("Lu and Lr are conventionally f-block, inferred as d-block")
    elm = element(z)
    assert elm.ec.nvalence() == elm.nvalence()


def test_shell2int():
    ec = ElectronicConfiguration("[Ne] 3s2 3p4")
    assert ec.shell2int() == [(1, 0, 2), (2, 0, 2), (2, 1, 6), (3, 0, 2), (3, 1, 4)]
    # d and f subshells
    assert element("Fe").ec.shell2int() == [
        (1, 0, 2),
        (2, 0, 2),
        (2, 1, 6),
        (3, 0, 2),
        (3, 1, 6),
        (3, 2, 6),
        (4, 0, 2),
    ]
    gd = element("Gd")
    assert (4, 3, 7) in gd.ec.shell2int()
    assert sum(e for _, _, e in gd.ec.shell2int()) == gd.atomic_number


def test_valence():
    # no core, all electrons are valence
    assert str(ElectronicConfiguration("1s").valence) == "1s1"
    assert str(ElectronicConfiguration("[Ne] 3s2 3p4").valence) == "3s2 3p4"
    # a noble gas is its own core, so the next noble gas below it is removed
    assert str(ElectronicConfiguration("1s2").valence) == "1s2"
    assert str(ElectronicConfiguration("[Ne]").valence) == "2s2 2p6"
    assert element("Kr").ec.valence == ElectronicConfiguration("4s2 3d10 4p6")
    assert element("Rn").ec.valence == ElectronicConfiguration("6s2 4f14 5d10 6p6")


def test_nvalence():
    assert element("Pd").nvalence() == 10
    assert element("Th").nvalence() == 4


def test_hund_spin():
    p4 = Subshell(2, Orbital.p, 4).spin_occupation
    assert (p4.pairs, p4.unpaired) == (1, 2)
    d5 = ElectronicConfiguration("3d5")
    assert d5.unpaired_electrons() == 5 and d5.spin_multiplicity() == 6
    assert ElectronicConfiguration("3d10").unpaired_electrons() == 0
    assert ElectronicConfiguration("4f10").unpaired_electrons() == 4
    assert ElectronicConfiguration("1s2").spin_only_magnetic_moment() == 0


def test_spin_orbitals():
    so = list(ElectronicConfiguration("2p4").spin_orbitals())
    assert len(so) == 4
    assert sum(1 for s in so if s.m_s > 0) == 3


def test_ionize_idealized():
    ec = ElectronicConfiguration("[Ar] 3d6 4s2")
    assert ec.ionize_idealized(2) == ElectronicConfiguration("[Ar] 3d6")
    assert ec.add_electrons_idealized(1) == ElectronicConfiguration("[Ar] 3d7 4s2")
    with pytest.raises(ValueError):
        ec.ionize_idealized(27)


def test_shells():
    ec = ElectronicConfiguration("1s2 2s2 2p6 3s1")
    assert ec.electrons_per_shell() == {"K": 2, "L": 8, "M": 1}
    assert ec.shell(2).is_full and ec.shell(2).capacity == 8


def test_slater_old_and_new_forms():
    ec = element("Fe").ec
    with pytest.warns(DeprecationWarning):
        old = ec.slater_screening(3, "d", True)
    assert old == ec.slater_screening("3d", include_self=True)
    assert ec.slater_screening("4s") == pytest.approx(22.25)
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        element("Fe").zeff(method="slater")


def test_ion_ec():
    fe2 = Ion("Fe", 2)
    assert fe2.ec == ElectronicConfiguration("[Ar] 3d6")
    cr3 = Ion("Cr", 3, model=ConfigurationModel.IDEALIZED)
    assert cr3.ec == ElectronicConfiguration("[Ar] 3d3")
    cl = Ion("Cl", -1, model="idealized")
    assert cl.ec.core_symbol == "Ar" and cl.ec.ne() == 18
    with pytest.raises(LookupError):
        Ion("Cl", -1).ec
    with pytest.raises(ValueError):
        Ion("Fe", 0)
