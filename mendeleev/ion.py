"""Module defining the database models for ions."""

from statistics import mean
from functools import cached_property

from mendeleev import element
from .econf import ConfigurationModel, ElectronicConfiguration
from .models import Element


class Ion:
    """
    Class representating atomic ions
    """

    __element_attributes__ = [
        "atomic_number",
        "block",
        "group",
        "series",
        "period",
        "mass",
        "symbol",
    ]

    def __init__(
        self,
        label: str | int | Element,
        q: int = 1,
        model: str | ConfigurationModel = ConfigurationModel.EXPERIMENTAL,
    ):
        if not isinstance(label, Element):
            label = element(label)
        self._element = label
        self.q = q
        self.model = ConfigurationModel(model)

    @cached_property
    def ec(self) -> ElectronicConfiguration:
        """
        Electronic configuration of the ion.

        With ``model="experimental"`` (default) the NIST ground state is used,
        and :class:`LookupError` is raised when it is not available (e.g.
        anions). With ``model="idealized"`` the configuration is derived from the
        neutral atom: electrons are removed from the highest ``n`` and ``l``, or
        added in Madelung order.
        """
        neutral = self._element.ec
        if self.model is ConfigurationModel.IDEALIZED:
            if self.q > 0:
                return neutral.ionize_idealized(self.q)
            return neutral.add_electrons_idealized(-self.q)

        if self.q > 0:
            for row in self._element._ionization_energies:
                if row.ion_charge == self.q and row.ground_shells:
                    return ElectronicConfiguration.from_string(
                        row.ground_shells, separator="."
                    )
        raise LookupError(
            f"no experimental (NIST) configuration for {self._element.symbol} "
            f"with charge {self.q:+d}; use model='idealized' to derive one"
        )

    @property
    def model(self) -> ConfigurationModel:
        return self._model

    @model.setter
    def model(self, value: str | ConfigurationModel) -> None:
        self._model = ConfigurationModel(value)

    @property
    def q(self) -> int:
        return self._q

    @q.setter
    def q(self, value: int) -> None:
        if value == 0:
            raise ValueError(f"expecting change other than 0, got {value}")
        elif value > self.Z:
            raise ValueError(
                f"ionic charge ({value}) cannot be larger than atomic number ({self.Z})"
            )
        else:
            self._q = int(value)

    @property
    def Z(self) -> int:
        return self._element.atomic_number

    @property
    def charge(self) -> int:
        return self._q

    @property
    def electrons(self) -> int:
        return self.Z - self.q

    @property
    def name(self) -> str:
        sign = "+" if self.charge > 0 else "-"
        return f"{self._element.name} {self.charge}{sign} ion"

    @property
    def ie(self) -> float:
        return self._element.ionenergies[self.q + 1]

    @property
    def ea(self) -> float:
        return self._element.ionenergies[self.q]

    @property
    def radius(self) -> list[float]:
        return [r for r in self._element.ionic_radii if r.charge == self.charge]

    def unicode_ion_symbol(self) -> str:
        """
        Return a unicode string symbol of the ion
        """
        superscripts = {
            "+": "\u207a",
            "-": "\u207b",
            "0": "\u2070",
            "1": "\u00b9",
            "2": "\u00b2",
            "3": "\u00b3",
            "4": "\u2074",
            "5": "\u2075",
            "6": "\u2076",
            "7": "\u2077",
            "8": "\u2078",
            "9": "\u2079",
        }
        table = str.maketrans(superscripts)
        template = "+" if self.charge > 0 else "-"

        if abs(self.charge) != 1:
            template = str(abs(self.charge)) + template

        return self.symbol + template.translate(table)

    def ionic_potential(self, radius_most_reliable: bool = True) -> float:
        """
        Calculate the ionic potential

        Args:
            radius_most_reliable : flag to use the most reliable ionic radius,
                default is `True`

        """

        if radius_most_reliable:
            radius = mean([r.ionic_radius for r in self.radius if r.most_reliable])
        else:
            radius = mean([r.ionic_radius for r in self.radius])
        return self.q / radius

    def __getattr__(self, name):
        if name in Ion.__element_attributes__:
            return getattr(self._element, name)
        else:
            raise AttributeError(
                f"'{name}' is not an attribute of '{self.__class__.__name__}'"
            )

    def __repr__(self) -> str:
        return self.unicode_ion_symbol()
