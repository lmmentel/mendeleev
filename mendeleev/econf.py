"""
Electronic configurations as typed, immutable domain objects.

The main entry point is :class:`ElectronicConfiguration`, a frozen collection
of :class:`Subshell` objects.  Helper types are :class:`Orbital`,
:class:`Shell`, :class:`SpinOccupation`, :class:`SpinOrbital` and
:class:`ConfigurationModel`.

``ElectronicConfiguration`` itself is pure: it knows nothing about the
database.  Its ``ionize_idealized`` and ``add_electrons_idealized`` methods use
simple idealized rules.  Experimental (NIST) ion configurations are provided by
:class:`mendeleev.ion.Ion` and :meth:`mendeleev.models.Element.ionize`.
"""

from __future__ import annotations

import math
import re
import warnings
from collections import OrderedDict
from dataclasses import dataclass
from enum import IntEnum, StrEnum
from functools import cache, cached_property
from types import MappingProxyType
from collections.abc import Iterable, Iterator, Mapping

SHELLS = ("K", "L", "M", "N", "O", "P", "Q")

_SUPERSCRIPTS = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
_TO_SUPERSCRIPT = str.maketrans("0123456789", "⁰¹²³⁴⁵⁶⁷⁸⁹")
_MAX_N = 10


def _deprecated(old: str, new: str) -> None:
    warnings.warn(
        f"{old} is deprecated, use {new} instead", DeprecationWarning, stacklevel=3
    )


class ConfigurationModel(StrEnum):
    """Which kind of electronic configuration to use for an ion."""

    EXPERIMENTAL = "experimental"
    IDEALIZED = "idealized"


class Orbital(IntEnum):
    """Orbital type, the value is the angular momentum quantum number ``l``."""

    s = 0
    p = 1
    d = 2
    f = 3
    g = 4
    h = 5
    i = 6
    j = 7
    k = 8

    @property
    def l(self) -> int:  # noqa: E743
        return int(self)

    @property
    def label(self) -> str:
        return self.name

    @property
    def degeneracy(self) -> int:
        "Number of spatial orbitals, 2l+1"
        return 2 * int(self) + 1

    @property
    def capacity(self) -> int:
        "Maximum number of electrons in the subshell, 2(2l+1)"
        return 2 * self.degeneracy

    @classmethod
    def from_label(cls, label: str) -> Orbital:
        try:
            return cls[str(label).lower()]
        except KeyError:
            raise ValueError(
                f'wrong subshell label: "{label}", '
                f"should be one of: {', '.join(o.name for o in cls)}"
            ) from None

    @classmethod
    def from_l(cls, l: int) -> Orbital:  # noqa: E741
        try:
            return cls(l)
        except ValueError:
            raise ValueError(f"unsupported angular momentum l={l}") from None


ORBITALS = tuple(o.name for o in Orbital)


@dataclass(frozen=True)
class SpinOccupation:
    """Spin occupation of a subshell under Hund's rule."""

    pairs: int
    alpha: int
    beta: int
    unpaired: int

    def __getitem__(self, key: str) -> int:
        "Dict-style access kept for backwards compatibility"
        if key not in ("pairs", "alpha", "beta", "unpaired"):
            raise KeyError(key)
        return getattr(self, key)


@dataclass(frozen=True)
class SpinOrbital:
    "An occupied spin-orbital"

    n: int
    l: int  # noqa: E741
    m_l: int
    m_s: float


def _coerce_orbital(o: Orbital | str | int) -> Orbital:
    if isinstance(o, Orbital):
        return o
    if isinstance(o, str):
        return Orbital.from_label(o)
    return Orbital.from_l(o)


@dataclass(frozen=True)
class Subshell:
    """A subshell with its occupation, e.g. ``3d6``."""

    n: int
    orbital: Orbital
    electrons: int

    def __post_init__(self):
        object.__setattr__(self, "orbital", _coerce_orbital(self.orbital))
        if self.n < 1:
            raise ValueError(f"principal quantum number must be >= 1, got {self.n}")
        if self.electrons < 0:
            raise ValueError(f"negative occupation: {self.electrons}")

    @classmethod
    def parse(cls, token: str) -> Subshell:
        """
        Parse a token such as ``3d10``, ``4s`` (one electron), ``3d¹⁰`` or
        ``3d^{10}``.
        """
        text = token.translate(_SUPERSCRIPTS)
        text = text.replace("^", "").replace("{", "").replace("}", "")
        m = re.fullmatch(r"(\d+)([A-Za-z])(\d*)", text)
        if not m:
            raise ValueError(f"cannot parse subshell: {token!r}")
        n, o, e = m.groups()
        return cls(int(n), Orbital.from_label(o), int(e) if e else 1)

    @property
    def l(self) -> int:  # noqa: E743
        return int(self.orbital)

    @property
    def label(self) -> str:
        "Subshell label without occupation, e.g. ``3d``"
        return f"{self.n}{self.orbital.label}"

    @property
    def capacity(self) -> int:
        return self.orbital.capacity

    @property
    def is_full(self) -> bool:
        return self.electrons >= self.capacity

    @property
    def vacancies(self) -> int:
        return max(0, self.capacity - self.electrons)

    @property
    def madelung_key(self) -> tuple[int, int]:
        "Sort key of the Madelung (n+l) filling order"
        return (self.n + self.l, self.n)

    @property
    def spin_occupation(self) -> SpinOccupation:
        d = self.orbital.degeneracy
        alpha = min(self.electrons, d)
        beta = self.electrons - alpha
        return SpinOccupation(pairs=beta, alpha=alpha, beta=beta, unpaired=alpha - beta)

    def __str__(self) -> str:
        return f"{self.label}{self.electrons}"


@dataclass(frozen=True)
class Shell:
    "All the subshells of a given principal quantum number (derived view)"

    n: int
    subshells: tuple[Subshell, ...]

    @property
    def label(self) -> str:
        "Spectroscopic label (K, L, ...), falls back to ``str(n)``"
        return SHELLS[self.n - 1] if self.n <= len(SHELLS) else str(self.n)

    @property
    def capacity(self) -> int:
        return 2 * self.n**2

    @property
    def electrons(self) -> int:
        return sum(s.electrons for s in self.subshells)

    @property
    def is_full(self) -> bool:
        return self.electrons >= self.capacity


def _madelung_order(max_n: int = _MAX_N) -> list[tuple[int, Orbital]]:
    pairs = [
        (n, Orbital(l))
        for n in range(1, max_n + 1)
        for l in range(min(n, len(Orbital)))  # noqa: E741
    ]
    return sorted(pairs, key=lambda p: (p[0] + int(p[1]), p[0]))


def get_l(subshell: str) -> int:
    "Return the orbital angular momentum quantum number for a given subshell"
    return int(Orbital.from_label(subshell))


def subshell_degeneracy(subshell: str) -> int:
    "Return the degeneracy of a given subshell"
    return Orbital.from_label(subshell).degeneracy


def subshell_capacity(subshell: str) -> int:
    "Return the subshell capacity (max number of electrons)"
    return Orbital.from_label(subshell).capacity


def shell_capacity(shell: str) -> int:
    """
    Return the shell capacity (max number of electrons), :math:`N=2n^{2}`

    Args:
        shell: Shell label, "K", "L", "M", ...
    """
    if shell.upper() in SHELLS:
        return 2 * (SHELLS.index(shell.upper()) + 1) ** 2
    raise ValueError(
        f'wrong shell label: "{shell}", should be one of: {", ".join(SHELLS)}'
    )


def shell_capactity(shell: str) -> int:
    "Deprecated misspelled alias of :func:`shell_capacity`"
    _deprecated("shell_capactity", "shell_capacity")
    return shell_capacity(shell)


_NOBLE_Z = (
    ("He", 2),
    ("Ne", 10),
    ("Ar", 18),
    ("Kr", 36),
    ("Xe", 54),
    ("Rn", 86),
    ("Og", 118),
)
# non-noble-gas cores used in the NIST data
_EXTRA_CORES = {"Cd": "[Kr] 4d10 5s2", "Hg": "[Xe] 4f14 5d10 6s2"}

KeyLike = str | Subshell | tuple[int, str | Orbital]


class ElectronicConfiguration:
    """
    Immutable electronic configuration, a collection of :class:`Subshell`.

    Subshells keep the order they were written in; equality and hashing ignore
    the order.  Construction is strict by default: over-occupied subshells,
    duplicates and unparsable tokens raise ``ValueError``.

    Args:
        conf: string (``"[Ar] 3d6 4s2"``), mapping ``{(n, "d"): e}`` or an
            iterable of :class:`Subshell`
        strict: set to ``False`` to allow unphysical occupations
    """

    noble: OrderedDict[str, str]  # filled in below, legacy table

    def __init__(
        self,
        conf: None | str | Mapping | Iterable[Subshell] = None,
        *,
        strict: bool = True,
    ):
        if conf is None:
            subshells: list[Subshell] = []
        elif isinstance(conf, ElectronicConfiguration):
            subshells = list(conf)
        elif isinstance(conf, str):
            subshells = self._parse(conf)
        elif isinstance(conf, Mapping):
            subshells = [Subshell(*self._key(k), int(v)) for k, v in conf.items()]
        else:
            subshells = list(conf)
            if not all(isinstance(s, Subshell) for s in subshells):
                raise ValueError("expected an iterable of Subshell objects")
        object.__setattr__(self, "_subshells", self._normalise(subshells, strict))

    # -- construction -----------------------------------------------------

    @staticmethod
    def _key(key: KeyLike) -> tuple[int, Orbital]:
        if isinstance(key, Subshell):
            return key.n, key.orbital
        if isinstance(key, str):
            m = re.fullmatch(r"(\d+)([A-Za-z])", key)
            if not m:
                raise ValueError(f"cannot parse subshell label: {key!r}")
            return int(m.group(1)), Orbital.from_label(m.group(2))
        n, o = key
        return int(n), _coerce_orbital(o)

    @classmethod
    def _parse(cls, string: str, separator: str | None = None) -> list[Subshell]:
        tokens = string.split(separator) if separator else string.split()
        tokens = [t for t in tokens if t]
        out: list[Subshell] = []
        for i, tok in enumerate(tokens):
            m = re.fullmatch(r"\[([A-Z][a-z]*)\]", tok)
            if m:
                if i != 0:
                    raise ValueError(f"core {tok} is only allowed first: {string!r}")
                out.extend(_core_subshells(m.group(1)))
            else:
                out.append(Subshell.parse(tok))
        return out

    @staticmethod
    def _normalise(subshells: list[Subshell], strict: bool) -> tuple[Subshell, ...]:
        merged: dict[tuple[int, Orbital], int] = {}
        for s in subshells:
            key = (s.n, s.orbital)
            if key in merged:
                if strict:
                    raise ValueError(f"duplicate subshell: {s.label}")
                merged[key] += s.electrons
            else:
                merged[key] = s.electrons
        out = []
        for (n, o), e in merged.items():
            if strict:
                if int(o) >= n:
                    raise ValueError(f"invalid subshell: {n}{o.label} (l >= n)")
                if e > o.capacity:
                    raise ValueError(
                        f"too many electrons in {n}{o.label}: {e} > {o.capacity}"
                    )
            if e > 0:
                out.append(Subshell(n, o, e))
        return tuple(out)

    @classmethod
    def from_string(
        cls, string: str, *, strict: bool = True, separator: str | None = None
    ) -> ElectronicConfiguration:
        "Parse a string, optionally with a custom subshell separator (e.g. ``'.'``)"
        return cls(cls._parse(string, separator), strict=strict)

    @classmethod
    def from_dict(
        cls, conf: Mapping, *, strict: bool = True
    ) -> ElectronicConfiguration:
        "Build from ``{(n, orbital): electrons}`` or ``{'3d': electrons}``"
        return cls(
            [Subshell(*cls._key(k), int(v)) for k, v in conf.items()], strict=strict
        )

    @classmethod
    def from_madelung(cls, atomic_number: int) -> ElectronicConfiguration:
        """
        Idealized ground state configuration of a neutral atom, filling
        subshells strictly in Madelung order (no exceptions such as Cr or Cu).
        """
        return cls._madelung_fill(atomic_number)

    @classmethod
    def _madelung_fill(
        cls, count: int, start: ElectronicConfiguration | None = None
    ) -> ElectronicConfiguration:
        if count < 0:
            raise ValueError(f"number of electrons must be >= 0, got {count}")
        occ: dict[tuple[int, Orbital], int] = {}
        if start is not None:
            occ.update({(s.n, s.orbital): s.electrons for s in start})
        remaining = count
        for n, o in _madelung_order():
            if remaining == 0:
                break
            take = min(remaining, o.capacity - occ.get((n, o), 0))
            if take > 0:
                occ[(n, o)] = occ.get((n, o), 0) + take
                remaining -= take
        if remaining:
            raise ValueError("too many electrons")
        return cls([Subshell(n, o, e) for (n, o), e in occ.items()])

    # -- immutability and collection protocol -----------------------------

    def __setattr__(self, name, value):
        raise AttributeError("ElectronicConfiguration is immutable")

    def __iter__(self) -> Iterator[Subshell]:
        return iter(self._subshells)

    def __len__(self) -> int:
        return len(self._subshells)

    def get(self, key: KeyLike, default=None):
        try:
            return self[key]
        except KeyError:
            return default

    def __getitem__(self, key: KeyLike) -> Subshell:
        n, o = self._key(key)
        for s in self._subshells:
            if s.n == n and s.orbital == o:
                return s
        raise KeyError(key)

    def __contains__(self, key) -> bool:
        try:
            self[key]
        except (KeyError, ValueError):
            return False
        return True

    def __eq__(self, other) -> bool:
        if not isinstance(other, ElectronicConfiguration):
            return NotImplemented
        return frozenset(self._subshells) == frozenset(other._subshells)

    def __hash__(self) -> int:
        return hash(frozenset(self._subshells))

    # -- views --------------------------------------------------------------

    @property
    def conf(self) -> Mapping[tuple[int, str], int]:
        "Read-only mapping ``{(n, 'd'): electrons}``"
        return MappingProxyType(
            OrderedDict(((s.n, s.orbital.label), s.electrons) for s in self)
        )

    @property
    def shells(self) -> tuple[Shell, ...]:
        "Derived :class:`Shell` views, ordered by ``n``"
        ns = sorted({s.n for s in self})
        return tuple(Shell(n, tuple(s for s in self if s.n == n)) for n in ns)

    def shell(self, n: int) -> Shell:
        for sh in self.shells:
            if sh.n == n:
                return sh
        raise KeyError(n)

    def sorted(self, order: str = "aufbau") -> ElectronicConfiguration:
        """
        Return a reordered configuration, ``order`` is ``"aufbau"``
        (Madelung, ``n+l``) or ``"shell"`` (by ``n`` then ``l``).
        """
        if order == "aufbau":
            key = lambda s: s.madelung_key  # noqa: E731
        elif order == "shell":
            key = lambda s: (s.n, s.l)  # noqa: E731
        else:
            raise ValueError(f"wrong <order>: {order}")
        return ElectronicConfiguration(sorted(self._subshells, key=key))

    # -- core and valence ---------------------------------------------------

    @cached_property
    def _core_info(self) -> tuple[str, ElectronicConfiguration] | None:
        have = {(s.n, s.orbital): s.electrons for s in self}
        for symbol, _ in reversed(_NOBLE_Z):
            core = _noble_core(symbol)
            if all(have.get((s.n, s.orbital)) == s.electrons for s in core):
                return symbol, core
        return None

    @property
    def core(self) -> ElectronicConfiguration | None:
        "Largest noble gas core contained in the configuration or ``None``"
        return self._core_info[1] if self._core_info else None

    @property
    def core_symbol(self) -> str | None:
        return self._core_info[0] if self._core_info else None

    @property
    def valence(self) -> ElectronicConfiguration:
        """
        The configuration with the largest noble gas core removed.

        A noble gas is not its own core: the next smaller noble gas is removed
        instead, so ``Kr`` has valence ``4s2 3d10 4p6``. Without a core the
        whole configuration is valence.
        """
        have = {(s.n, s.orbital): s.electrons for s in self}
        for symbol, _ in reversed(_NOBLE_Z):
            core = _noble_core(symbol)
            keys = {(s.n, s.orbital) for s in core}
            if len(keys) < len(have) or (
                len(keys) == len(have) and core.ne() < self.ne()
            ):
                if all(have.get((s.n, s.orbital)) == s.electrons for s in core):
                    return ElectronicConfiguration(
                        [s for s in self if (s.n, s.orbital) not in keys]
                    )
        return self

    def get_largest_core(self) -> tuple[str, ElectronicConfiguration] | None:
        "Deprecated, use :attr:`core` and :attr:`core_symbol`"
        _deprecated("get_largest_core", "core / core_symbol")
        return self._core_info

    def get_valence(self) -> ElectronicConfiguration:
        "Deprecated, use :attr:`valence`"
        _deprecated("get_valence", "valence")
        return self.valence

    def sort(self, inplace: bool = True) -> ElectronicConfiguration:
        "Deprecated, configurations are immutable: returns a new sorted one"
        _deprecated("sort", "sorted")
        return self.sorted("aufbau")

    # -- counting -------------------------------------------------------------

    def ne(self) -> int:
        "Number of electrons"
        return sum(s.electrons for s in self)

    def max_n(self) -> int:
        "Largest principal quantum number"
        return max((s.n for s in self), default=0)

    def max_l(self, n: int) -> str:
        "Label of the largest orbital type occupied in shell ``n``"
        return Orbital(max(s.l for s in self if s.n == n)).label

    def electrons_per_shell(self) -> dict[str, int]:
        "Number of electrons per shell label, e.g. ``{'K': 2, 'L': 8}``"
        return {sh.label: sh.electrons for sh in self.shells}

    def shell2int(self) -> list[tuple[int, int, int]]:
        "Deprecated, iterate over the subshells instead"
        _deprecated("shell2int", "iteration over subshells")
        return [(s.n, s.l, s.electrons) for s in self]

    def last_subshell(self, wrt: str = "order") -> Subshell:
        "Return the last subshell in written (``order``) or Madelung (``aufbau``) order"
        if not self._subshells:
            raise ValueError("empty configuration")
        if wrt.lower() == "order":
            return self._subshells[-1]
        if wrt.lower() == "aufbau":
            return max(self._subshells, key=lambda s: s.madelung_key)
        raise ValueError(f"wrong <wrt>: {wrt}")

    def nvalence(
        self,
        block: str | None = None,
        period: int | None = None,
        method: str | None = None,
    ) -> int:
        """
        Number of valence electrons.

        ``block`` and ``period`` are inferred when not given: the block is the
        orbital of the last subshell in Madelung order (``f`` if an f subshell
        is partially filled; Lu and Lr are therefore treated as d-block) and the period is that of
        the noble gas core plus one.
        """
        if block is None:
            block = self.last_subshell("aufbau").orbital.label
            # a partially filled f subshell makes it an f-block configuration
            if block == "d" and any(
                s.orbital == Orbital.f and not s.is_full for s in self
            ):
                block = "f"
        if period is None:
            symbols = [s for s, _ in _NOBLE_Z]
            period = (
                1 if self.core_symbol is None else symbols.index(self.core_symbol) + 2
            )

        def occ(n: int, o: str) -> int:
            s = self.get((n, o))
            return s.electrons if s else 0

        if block in {"s", "p"}:
            return sum(s.electrons for s in self if s.n == self.max_n())
        if block == "d":
            if method == "simple":
                return 2
            return occ(period, "s") + occ(period - 1, "d")
        if block == "f":
            if method == "simple":
                return 2
            return (
                occ(period, "s")
                + occ(period, "p")
                + occ(period - 1, "d")
                + occ(period - 2, "f")
            )
        raise ValueError(f"Cannot process block: {block}")

    # -- spin -------------------------------------------------------------------

    def spin_occupations(self) -> OrderedDict[tuple[int, str], SpinOccupation]:
        "Spin occupation of each subshell keyed by ``(n, label)``"
        return OrderedDict(((s.n, s.orbital.label), s.spin_occupation) for s in self)

    def unpaired_electrons(self) -> int:
        return sum(s.spin_occupation.unpaired for s in self)

    def spin_multiplicity(self) -> int:
        "Spin multiplicity 2S+1 from the number of unpaired electrons"
        return self.unpaired_electrons() + 1

    def spin_only_magnetic_moment(self) -> float:
        "Magnetic moment (Bohr magnetons) from electron spin only"
        ue = self.unpaired_electrons()
        return math.sqrt(ue * (ue + 2))

    def spin_orbitals(self) -> Iterator[SpinOrbital]:
        """
        Occupied spin-orbitals under Hund's filling, ordered by subshell,
        then ``m_l`` from ``-l`` to ``l``, alpha before beta.
        """
        for s in self:
            so = s.spin_occupation
            for i, m_l in enumerate(range(-s.l, s.l + 1)):
                if i < so.alpha:
                    yield SpinOrbital(s.n, s.l, m_l, 0.5)
                if i < so.beta:
                    yield SpinOrbital(s.n, s.l, m_l, -0.5)

    # -- ions ---------------------------------------------------------------------

    def ionize_idealized(self, n: int = 1) -> ElectronicConfiguration:
        """
        Remove ``n`` electrons, always from the occupied subshell with the
        highest ``n`` and then the highest ``l`` (idealized rule).
        """
        if n < 0:
            raise ValueError("n must be >= 0, use add_electrons_idealized")
        if n > self.ne():
            raise ValueError("Cannot ionize further, no more electrons!")
        occ = OrderedDict(((s.n, s.orbital), s.electrons) for s in self)
        for _ in range(n):
            key = max(occ, key=lambda k: (k[0], int(k[1])))
            occ[key] -= 1
            if occ[key] == 0:
                del occ[key]
        return ElectronicConfiguration([Subshell(a, b, e) for (a, b), e in occ.items()])

    def add_electrons_idealized(self, n: int = 1) -> ElectronicConfiguration:
        "Add ``n`` electrons into the first non-full subshells in Madelung order"
        return self._madelung_fill(n, start=self)

    # -- output -------------------------------------------------------------------

    def to_str(self, fmt: str = "plain") -> str:
        """
        Format the configuration, ``fmt`` is one of ``plain``, ``compact``
        (noble gas core in brackets), ``latex`` or ``unicode``.
        """
        if fmt not in ("plain", "compact", "latex", "unicode"):
            raise ValueError(f"unknown format: {fmt!r}")
        subshells = list(self)
        head = []
        if fmt == "compact" and self._core_info:
            head = [f"[{self._core_info[0]}]"]
            drop = {(s.n, s.orbital) for s in self._core_info[1]}
            subshells = [s for s in subshells if (s.n, s.orbital) not in drop]

        def one(s: Subshell) -> str:
            if fmt == "latex":
                return f"{s.label}^{{{s.electrons}}}"
            if fmt == "unicode":
                return s.label + str(s.electrons).translate(_TO_SUPERSCRIPT)
            return str(s)

        return " ".join(head + [one(s) for s in subshells])

    def __format__(self, spec: str) -> str:
        return self.to_str(spec or "plain")

    def _repr_latex_(self) -> str:
        return f"${self.to_str('latex')}$"

    def __repr__(self) -> str:
        return f'<ElectronicConfiguration(conf="{self.to_str()}")>'

    def __str__(self) -> str:
        return self.to_str()

    # -- Slater ---------------------------------------------------------------------

    def slater_screening(
        self,
        subshell: str | Subshell | int,
        o: str | None = None,
        alle: bool | None = None,
        *,
        include_self: bool = False,
    ) -> float:
        """
        Screening constant following Slater, J. C. (1930). Atomic Shielding
        Constants. Physical Review, 36(1), 57-64.
        `doi:10.1103/PhysRev.36.57 <http://www.dx.doi.org/10.1103/PhysRev.36.57>`_

        Args:
          subshell: :class:`Subshell` or label such as ``"3d"``
          include_self: use all electrons of the subshell, i.e. calculate the
            screening for an extra electron

        The old ``(n, o, alle)`` call form is deprecated.
        """
        if o is not None or isinstance(subshell, int):
            _deprecated("slater_screening(n, o, alle)", "slater_screening('<n><o>')")
            n, orb = int(subshell), _coerce_orbital(o)
        else:
            n, orb = self._key(subshell)
        if alle is not None:
            include_self = bool(alle)

        ne = 0 if include_self else 1
        coeff = 0.3 if n == 1 else 0.35
        label = orb.label
        if label in {"s", "p"}:
            vale = float(
                sum(s.electrons for s in self if s.n == n and s.l in (0, 1)) - ne
            )
            n1 = sum(s.electrons * 0.85 for s in self if s.n == n - 1)
            n2 = sum(float(s.electrons) for s in self if 1 <= s.n < n - 1)
        elif label in {"d", "f"}:
            vale = float(
                sum(s.electrons for s in self if s.n == n and s.orbital == orb) - ne
            )
            n1 = sum(float(s.electrons) for s in self if s.n == n and s.orbital != orb)
            n2 = sum(float(s.electrons) for s in self if s.n < n)
        else:
            raise ValueError("wrong valence subshell: ", label)
        return n1 + n2 + vale * coeff


@cache
def _noble_core(symbol: str) -> ElectronicConfiguration:
    return ElectronicConfiguration.from_madelung(dict(_NOBLE_Z)[symbol])


def _core_subshells(symbol: str) -> list[Subshell]:
    if symbol in dict(_NOBLE_Z):
        return list(_noble_core(symbol))
    if symbol in _EXTRA_CORES:
        return ElectronicConfiguration._parse(_EXTRA_CORES[symbol])
    raise ValueError(f"unknown core: [{symbol}]")


# legacy table of noble gas cores
ElectronicConfiguration.noble = OrderedDict(
    (s, str(_noble_core(s))) for s, _ in _NOBLE_Z
)


def get_spin_strings(sodict, average: bool = True):
    """
    spin strings as lists

    This should be called for valence only
    """
    alphas = []
    betas = []

    for (n, orb), occ in sodict.items():
        nss = subshell_degeneracy(orb)
        if average:
            alphas.extend([occ["alpha"] / nss] * nss)
            betas.extend([occ["beta"] / nss] * nss)
        else:
            alphas.extend([1.0] * occ["alpha"] + [0.0] * (nss - occ["alpha"]))
            betas.extend([1.0] * occ["beta"] + [0.0] * (nss - occ["beta"]))
    return alphas, betas


def print_spin_occupations(sodict, average=True):
    "Pretty format for the spin occupations"

    alphas = []
    betas = []

    for (n, orb), occ in sodict.items():
        nss = subshell_degeneracy(orb)
        if average:
            fmt = "10.8f"
            a = ", ".join(
                "{0:{fmt}}".format(x, fmt=fmt) for x in [occ["alpha"] / nss] * nss
            )
            b = ", ".join(
                "{0:{fmt}}".format(x, fmt=fmt) for x in [occ["beta"] / nss] * nss
            )
        else:
            a = ", ".join(
                f"{x:3.1f}" for x in [1] * occ["alpha"] + [0] * (nss - occ["alpha"])
            )
            b = ", ".join(
                f"{x:3.1f}" for x in [1] * occ["beta"] + [0] * (nss - occ["beta"])
            )

        alphas.append(a)
        betas.append(b)
        print(f"{orb} alpha: ", a)
        print(f"{orb} beta : ", b)
    return alphas, betas
