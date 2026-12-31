"""Module defining the database models for elements and related properties."""

from __future__ import annotations

from typing import Any
from sqlalchemy.engine import Row
from collections.abc import Callable
from operator import attrgetter
import enum
from functools import cached_property
import math
from numbers import Integral
import urllib.parse
import warnings

import numpy as np
from pint import UnitRegistry, Quantity
from sqlalchemy import Column, Boolean, Integer, String, Float, ForeignKey, Text, Enum
from sqlalchemy.orm import declarative_base, relationship
from sqlalchemy.ext.associationproxy import association_proxy
from sqlalchemy.ext.hybrid import hybrid_property, hybrid_method
from sqlalchemy.inspection import inspect

from .electronegativity import (
    allred_rochow,
    cottrell_sutton,
    gordy,
    nagle,
    li_xue,
    martynov_batsanov,
    mulliken,
    sanderson,
    interpolate_property,
)
from .db import get_session
from .econf import ORBITALS, ElectronicConfiguration
from .utils import coeffs


__all__ = [
    "Element",
    "Group",
    "IonicRadius",
    "IonizationEnergy",
    "Isotope",
    "IsotopeDecayMode",
    "OxidationState",
    "PhaseTransition",
    "PropertyMetadata",
    "ScatteringFactor",
    "ScreeningConstant",
    "Series",
]


Base = declarative_base()
ureg = UnitRegistry()
ureg.define("USD = [currency]")


class ReprMixin:
    """
    A mixin class that provides a generic __repr__ implementation
    for SQLAlchemy models.
    """

    def __repr__(self) -> str:
        """
        Generate a string representation of the model instance by
        including all its attributes and their values.
        """
        mapper = inspect(self.__class__)
        relations = {m.key: m.mapper.class_.__name__ for m in mapper.relationships}
        attrs = {
            key: value
            for key, value in self.__dict__.items()
            if not key.startswith("_") and key not in relations.keys()
        }
        attrs_str = ", ".join(
            f"{key}={repr(value)}" for key, value in sorted(attrs.items())
        )
        relations_str = ", ".join(
            f"{key}={value}[...]" for key, value in relations.items()
        )
        if relations:
            return f"<{self.__class__.__name__}({attrs_str}, {relations_str})>"
        else:
            return f"<{self.__class__.__name__}({attrs_str})>"


class ValueOrigin(enum.Enum):
    "Options for the origin of the property value."

    STORED = "stored"
    COMPUTED = "computed"


class PropertyMetadata(Base, ReprMixin):
    """Metadata for properties of elements and isotopes.

    Args:
        annotations (str): Additional information about the property.
        attribute_name (str): Name of the attribute of the ORM class.
        category (str): Category of the property.
        citation_keys (str): Comma separated list of citation keys. See references.bib for full bibliography.
        class_name (str): Name of the ORM class.
        column_name (str): Name of the column in the database.
        description (str): Description of the property.
        table_name (str): Name of the table in the database.
        unit (str): Unit of the property.
        value_origin (ValueOrigin): Origin of the value, either stored or computed.
    """

    __tablename__ = "propertymetadata"

    id = Column(Integer, primary_key=True)
    annotations = Column(Text)
    attribute_name = Column(String, nullable=False)
    category = Column(String)
    citation_keys = Column(String)
    class_name = Column(String, nullable=False)
    column_name = Column(String, nullable=True)
    description = Column(Text, nullable=False)
    table_name = Column(String, nullable=True)
    unit = Column(String)
    value_origin = Column(Enum(ValueOrigin), nullable=False)


def fetch_unit_metadata() -> dict[tuple, str]:
    """Fetch unit metadata from the database for all dimensional properties."""
    session = get_session()
    rows = (
        session.query(PropertyMetadata).filter(PropertyMetadata.unit.isnot(None)).all()
    )
    metadata = {(row.class_name, row.attribute_name): row.unit for row in rows}
    session.close()
    return metadata


UNIT_CACHE = fetch_unit_metadata()


class UnitMixin:
    def get_unit(self, attribute_name: str) -> str:
        return UNIT_CACHE.get((self.__class__.__name__, attribute_name))

    def __getattr__(self, name: str) -> Any:
        if name.endswith("_u"):
            attr_name = name[:-2]
            if not hasattr(self, attr_name):
                raise AttributeError(
                    f"'{self.__class__.__name__}' object has no attribute '{attr_name}'"
                )
            unit = self.get_unit(attr_name)
            if unit is None:
                raise AttributeError(
                    f"'{self.__class__.__name__}' has no unit defined for '{attr_name}'"
                )
            value = getattr(self, attr_name)
            if value is None:
                return None
            return value * ureg(unit)
        raise AttributeError(
            f"'{self.__class__.__name__}' object has no attribute '{name}'"
        )


class Element(Base, ReprMixin, UnitMixin):
    """
    Chemical element.

    For full list of available data with references see :ref:`data` and
    :ref:`data acess <data-access>` for documentation on accessing data.

    Args:
        abundance_crust (float): Abundance in the earth's crust in mg/kg
        abundance_sea (float): Abundance in the seas in mg/L
        atomic_number (int): Atomic number
        atomic_radius (float): Atomic radius in pm
        atomic_radius_rahm (float): Atomic radius by Rahm et al. in pm
        atomic_volume (float): Atomic volume in cm3/mol
        atomic_weight (float): Relative atomic weight as the ratio of the average mass of atoms
            of the element to 1/12 of the mass of an atom of 12C
        block (str): Block in periodic table, s, p, d, f
        boiling_point (float): Boiling temperature in K
        c6 (float): C_6 dispersion coefficient in a.u. from X. Chu & A. Dalgarno, J. Chem. Phys.,
            121(9), 4083-4088 (2004) doi:10.1063/1.1779576, and the value for
            Hydrogen was taken from K. T. Tang, J. M. Norbeck and P. R. Certain,
            J. Chem. Phys. 64, 3063 (1976), doi:10.1063/1.432569
        c6_gb (float): C_6 dispersion coefficient in a.u. from Gould, T., & Bučko, T. (2016).
            JCTC, 12(8), 3603-3613. http://doi.org/10.1021/acs.jctc.6b00361
        cas (str): Chemical Abstracts Service identifier
        covalent_radius_bragg (float): Covalent radius in pm from
        covalent_radius_cordero (float): Covalent radius in pm from Cordero, B., Gómez, V., Platero-Prats, A.
            E., Revés, M., Echeverría, J., Cremades, E., … Alvarez, S. (2008).
            Covalent radii revisited. Dalton Transactions, (21), 2832.
            doi:10.1039/b801115j
        covalent_radius_pyykko (float): Single bond covalent radius in pm Pyykkö, P., & Atsumi, M. (2009).
            Molecular Single-Bond Covalent Radii for Elements 1-118.
            Chemistry - A European Journal, 15(1), 186-197.
            doi:10.1002/chem.200800987
        covalent_radius_pyykko_double (float): Double bond covalent radius in pm from P. Pyykkö et al.
        covalent_radius_pyykko_triple (float): Triple bond covalent radius in pm from P. Pyykkö et al.
        cpk_color (str): CPK color of the atom in HEX, see http://jmol.sourceforge.net/jscolors/#color_U
        density (float): Density at 295K in g/cm3
        description (str): Short description of the element
        dipole_polarizability (float): Dipole polarizability in atomic units
        dipole_polarizability_unc (float): Uncertainty of the dipole polarizability
        discoverers (str): The discoverers of the element
        discovery_location (str): The location where the element was discovered
        discovery_year (int): The year the element was discovered
        electron_affinity (float): Electron affinity in eV
        electrophilicity (float): Parr's electrophilicity index
        econf (str): Ground state electron configuration
        en_allen (float): ELectronegativity by Allen
        en_ghosh (float): Electronegativity by Ghosh
        en_miedema (float): Electronegativity by Miedema
        en_mullay (float): Electronegativity by Mullay
        en_pauling (float): Electronegativity by Pauling
        evaporation_heat (float): Evaporation heat in kJ/mol
        fusion_heat (float): Fusion heat in kJ/mol
        gas_basicity (float): Gas basicity
        geochemical_class (str): Geochemical classification of the elements
        glawe_number (int): Glawe number (scale)
        goldschmidt_class (str): Goldschmidt classification of the elements
        group_id (int): Group number
        heat_of_formation (float): Heat of formation in kJ/mol
        inchi (str): International Chemical Identifier
        is_monoisotopic (bool): A flag marking if the element is monoisotopic
        jmol_color (str): Color of the atom as used in Jmol, in HEX,
            see http://jmol.sourceforge.net/jscolors/#color_U
        lattice_constant (float): Lattice constant in ang
        lattice_structure (str): Lattice structure code
        mass (float): Relative atomic mass. Ratio of the average mass of atoms
            of the element to 1/12 of the mass of an atom of 12C
        mendeleev_number (int): Mendeleev number
        melting_point (float): Melting temperature in K
        metallic_radius (float): Single-bond metallic radius or metallic radius, have been
            calculated by Pauling using interatomic distances and an
            equation relating such distances with bond number
        metallic_radius_c12 (float): Metallic radius obtained by Pauling with an assumed number of
            nearest neighbors equal to 12
        molar_heat_capacity (flaot): Molar heat capacity in J/mol K
        molcas_gv_color (str): Color of an atom in HEX from MOLCAS GV http://www.molcas.org/GV/
        name (str): Name in English
        name_origin (str): Origin of the name
        nist_webbook_url (str): URL for the NIST Chemistry WebBook
        period (int): Period in periodic table
        pettifor_number (int): Pettifor scale
        price_per_kg (float): Price per kg in USD
        proton_affinity (float): Proton affinity
        series (int): Index to chemical series
        sources (str): Sources of the element
        specific_heat_capacity (float): Specific heat in J/g K @ 20 C
        symbol (str): Chemical symbol
        thermal_conductivity (float): Thermal conductivity in @/m K @25 C
        uses (str): Uses of the element
        vdw_radius (float): Van der Waals radius in pm from W. M. Haynes, Handbook of Chemistry and
            Physics 95th Edition, CRC Press, New York, 2014, ISBN-10: 1482208679,
            ISBN-13: 978-1482208672.
        vdw_radius_bondi (float): Van der Waals radius according to Bondi in pm
        vdw_radius_truhlar (float): Van der Waals radius according to Truhlar in pm
        vdw_radius_rt (float): Van der Waals radius according to Rowland and Taylor in pm
        vdw_radius_batsanov (float): Van der Waals radius according to Batsanov in pm
        vdw_radius_dreiding (float): Van der Waals radius from the DREIDING force field in pm
        vdw_radius_uff (float): Van der Waals radius from the UFF in pm
        vdw_radius_mm3 (float): Van der Waals radius from MM3 in pm
        oxistates (list): Oxidation states
        ionenergies (dict): Ionization energies in eV
    """

    __tablename__ = "elements"

    abundance_crust = Column(Float)
    abundance_sea = Column(Float)
    atomic_number = Column(Integer, primary_key=True)
    atomic_radius = Column(Float)
    atomic_radius_rahm = Column(Float)
    atomic_weight = Column(Float)
    atomic_weight_uncertainty = Column(Float)
    block = Column(String)
    cas = Column(String)
    covalent_radius_bragg = Column(Float)
    covalent_radius_cordero = Column(Float)
    covalent_radius_pyykko = Column(Float)
    covalent_radius_pyykko_double = Column(Float)
    covalent_radius_pyykko_triple = Column(Float)
    c6 = Column(Float)
    c6_gb = Column(Float)
    cpk_color = Column(String)
    density = Column(Float)
    description = Column(String)
    dipole_polarizability = Column(Float)
    dipole_polarizability_unc = Column(Float)
    discoverers = Column(String)
    discovery_location = Column(String)
    discovery_year = Column(Integer)
    electron_affinity = Column(Float)
    en_allen = Column(Float)
    en_ghosh = Column(Float)
    en_miedema = Column(Float)
    en_mullay = Column(Float)
    en_pauling = Column(Float)
    en_gunnarsson_lundqvist = Column(Float)
    en_robles_bartolotti = Column(Float)
    econf = Column("electronic_configuration", String)
    evaporation_heat = Column(Float)
    fusion_heat = Column(Float)
    gas_basicity = Column(Float)
    geochemical_class = Column(String)
    glawe_number = Column(Integer)
    goldschmidt_class = Column(String)
    group_id = Column(Integer, ForeignKey("groups.group_id"))
    group = relationship("Group", uselist=False, lazy="subquery")
    heat_of_formation = Column(Float)
    is_monoisotopic = Column(Boolean)
    is_radioactive = Column(Boolean)
    jmol_color = Column(String)
    lattice_constant = Column(Float)
    lattice_structure = Column(String)
    mendeleev_number = Column(Integer)
    metallic_radius = Column(Float)
    metallic_radius_c12 = Column(Float)
    miedema_molar_volume = Column(Float)
    miedema_electron_density = Column(Float)
    molar_heat_capacity = Column(Float)
    molcas_gv_color = Column(String)
    name = Column(String)
    name_origin = Column(String)
    period = Column(Integer)
    pettifor_number = Column(Integer)
    price_per_kg = Column(Float)
    proton_affinity = Column(Float)
    series = association_proxy("_series", "name")
    sources = Column(String)
    specific_heat_capacity = Column(Float)
    symbol = Column(String)
    thermal_conductivity = Column(Float)
    uses = Column(String)
    vdw_radius = Column(Float)
    vdw_radius_alvarez = Column(Float)
    vdw_radius_bondi = Column(Float)
    vdw_radius_truhlar = Column(Float)
    vdw_radius_rt = Column(Float)
    vdw_radius_batsanov = Column(Float)
    vdw_radius_dreiding = Column(Float)
    vdw_radius_uff = Column(Float)
    vdw_radius_mm3 = Column(Float)

    # supply risk parameters from https://www.rsc.org/periodic-table/
    political_stability_of_top_producer = Column(Float)
    political_stability_of_top_reserve_holder = Column(Float)
    production_concentration = Column(Float)
    recycling_rate = Column(String)
    relative_supply_risk = Column(Float)
    reserve_distribution = Column(Float)
    substitutability = Column(String)
    top_3_producers = Column(String)
    top_3_reserve_holders = Column(String)

    _series_id = Column("series_id", Integer, ForeignKey("series.id"))
    _ionization_energies = relationship("IonizationEnergy", lazy="subquery")
    _oxidation_states = relationship("OxidationState", lazy="subquery")
    _series = relationship("Series", uselist=False, lazy="subquery")

    ionic_radii = relationship("IonicRadius", lazy="subquery")
    isotopes = relationship("Isotope", lazy="subquery", back_populates="element")
    phase_transitions = relationship("PhaseTransition", lazy="subquery")
    scattering_factors = relationship("ScatteringFactor", lazy="subquery")
    screening_constants = relationship("ScreeningConstant", lazy="subquery")

    @cached_property
    def ec(self) -> ElectronicConfiguration:
        "Ground state electronic configuration as :class:`ElectronicConfiguration`"
        return ElectronicConfiguration(self.econf)

    @hybrid_property
    def atomic_volume(self) -> float:
        "Atomic volume in cm3/mol"
        return self.atomic_weight / self.density

    @hybrid_property
    def specific_heat(self) -> float:
        """Alias for `specific_heat_capacity` for backwards compatibility"""
        return self.specific_heat_capacity

    @hybrid_property
    def ionenergies(self) -> dict[int, float]:
        """
        Return a dict with ionization degree as keys and ionization energies
        in eV as values.
        """
        return {ie.degree: ie.energy for ie in self._ionization_energies}

    @hybrid_property
    def oxistates(self) -> list[int]:
        """Return the main oxidation states as a list of integers"""
        return self.oxidation_states()

    @hybrid_property
    def sconst(self) -> dict[tuple[int, int], float]:
        """
        Return a dict with screening constants with tuples (n, s) as keys and
        screening constants as values"""
        return {(x.n, x.s): x.screening for x in self.screening_constants}

    @hybrid_property
    def inchi(self) -> str:
        """International Chemical Identifier.

        See: https://en.wikipedia.org/wiki/International_Chemical_Identifier
        """
        return f"InchI=1S/{self.symbol}"

    @hybrid_method
    def isotope(self, mass_number: int) -> Isotope:
        """
        Return the isotope with the given atomic mass number.

        Examples:

        >>> from mendeleev import H
        >>> H.isotopes
        [<Isotope(Z=1, A=1, mass=1.00782503190(1), abundance=99.986(8))>,
            <Isotope(Z=1, A=2, mass=2.01410177784(2), abundance=0.015(8))>,
            <Isotope(Z=1, A=3, mass=3.01604928132(8), abundance=None)>,
            <Isotope(Z=1, A=4, mass=4.0264(1), abundance=None)>,
            <Isotope(Z=1, A=5, mass=5.03531(10), abundance=None)>,
            <Isotope(Z=1, A=6, mass=6.0450(3), abundance=None)>,
            <Isotope(Z=1, A=7, mass=7.053(1), abundance=None)>]
        >>> H.isotope(2)
        <Isotope(Z=1, A=2, mass=2.01410177784(2), abundance=0.015(8))>
        """
        selected = next(
            (iso for iso in self.isotopes if iso.mass_number == mass_number), None
        )
        if selected is None:
            raise ValueError(f"No Isotope with mass number {mass_number} found")
        else:
            return selected

    @property
    def boiling_point(self) -> float | None:
        """Proxy for boiling point from the ``PhaseTransition`` object.

        For elements with a single allotrope return the boiling point,
        for elements with multiple allotropes where the boiling points
        are equal return the boiling point, otherwise return None.
        """
        if len(self.phase_transitions) == 1:
            return self.phase_transitions[0].boiling_point
        elif len(self.phase_transitions) == 2:
            bps = [pt.boiling_point for pt in self.phase_transitions]
            if math.isclose(*bps, rel_tol=1e-2):
                return self.phase_transitions[0].boiling_point
            else:
                warnings.warn(
                    f"{self.symbol} has multiple allotropes, "
                    f"check <{self.symbol}.phase_transitions> for details.",
                    UserWarning,
                )
        else:
            return None

    @property
    def melting_point(self) -> float | None:
        """Proxy for melting point from the ``PhaseTransition`` object.

        For elements with a single allotrope return the melting point,
        for elements with multiple allotropes where the melting points
        are equal return the melting point, otherwise return None.
        """
        if len(self.phase_transitions) == 1:
            return self.phase_transitions[0].melting_point
        elif len(self.phase_transitions) == 2:
            mps = [pt.melting_point for pt in self.phase_transitions]
            if math.isclose(*mps, rel_tol=1e-2):
                return self.phase_transitions[0].melting_point
            else:
                warnings.warn(
                    f"{self.symbol} has multiple allotropes, "
                    f"check <{self.symbol}.phase_transitions> for details.",
                    UserWarning,
                )
        else:
            return None

    @property
    def nist_webbook_url(self) -> str:
        """URL for the NIST Chemistry WebBook"""
        nist_root_url = "https://webbook.nist.gov/cgi/inchi/"
        return nist_root_url + urllib.parse.quote(self.inchi)

    @hybrid_property
    def electrons(self) -> int:
        """Return the number of electrons."""
        return self.atomic_number

    @hybrid_property
    def neutrons(self) -> int:
        """
        Return the number of neutrons of the most abundant natural stable
        isotope.
        """
        return self.mass_number - self.protons

    @hybrid_property
    def protons(self) -> int:
        """Return the number of protons."""
        return self.atomic_number

    @hybrid_property
    def mass(self) -> float:
        """
        Alias for ``atomic_weight``.
        """
        return self.atomic_weight

    @hybrid_property
    def mass_number(self) -> int:
        """
        Return the mass number of the most abundant natural stable isotope
        """
        if len(self.isotopes) <= 0:
            return int(self.atomic_weight)

        lwithabu = [i for i in self.isotopes if i.abundance is not None]
        if lwithabu:
            return max(lwithabu, key=attrgetter("abundance")).mass_number
        else:
            return self.isotopes[0].mass_number

    def mass_str(self) -> str:
        """String representation of atomic weight"""

        if self.atomic_weight_uncertainty is None:
            if self.is_radioactive:
                return f"[{self.atomic_weight:.0f}]"
            return f"{self.atomic_weight:.3f}"
        else:
            dec = np.abs(
                np.floor(np.log10(np.abs(self.atomic_weight_uncertainty)))
            ).astype(int)
            dec = min(dec, 5)
            if self.is_radioactive:
                return "[{aw:.{dec}f}]".format(aw=self.atomic_weight, dec=dec)
            return "{aw:.{dec}f}".format(aw=self.atomic_weight, dec=dec)

    @hybrid_property
    def covalent_radius(self) -> float:
        """
        Return the default covalent radius i.e. ``covalent_radius_pyykko``
        """
        return self.covalent_radius_pyykko

    @hybrid_method
    def hardness(self, charge: int = 0) -> float | None:
        r"""
        Return the absolute hardness, calculated as

        Args:
            charge: Charge of the cation for which the hardness will be calculated.
            Default is 0.

        .. math::

           \eta = \frac{IE - EA}{2}

        where:

        - :math:`IE` is the ionization energy,
        - :math:`EA` is the electron affinity

        """
        if charge == 0:
            if (
                self.ionenergies.get(1, None) is not None
                and self.electron_affinity is not None
            ):
                return (self.ionenergies[1] - self.electron_affinity) * 0.5
            else:
                return None
        elif charge > 0:
            if (
                self.ionenergies.get(charge + 1, None) is not None
                and self.ionenergies.get(charge, None) is not None
            ):
                return (self.ionenergies[charge + 1] - self.ionenergies[charge]) * 0.5
            else:
                return None
        else:
            raise ValueError(f"Charge has to be a non-negative integer, got: {charge}")

    @hybrid_method
    def softness(self, charge: int = 0) -> float | None:
        r"""
        Return the absolute softness.

        Args:
            charge: Charge of the cation for which the hardness will be calculated

        .. math::

           S = \frac{1}{2\eta}

        where :

        - :math:`\eta` is the absolute hardness

        """
        eta = self.hardness(charge=charge)
        return None if eta is None else 1.0 / (2.0 * eta)

    def oxidation_states(self, category: str = "main") -> list[int]:
        """
        Utility method for accessing oxidation states.

        Args:
            category (str): Category of oxidation state, Either
                - `main` - for main, most common, oxidataion states
                - `extended` - for less common oxidation states
                - `all` - all oxidation states
        """
        if category not in {"main", "extended", "all"}:
            raise ValueError(
                f"got {category}, but allowed values are: 'main', 'extended', 'all'"
            )

        if category == "all":
            return sorted([o.oxidation_state for o in self._oxidation_states])
        else:
            return sorted(
                [
                    o.oxidation_state
                    for o in self._oxidation_states
                    if o.category == category
                ]
            )

    def zeff(
        self,
        n: int | None = None,
        o: str | None = None,
        method: str = "slater",
        alle: bool = False,
    ) -> float | None:
        """
        Return the effective nuclear charge for ``(n, s)``

        Args:
            method: Method to calculate the screening constant, the choices are

                - `slater`, for Slater's method as in Slater, J. C. (1930).
                    Atomic Shielding Constants. Physical Review, 36(1), 57–64.
                    `doi:10.1103/PhysRev.36.57 <http://www.dx.doi.org/10.1103/PhysRev.36.57>`_
                - `clementi` for values of screening constants from Clementi, E.,
                    & Raimondi, D. L. (1963). Atomic Screening Constants from SCF
                    Functions. The Journal of Chemical Physics, 38(11), 2686.
                    `doi:10.1063/1.1733573 <http://www.dx.doi.org/10.1063/1.1733573>`_
                    and Clementi, E. (1967). Atomic Screening Constants from SCF
                    Functions. II. Atoms with 37 to 86 Electrons. The Journal of
                    Chemical Physics, 47(4), 1300.
                    `doi:10.1063/1.1712084 <http://www.dx.doi.org/10.1063/1.1712084>`_

            n: Principal quantum number

            o: Orbital label, (s, p, d, ...)

            alle: Use all the valence electrons, i.e. calculate screening for an
                extra electron when method='slater', if method='clementi' this
                option is ignored
        """
        # identify the valence s,p vs d,f
        if n is None:
            n = self.ec.max_n()
        elif not isinstance(n, Integral):
            raise ValueError(f"<n> should be an integer, got: {type(n)}")

        if o is None:
            # take the shell with max `l` for a given `n`
            o = self.ec.max_l(n)
        elif o not in ORBITALS:
            raise ValueError(f"<s> should be one of {', '.join(ORBITALS)}")

        if method.lower() == "slater":
            return self.atomic_number - self.ec.slater_screening(
                f"{n}{o}", include_self=alle
            )
        elif method.lower() == "clementi":
            sc = self.sconst.get((n, o), None)
            if sc is None:
                return sc
            else:
                return self.atomic_number - self.sconst.get((n, o), None)
        else:
            raise ValueError('<method> should be one of: "slater", "clementi"')

    def electrophilicity(self) -> float | None:
        r"""
        Calculate electrophilicity index

        .. math::

           \omega = \frac{\mu}{2\eta}
        """
        ip = self.ionenergies.get(1, None)
        ea = self.electron_affinity

        if ip is not None and ea is not None:
            return (ip + ea) ** 2 / (8.0 * (ip - ea))
        else:
            return None

    def electronegativity_scales(self, name: str | None = None) -> Callable | list[str]:
        # sourcery skip: assign-if-exp
        "Available electronegativity scales"

        scales = {
            "allen": self.electronegativity_allen,
            "allred-rochow": self.electronegativity_allred_rochow,
            "cottrell-sutton": self.electronegativity_cottrell_sutton,
            "ghosh": self.electronegativity_ghosh,
            "gordy": self.electronegativity_gordy,
            "gunnarsson-lundqvist": self.electronegativity_gunnarsson_lundqvist,
            "li-xue": self.electronegativity_li_xue,
            "martynov-batsanov": self.electronegativity_martynov_batsanov,
            "miedema": self.electronegativity_miedema,
            "mullay": self.electronegativity_mullay,
            "mulliken": self.electronegativity_mulliken,
            "nagle": self.electronegativity_nagle,
            "pauling": self.electronegativity_pauling,
            "robles-bartolotti": self.electronegativity_robles_bartolotti,
            "sanderson": self.electronegativity_sanderson,
        }

        if name:
            if name in scales:
                return scales[name]
            else:
                raise ValueError(
                    f"scale: '{name}' not found, available scales are: {', '.join(scales.keys())}"
                )

        return list(sorted(scales.keys()))

    def electronegativity(self, scale: str = "pauling", **kwargs) -> float:
        """
        Calculate the electronegativity using one of the methods

        Args:
            scale : Name of the electronegativity scale, one of
            kwargs: keyword arguments that are passed to compute a specific electronegativity

        """
        return self.electronegativity_scales(name=scale)(**kwargs)

    def electronegativity_allen(self) -> float:
        "Allen's electronegativity"
        return self.en_allen

    def electronegativity_allred_rochow(self, radius="covalent_radius_pyykko") -> float:
        "Allred-Rochow's electronegativity"
        return allred_rochow(self.zeff(), getattr(self, radius))

    def electronegativity_cottrell_sutton(
        self, radius="covalent_radius_pyykko"
    ) -> float:
        "Cottrell-Sutton's electronegativity"
        return cottrell_sutton(self.zeff(), getattr(self, radius))

    def electronegativity_gordy(self, radius="covalent_radius_pyykko") -> float:
        "Gordy's electronegativity"
        return gordy(self.zeff(), getattr(self, radius))

    def electronegativity_ghosh(self) -> float:
        "Ghosh's electronegativity"
        return self.en_ghosh

    def electronegativity_gunnarsson_lundqvist(self) -> float:
        "Gunnarsson-Lundqvist's electronegativity"
        return self.en_gunnarsson_lundqvist

    def electronegativity_li_xue(
        self, charge: int = 1, radius: str = "crystal_radius"
    ) -> dict[tuple[str, str], float]:
        """
        Calculate the electronegativity of an atom according to the definition
        of Li and Xue

        Args:
            charge : charge of the ion
            radius : type of radius to be used in the calculation, either
                `crystal_radius` as recommended in the paper or `ionic_radius`

        Returns:
            out (dict): dictionary with electronegativities as values and
                coordination string as keys or tuple of coordination and spin
                if the ion is LS or HS
        """
        if (not isinstance(charge, Integral)) or (charge == 0):
            raise ValueError(f"charge should be a nonzero initeger, got: {charge}")

        if radius not in ["ionic_radius", "crystal_radius"]:
            raise ValueError(
                f"radius: '{radius}' not found, available values are: 'ionic_radius', 'crystal_radius'"
            )

        ie = self.ionenergies.get(charge, None)

        radii = [
            (ir.coordination, ir.spin, getattr(ir, radius))
            for ir in self.ionic_radii
            if ir.charge == charge
        ]

        return {
            (coordination_number, spin): li_xue(ie, crystal_radius, self.ec.max_n())
            for coordination_number, spin, crystal_radius in radii
        }

    def electronegativity_martynov_batsanov(self) -> float:
        # sourcery skip: assign-if-exp
        r"""
        Calculates the electronegativity value according to Martynov and
        Batsanov as the average of the ionization energies of the valence
        electrons

        .. math::

           \chi_{MB} = \sqrt{\frac{1}{n_{v}}\sum^{n_{v}}_{k=1} I_{k}}

        where:

        - :math:`n_{v}` is the number of valence electrons
        - :math:`I_{k}` is the :math:`k` th ionization potential.

        """

        ionenergies = [
            self.ionenergies.get(i, None)
            for i in range(1, self.nvalence(method="simple") + 1)
        ]

        if all(ionenergies):
            return martynov_batsanov(ionenergies)
        else:
            return None

    def electronegativity_miedema(self) -> float:
        "Miedema's electronegativity"
        return self.en_miedema

    def electronegativity_mulliken(
        self,
        charge: int = 0,
        missing_is_zero: bool = False,
    ) -> float:
        r"""
        Return the absolute electronegativity (Mulliken scale).

        Args:
            charge: charge of the ion
            missing_is_zero: if ``True`` treat missing ionization energies and
                electron affinities as zero

        The value of electonegativity is calculated as:

        .. math::

        \chi = \frac{I + A}{2}

        where:

        - :math:`I` is the ionization energy,
        - :math:`A` is the electron affinity
        """

        if charge == 0:
            ip = self.ionenergies.get(1, None)
            ea = self.electron_affinity
        elif charge > 0:
            ip = self.ionenergies.get(charge + 1, None)
            ea = self.ionenergies.get(charge, None)
        else:
            raise ValueError(f"Charge has to be a non-negative integer, got: {charge}")
        return mulliken(ip, ea, missing_is_zero=missing_is_zero)

    def electronegativity_nagle(self) -> float:
        "Nagle's electronegativity"
        if self.dipole_polarizability is not None:
            return nagle(self.nvalence(), self.dipole_polarizability)

    def electronegativity_mullay(self) -> float:
        "Mullay's electronegativity"
        return self.en_mullay

    def electronegativity_pauling(self) -> float:
        "Pauling's electronegativity"
        return self.en_pauling

    def electronegativity_robles_bartolotti(self) -> float:
        "Robles-Bartolotti's electronegativity"
        return self.en_robles_bartolotti

    def electronegativity_sanderson(
        self, radius: str = "covalent_radius_pyykko"
    ) -> float:
        """
        Sanderson's electronegativity

        Args:
            radius : radius to use in the calculation
        """
        results = fetch_by_group(["atomic_number", radius], group=18)
        # transpose rows to list of properties
        atomic_numbers, radii = list(zip(*results))
        noble_gas_radius = interpolate_property(
            self.atomic_number, atomic_numbers, radii
        )
        return sanderson(getattr(self, radius), noble_gas_radius)

    def nvalence(self, method: str | None = None) -> int:
        """
        Return the number of valence electrons
        """
        return self.ec.nvalence(self.block, self.period, method=method)

    def oxides(self) -> list[str]:
        """
        Return a list of possible oxides based on the oxidation number
        """
        oxide_coeffs = [coeffs(ox) for ox in self.oxistates if ox > 0]
        # convert to strings and replace 1 with empty string
        normal_coeffs = [[str(c) if c != 1 else "" for c in t] for t in oxide_coeffs]
        return [f"{self.symbol}{cme}O{co}" for cme, co in normal_coeffs]

    def __hash__(self) -> int:
        """Custom has function to allow comparisons

        This drops allt he nested, related objects since SQLAlchemy use a custom
        unhashable `InstrumentedList`.
        """
        to_drop = [
            "_ionization_energies",
            "_oxidation_states",
            "_sa_instance_state",
            "_series",
            "_series_id",
            "ec",
            "group",
            "ionic_radii",
            "isotopes",
            "screening_constants",
            "phase_transitions",
            "scattering_factors",
        ]
        hashable = [(k, v) for k, v in self.__dict__.items() if k not in to_drop]
        return hash(tuple(sorted(hashable)))

    def __eq__(self, other) -> bool:
        """Overwrite the defalt comparison"""
        return hash(self) == hash(other)

    def __str__(self) -> str:
        return f"{self.atomic_number} {self.symbol} {self.name}"


def fetch_by_group(properties: list[str], group: int = 18) -> list[Row]:
    """
    Get a specified properties for all the elements of a given group.

    Args:
        properties: Attributes of `Element` to retrieve for all group members
        group: Group number to retrieve data for

    Returns:
        result: list of rows with the requested properties for all group members
    """
    if isinstance(properties, str):
        props = [properties]
    else:
        props = properties[:]

    if "atomic_number" not in props:
        props = ["atomic_number"] + props

    session = get_session()
    results = (
        session.query(*[getattr(Element, prop) for prop in props])
        .filter(Element.group_id == group)
        .order_by("atomic_number")
        .all()
    )
    session.close()
    return results


class IonicRadius(Base, ReprMixin, UnitMixin):
    """
    Effective ionic radii and crystal radii in pm retrieved from [1]_.

    .. [1] Shannon, R. D. (1976). Revised effective ionic radii and systematic
       studies of interatomic distances in halides and chalcogenides. Acta
       Crystallographica Section A.
       `doi:10.1107/S0567739476001551 <http://www.dx.doi.org/10.1107/S0567739476001551>`_

    Args:
        atomic_number (int): Atomic number
        charge (int):  Charge of the ion
        econf (str): Electronic configuration of the ion
        coordination (str): Type of coordination
        spin (str): Spin state: HS - high spin, LS - low spin
        crystal_radius (float): Crystal radius in pm
        ionic_radius (float): Ionic radius in pm
        origin (str): Source of the data
        most_reliable (bool): Most reliable value (see reference)
    """

    __tablename__ = "ionicradii"

    id = Column(Integer, primary_key=True)
    atomic_number = Column(Integer, ForeignKey("elements.atomic_number"))
    charge = Column(Integer)
    econf = Column(String)
    coordination = Column(String)
    spin = Column(String)
    crystal_radius = Column(Float)
    ionic_radius = Column(Float)
    origin = Column(String)
    most_reliable = Column(Boolean)

    def __str__(self) -> str:
        out = ["{0}={1:>4d}", "{0}={1:5s}", "{0}={1:>6.3f}", "{0}={1:>6.3f}"]
        keys = ["charge", "coordination", "crystal_radius", "ionic_radius"]
        return ", ".join(o.format(k, getattr(self, k)) for o, k in zip(out, keys))


class IonizationEnergy(Base, ReprMixin, UnitMixin):
    """
    Ionization energies of an element

    Args:
        atomic_number (int): Atomic number
        ionization_energy (float): Ionization energy in eV
        energy (float): alias for `ionization_energy`
        ground_configuration (str): Ground state electronic configuration
        ground_level (str): Term symbol and *J* value for the largest component in the calculated eigenvector of the ground level.
        ground_shells (str): Ground state shells
        ion_charge (int): Charge of the ion, i.e. the degree of ionization with respect to neutral atom
        degree (int): Degree of ionization, equal to `ion_charge + 1`.
        ionized_level (str): Configuration, term, and *J* value corresponding to the ground state of the next ion
        is_semi_empirical (bool): Flag indicating that the energy is determined by interpolation, extrapolation, or other semi-empirical procedure relying on some known experimental values.
        is_theoretical (bool): Flag indicating that the energy have been determined from an ab-initio calculation, or are otherwise not derived from evaluated experimental data
        isoelectonic_sequence (str): Isoelectronic sequence
        references (str): References
        species_name (str): Name of the species
        uncertainty (float): Uncertainty in the ionization energy

    Data parsed from `http://physics.nist.gov/cgi-bin/ASD/ie.pl` on October 19, 2024.
    """

    __tablename__ = "ionizationenergies"

    id = Column(Integer, primary_key=True)
    atomic_number = Column(
        Integer, ForeignKey("elements.atomic_number"), nullable=False
    )
    ground_configuration = Column(String, nullable=True)
    ground_level = Column(String, nullable=True)
    ground_shells = Column(String, nullable=True)
    ion_charge = Column(Integer, nullable=False)
    ionization_energy = Column(Float, nullable=True)
    ionized_level = Column(String, nullable=True)
    is_semi_empirical = Column(Boolean, nullable=True)
    is_theoretical = Column(Boolean, nullable=True)
    isoelectonic_sequence = Column(String, nullable=False)
    references = Column(Text, nullable=True)
    species_name = Column(String, nullable=False)
    uncertainty = Column(Float, nullable=True)

    @hybrid_property
    def degree(self):
        """`ion_charge` + 1 provided for backwards compatibility"""
        return self.ion_charge + 1

    @hybrid_property
    def energy(self):
        """Alias for `ionization_energy` for backwards compatibility"""
        return self.ionization_energy

    def __str__(self) -> str:
        return f"{self.degree:5d} {self.energy:10.5f}"


class OxidationState(Base, ReprMixin):
    """
    Oxidation states of an element

    Args:
        atomic_number (int): Atomic number
        oxidation_state (int): Oxidation state
        category (str): Either `main` or `extended` flag to indicate
            the type of oxidation state.
    """

    __tablename__ = "oxidationstates"

    id = Column(Integer, primary_key=True)
    atomic_number = Column(Integer, ForeignKey("elements.atomic_number"))
    oxidation_state = Column(Integer)
    category = Column(String)


class Group(Base, ReprMixin):
    """
    Name of the group in the periodic table.

    Args:
        group_id (int): group number
        symbol: (str): group symbol
        name (str): group name
    """

    __tablename__ = "groups"

    group_id = Column(Integer, primary_key=True)
    symbol = Column(String)
    name = Column(String)


class Series(Base, ReprMixin):
    """
    Name of the series in the periodic table.

    Args:
        name (str): Name of the series
        color (str): The HEX representation of a color of the series, the colors were
            obtained from `ColorBrewer <http://colorbrewer2.org/?type=qualitative&scheme=Paired&n=10>`_
            the qualitative 10-class paired colormap
    """

    __tablename__ = "series"

    id = Column(Integer, primary_key=True)
    name = Column(String)
    color = Column(String)


# TODO: move to utils
def with_uncertainty(value: float, uncertainty: float, digits: int = 5) -> str:
    """Format a value with uncertainty using scientific notation.

    Args:
        value (float): value
        uncertainty (float): uncertainty of the value
        digits (int): number of digits after decimal point to print in case
            uncertainty is `None`
    """
    if value is None and uncertainty is None:
        return "None"

    if uncertainty is None or uncertainty == 0.0:
        return "{0:.{1}f}".format(value, digits)
    digits = -int(math.floor(math.log10(uncertainty)))
    return "{0:.{2}f}({1:.0f})".format(value, uncertainty * 10**digits, digits)


class Isotope(Base, ReprMixin, UnitMixin):
    """
    Isotope

    Args:
        abundance (float): Abundance of the isotope
        abundance_uncertainty (float): Abundance uncertainty
        atomic_number (int): Atomic number
        discovery_year (int): Year the isotope was discovered
        g_factor (float): Dimensionless magnetic moment
        g_factor_uncertainty (float): Uncertainty for the `g_factor`
        half_life (float): Half life time
        half_life_uncertainty (float): Uncertainty for the `half_life`
        half_life_unit (str): Unit for the half life time
        is_radioactive (bool): A flag marking wheather the isotope is radioactive
        mass (float): Mass of the isotope
        mass_number (int): Mass number of the isotope
        mass_uncertainty (float): Uncertainty of the mass value
        parity (str): Parity, if present, it can be either `+` or `-`
        quadrupole_moment (float): Quadrupole moment
        quadrupole_moment_uncertainty (float): Uncertainty for the `quadrupole_moment`
        spin (str): Nuclear spin

    Note:
        The table holds one row per ground state, so nuclear isomers are not
        represented. The only element where this affects abundances is Ta: the
        natural abundance of the isomer Ta-180m (0.01201 %, NIST) is not stored,
        because the ``A=180`` row is the 8.154 h ground state. The Ta
        abundances therefore sum to 99.98799 %, and their weighted mass is
        about 0.02 below ``Element.atomic_weight``.
    """

    __tablename__ = "isotopes"

    id = Column(Integer, primary_key=True)
    abundance = Column(Float)
    abundance_uncertainty = Column(Float)
    atomic_number = Column(Integer, ForeignKey("elements.atomic_number"))
    discovery_year = Column(Integer)
    g_factor = Column(Float)
    g_factor_uncertainty = Column(Float)
    half_life = Column(Float)
    half_life_uncertainty = Column(Float)
    half_life_unit = Column(String)
    is_radioactive = Column(Boolean, nullable=False)
    mass = Column(Float, nullable=False)
    mass_number = Column(Integer, nullable=False)
    mass_uncertainty = Column(Float, nullable=False)
    parity = Column(String)
    quadrupole_moment = Column(Float)
    quadrupole_moment_uncertainty = Column(Float)
    spin = Column(String)

    element = relationship("Element", lazy="joined", back_populates="isotopes")
    decay_modes = relationship("IsotopeDecayMode", lazy="subquery")

    @hybrid_property
    def is_stable(self) -> bool:
        """Flag to indicate whether the isotope is stable"""
        return not self.is_radioactive

    @property
    def half_life_u(self) -> Quantity | None:
        "Half life time as pint.Quantity with units"
        if self.half_life is None:
            return None
        return self.half_life * ureg(self.half_life_unit)

    def __str__(self) -> str:
        mass = with_uncertainty(self.mass, self.mass_uncertainty, digits=5)
        abundance = with_uncertainty(
            self.abundance, self.abundance_uncertainty, digits=3
        )
        return (
            f"atomic_number={self.atomic_number:5d}, "
            f"mass_number={self.mass_number:5d}, "
            f"mass={mass:10s}, abundance={abundance:10s}"
        )


class IsotopeDecayMode(Base, ReprMixin):
    """
    IsotopeDecayMode

    Args:
        mode (str): ASCII symbol for the decay mode
        relation (str): one of =, ~, <, > marking the intensity value
        intensity (float): intensity value
        is_allowed_not_observed (bool): if `True` it means that the decay mode is
            energetically allowed, but not experimentally observed
        is_observed_intensity_unknown (bool): if `True` it means that the decay mode
            is observed, but its intensity is not experimentally known
    """

    __tablename__ = "isotopedecaymodes"

    id = Column(Integer, primary_key=True)
    isotope_id = Column(ForeignKey("isotopes.id"))
    mode = Column(String(10), nullable=False)
    relation = Column(String(1))
    intensity = Column(Float, nullable=True)
    is_allowed_not_observed = Column(Boolean)
    is_observed_intensity_unknown = Column(Boolean)

    def __str__(self) -> str:
        return ", ".join(
            [
                f"<IsotopeDecayMode(id={self.id}",
                f"isotope_id={self.isotope_id}",
                f"mode='{self.mode}'",
                f"intensity={self.intensity})>",
            ]
        )


class ScreeningConstant(Base, ReprMixin):
    """
    Nuclear screening constants from Clementi, E., & Raimondi, D. L. (1963).
    Atomic Screening Constants from SCF Functions. The Journal of Chemical
    Physics, 38(11), 2686.  `doi:10.1063/1.1733573
    <http://www.dx.doi.org/10.1063/1.1733573>`_ and Clementi, E. (1967). Atomic
    Screening Constants from SCF Functions. II. Atoms with 37 to 86 Electrons.
    The Journal of Chemical Physics, 47(4), 1300.  `doi:10.1063/1.1712084
    <http://www.dx.doi.org/10.1063/1.1712084>`_

    Args::
        atomic_number (int): Atomic number
        n (int): Principal quantum number
        s (str): Subshell label, (s, p, d, ...)
        screening (float): Screening constant
    """

    __tablename__ = "screeningconstants"

    id = Column(Integer, primary_key=True)
    atomic_number = Column(Integer, ForeignKey("elements.atomic_number"))
    n = Column(Integer)
    s = Column(String)
    screening = Column(Float)

    def __str__(self) -> str:
        return f"{self.atomic_number:4d} {self.n:3d} {self.s:s} {self.screening:10.4f}"


class PhaseTransition(Base, ReprMixin, UnitMixin):
    """Phase Transition Conditions

    Args:
        atomic_number (int): Atomic number
        boiling_point (float): Boiling point in K
        melting_point (float): Melting points in K
        critical_temperature (float): Critical temperature in K
        critical_pressure (float): Critical pressure in MPa
        triple_point_temperature (float): Temperature in K of the triple point
        triple_point_pressure (float): Pressure in kPa of the triple point
        alotrope (str): Allotrope
    """

    __tablename__ = "phasetransitions"

    id = Column(Integer, primary_key=True)
    atomic_number = Column(Integer, ForeignKey("elements.atomic_number"))
    boiling_point = Column(Float)
    melting_point = Column(Float)
    critical_temperature = Column(Float)
    critical_pressure = Column(Float)
    triple_point_temperature = Column(Float)
    triple_point_pressure = Column(Float)
    allotrope = Column(String)
    is_sublimation_point = Column(Boolean)
    is_transition = Column(Boolean)

    # TODO: remove this custom implementation since it's handled by ReprMixin
    def __str__(self) -> str:
        return (
            "PhaseTransition("
            + ", ".join(
                [
                    f"atomic_number={self.atomic_number}",
                    f"allotrope={self.allotrope}",
                    f"melting_point={self.melting_point}",
                    f"boiling_point={self.boiling_point}",
                    f"triple_point_temperature={self.triple_point_temperature}",
                    f"triple_point_pressure={self.triple_point_pressure}",
                    f"critical_temperature={self.critical_temperature}",
                    f"critical_pressure={self.critical_pressure}",
                    f"is_sublimation_point={self.is_sublimation_point}",
                    f"is_transition={self.is_transition}",
                ]
            )
            + ")"
        )


class ScatteringFactor(Base, ReprMixin, UnitMixin):
    """Atomic scattering factors

    Args:
        atomic_number (int): Atomic number
        energy (float): Energy in eV
        f1 (float): Scattering factor f1
        f2 (float): Scattering factor f2

    :math:`f_1` and :math:`f_2` are the atomic (forward) scattering factors.
    There are 500+ points on a uniform logarithmic mesh with points
    added 0.1 eV above and below "sharp" absorption edges.
    (Note: below 29 eV :math:`f_1` is set equal to -9999.)
    The tabulated values of :math:`f_1` contain a relativistic, energy independent,
    correction given by, :math:`Z^{*} = Z - (Z/82.5)^{2.37}`.

    The atomic photoabsorption cross section, :math:`\\mu_a`, may be readily obtained
    from the values of :math:`f_2` using the relation,

    .. math::

        \\mu_a = 2 \\cdot r_0 \\cdot \\lambda \\cdot f_2

    where :math:`r_0` is the classical electron radius, and :math:`\\lambda` is the wavelength.

    The index of refraction for a material with N atoms per unit volume
    is calculated by,

    .. math::

        n = 1 - N \\cdot r_0 \\cdot \\lambda^2 \\cdot (f_1 + i f_2)/(2\\cdot\\pi).

    These (semi-empirical) atomic scattering factors are based upon
    photoabsorption measurements of elements in their elemental state.
    The basic assumption is that condensed matter may be modeled as a
    collection of non-interacting atoms. This assumption is in general
    a good one for energies sufficiently far from absorption thresholds.
    In the threshold regions, the specific chemical state is important
    and direct experimental measurements must be made.

    These tables are based on a compilation of the available experimental
    measurements and theoretical calculations. For many elements there is
    little or no published data and in such cases it was necessary to
    rely on theoretical calculations and interpolations across Z.
    In order to improve the accuracy in the future considerably more
    experimental measurements are needed.
    """

    __tablename__ = "scattering_factors"

    id = Column(Integer, primary_key=True)
    atomic_number = Column(Integer, ForeignKey("elements.atomic_number"))
    energy = Column(Float)
    f1 = Column(Float)
    f2 = Column(Float)

    def __str__(self):
        return f"Z={self.atomic_number} E={self.energy} f1={self.f1} f2={self.f2}"
