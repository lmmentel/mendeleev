import math
import pytest
from mendeleev import element, get_all_elements, get_attribute_for_all_elements
from mendeleev.db import get_session
from mendeleev.models import Element


SYMBOLS = get_attribute_for_all_elements("symbol")
NAMES = get_attribute_for_all_elements("name")
ELEMENTS = get_all_elements()


@pytest.fixture
def session():
    with get_session() as session:
        yield session


def test_query(session):
    si = session.query(Element).filter(Element.symbol == "Si").one()
    assert si.name == "Silicon"


def test_element():
    si = element("Si")
    assert si.name == "Silicon"


def test_incorrect_element():
    with pytest.raises(ValueError, match="Element not found: si"):
        element("si")


@pytest.mark.parametrize("atomic_number", list(range(1, 119)))
def test_elements_get_by_atomic_number(atomic_number):
    e = element(atomic_number)
    assert e.atomic_number == atomic_number


@pytest.mark.parametrize("symbol", SYMBOLS)
def test_elements_get_by_symbol(symbol):
    e = element(symbol)
    assert e.symbol == symbol


@pytest.mark.parametrize("name", NAMES)
def test_elements_get_by_name(name):
    e = element(name)
    assert e.name == name


@pytest.mark.parametrize("element_obj", ELEMENTS)
def test_elements_str(element_obj):
    str(element_obj)


@pytest.mark.parametrize("element_obj", ELEMENTS)
def test_elements_repr(element_obj):
    repr(element_obj)


@pytest.mark.parametrize("element_obj", ELEMENTS)
def test_isotopes_str(element_obj):
    for i in element_obj.isotopes:
        str(i)
        repr(i)


@pytest.mark.parametrize("element_obj", ELEMENTS)
def test_electrophilicity(element_obj):
    assert isinstance(element_obj.electrophilicity(), (float, type(None)))


@pytest.mark.parametrize("element_obj", ELEMENTS)
def test_hardness(element_obj):
    assert isinstance(element_obj.hardness(), (float, type(None)))


@pytest.mark.parametrize("element_obj", ELEMENTS)
def test_hardness_charge_1(element_obj):
    assert isinstance(element_obj.hardness(charge=1), (float, type(None)))


@pytest.mark.parametrize("element_obj", ELEMENTS)
def test_softness(element_obj):
    assert isinstance(element_obj.softness(), (float, type(None)))


@pytest.mark.parametrize("element_obj", ELEMENTS)
def test_softness_charge_1(element_obj):
    assert isinstance(element_obj.softness(charge=1), (float, type(None)))


@pytest.mark.parametrize("element_obj", ELEMENTS)
def test__eq__(element_obj):
    clone = element(element_obj.symbol)
    assert clone == element_obj


def test__ne__():
    for e1, e2 in zip(ELEMENTS[:-1], ELEMENTS[1:]):
        assert e1 != e2


@pytest.mark.parametrize("element_obj", ELEMENTS)
def test_melting_points_float_or_none(element_obj):
    assert isinstance(element_obj.melting_point, (float, type(None)))


@pytest.mark.parametrize("element_obj", ELEMENTS)
def test_boiling_points_float_or_none(element_obj):
    assert isinstance(element_obj.boiling_point, (float, type(None)))


@pytest.mark.parametrize("element_obj", ELEMENTS)
def test_specific_heat_hybrid_property(element_obj):
    if (
        element_obj.specific_heat is not None
        and element_obj.specific_heat_capacity is not None
    ):
        assert math.isclose(
            element_obj.specific_heat, element_obj.specific_heat_capacity, rel_tol=1e-5
        )


@pytest.mark.parametrize("element_obj", ELEMENTS)
def test_protons(element_obj):
    assert element_obj.protons == element_obj.atomic_number


@pytest.mark.parametrize("element_obj", ELEMENTS)
def test_electrons(element_obj):
    assert element_obj.electrons == element_obj.atomic_number


@pytest.mark.parametrize("element_obj", ELEMENTS)
def test_price_per_kg_float_or_none(element_obj):
    assert isinstance(element_obj.price_per_kg, (float, type(None)))


def test_multiple_allotropes_warning():
    p = element("P")
    with pytest.warns(UserWarning, match=r"check <P\.phase_transitions>"):
        p.boiling_point
    with pytest.warns(UserWarning, match=r"check <P\.phase_transitions>"):
        p.melting_point


def test_potassium_thermal_properties():
    """The three values were stored in each other's columns."""
    k = element("K")
    assert k.fusion_heat == pytest.approx(2.33)
    assert k.evaporation_heat == pytest.approx(79.556)
    assert k.thermal_conductivity == pytest.approx(102.5)


def test_crystal_radius_is_ionic_radius_plus_14_pm():
    """Shannon's two scales differ by 0.14 A for every ion."""
    shift = {"cation": 14.0, "anion": -14.0}
    for e in ELEMENTS:
        for r in e.ionic_radii:
            if (
                r.ionic_radius is None
                or r.crystal_radius is None
                or (e.symbol, r.charge) == ("N", 5)
            ):
                continue
            expected = shift["cation" if r.charge > 0 else "anion"]
            assert r.crystal_radius - r.ionic_radius == pytest.approx(
                expected, abs=0.6
            ), r


def test_corrected_radii():
    assert element("W").vdw_radius_uff == pytest.approx(306.9)
    assert element("Ds").covalent_radius_pyykko_triple == pytest.approx(112.0)
