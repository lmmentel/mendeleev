from mendeleev.econf import ElectronicConfiguration
from mendeleev import element


def test_parse():
    confs = ["1s", "1s2", "1s2 2s1", "1s2 2s2", "1s2 2s2 2p"]
    ans = ["1s1", "1s2", "1s2 2s1", "1s2 2s2", "1s2 2s2 2p1"]
    for c, a in zip(confs, ans):
        ec = ElectronicConfiguration(c)

        assert str(ec) == a


def test_largest_core():
    # test for Hydrogen case (no core)
    ec = ElectronicConfiguration("1s")
    assert ec.get_largest_core() is None

    # test elements with core
    data = [
        ("[He] 2s2", "He"),  # Be
        ("[Ne] 3s2 3p2", "Ne"),  # Si
        ("[Ar] 3d10 4s2 4p4", "Ar"),  # Se
        ("[Kr] 5s2", "Kr"),  # Sr
        ("[Xe] 4f14 5d10 6s2 6p4", "Xe"),  # Po
        ("[Rn] 7s2", "Rn"),
    ]  # Ra

    for refconf, refsymbol in data:
        ec = ElectronicConfiguration(refconf)
        symbol, core = ec.get_largest_core()
        assert refsymbol == symbol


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
    assert str(ElectronicConfiguration("1s").get_valence()) == "1s1"
    assert str(ElectronicConfiguration("[Ne] 3s2 3p4").get_valence()) == "3s2 3p4"
    # a noble gas is its own core, so the next noble gas below it is removed
    assert str(ElectronicConfiguration("1s2").get_valence()) == "1s2"
    assert str(ElectronicConfiguration("[Ne]").get_valence()) == "2s2 2p6"
    assert str(element("Kr").ec.get_valence()) == "4s2 3d10 4p6"
    assert str(element("Rn").ec.get_valence()) == "6s2 4f14 5d10 6p6"


def test_nvalence():
    pd = element("Pd")
    assert pd.nvalence() == 10

    th = element("Th")
    assert th.nvalence() == 4
