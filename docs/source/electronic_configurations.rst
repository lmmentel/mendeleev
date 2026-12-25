.. _electronic_configurations:

*************************
Electronic configurations
*************************

:class:`~mendeleev.econf.ElectronicConfiguration` is an immutable, typed
representation of an electronic configuration. It works on its own, and it is
connected to :class:`~mendeleev.models.Element` and :class:`~mendeleev.ion.Ion`.

.. code-block:: python

   from mendeleev import element
   from mendeleev.econf import ElectronicConfiguration

   fe = element("Fe")
   fe.ec                      # <ElectronicConfiguration(conf="1s2 2s2 ... 4s2")>
   fe.ec.to_str("compact")    # '[Ar] 3d6 4s2'
   fe.ionize(2).ec            # NIST ground state of Fe2+

   ElectronicConfiguration("[Xe] 4f14 5d10 6s2 6p4").valence

Building blocks
===============

.. list-table::
   :header-rows: 1
   :widths: 25 75

   * - Type
     - Role
   * - :class:`~mendeleev.econf.Orbital`
     - ``IntEnum`` of orbital types (``s=0``, ``p=1``, ...) with ``degeneracy`` and ``capacity``
   * - :class:`~mendeleev.econf.Subshell`
     - A frozen ``(n, orbital, electrons)``, e.g. ``Subshell.parse("3d6")``
   * - :class:`~mendeleev.econf.Shell`
     - Read-only view of all subshells with the same ``n`` (label ``K``, ``L``, ..., capacity ``2n²``)
   * - :class:`~mendeleev.econf.ElectronicConfiguration`
     - Immutable, hashable collection of subshells
   * - :class:`~mendeleev.econf.SpinOccupation`, :class:`~mendeleev.econf.SpinOrbital`
     - Results of the Hund's rule spin model
   * - :class:`~mendeleev.econf.ConfigurationModel`
     - ``"experimental"`` or ``"idealized"``, see below

.. _experimental_vs_idealized:

Experimental vs. idealized configurations
=========================================

Ions can be described in two different ways, selected with ``model=``.

``model="experimental"`` (default)
   The real ground state. For neutral atoms this is the value stored in the
   database. For cations it is the ground state configuration from the NIST
   Atomic Spectra Database (``IonizationEnergy.ground_shells``).

``model="idealized"``
   Derived with simple rules from the experimental *neutral* configuration:
   cations lose electrons from the occupied subshell with the highest ``n``,
   then the highest ``l``; anions gain electrons in Madelung (:math:`n+l`) order.

.. code-block:: python

   from mendeleev import element

   ni = element("Ni")
   ni.ionize(1).ec.to_str("compact")                      # '[Ar] 3d9'
   ni.ionize(1, model="idealized").ec.to_str("compact")   # '[Ar] 3d8 4s1'

The two agree for many common ions (Fe²⁺, Cu⁺, Cr³⁺), but not always:

.. list-table::
   :header-rows: 1

   * - Ion
     - Experimental (NIST)
     - Idealized
   * - Ni⁺
     - ``[Ar] 3d9``
     - ``[Ar] 3d8 4s1``
   * - Co⁺
     - ``[Ar] 3d8``
     - ``[Ar] 3d7 4s1``
   * - Ce⁴⁺
     - ``[Xe]``
     - ``[Kr] 5s2 4d10 5p5 4f1`` (unphysical)
   * - Cl⁻
     - not available (``LookupError``)
     - ``[Ar]``

.. important::

   The experimental model never guesses. If NIST has no data for the species,
   which is the case for **all anions** and for charges outside the table,
   ``LookupError`` is raised and the message suggests ``model="idealized"``.
   The idealized rules are a model: they are wrong for many d- and f-block
   ions, so use them only when you know that is what you want.

.. code-block:: python

   element("Cl").ionize(-1).ec                       # LookupError
   element("Cl").ionize(-1, model="idealized").ec    # [Ar]

``ElectronicConfiguration`` itself has no database access, so it only offers the
idealized rules, under explicit names:
:meth:`~mendeleev.econf.ElectronicConfiguration.ionize_idealized` and
:meth:`~mendeleev.econf.ElectronicConfiguration.add_electrons_idealized`.
The constructor :meth:`~mendeleev.econf.ElectronicConfiguration.from_madelung`
builds the idealized *neutral* configuration (e.g. Cr as ``[Ar] 3d4 4s2``).

Features
========

Parsing and output
------------------

Strict parsing accepts ``[Ar]``-style cores up to ``[Og]``, the implicit-one form
(``4s``), unicode superscripts and LaTeX. Over-occupied subshells and duplicates
raise ``ValueError`` (pass ``strict=False`` to allow them).

.. code-block:: python

   ec = ElectronicConfiguration("[Ar] 3d6 4s2")
   ec.to_str("unicode")    # '1s² 2s² ... 3d⁶ 4s²'
   ec.to_str("latex")      # '1s^{2} ...'
   f"{ec:compact}"         # '[Ar] 3d6 4s2'

In Jupyter, configurations render as LaTeX. Every format can be parsed back.

Collection behaviour
--------------------

Subshells keep the order they were written in, but equality and hashing ignore it.

.. code-block:: python

   ElectronicConfiguration("[Ar] 3d10 4s2") == ElectronicConfiguration("[Ar] 4s2 3d10")  # True
   ec["3d"].electrons      # 6
   "4p" in ec              # False
   ec.core_symbol, ec.valence
   ec.shells[-1].label     # 'N'

Spin
----

Spin uses Hund's rule within each subshell.
``unpaired_electrons()``, ``spin_multiplicity()``,
``spin_only_magnetic_moment()`` and ``spin_orbitals()`` (explicit
:math:`(n, l, m_l, m_s)`) build on it.

Valence electrons
-----------------

``nvalence()`` infers the block and period from the configuration, so it works
standalone. Lu and Lr are inferred as d-block; pass ``block="f"`` if you need the
f-block convention.

Migrating from the old API
==========================

The old names still work and will be removed in a future release.

.. list-table::
   :header-rows: 1

   * - Old
     - New
   * - ``get_largest_core()``
     - ``core``, ``core_symbol``
   * - ``get_valence()``
     - ``valence``
   * - ``sort()`` (in place)
     - ``sorted()`` (returns a new configuration)
   * - ``shell2int()``
     - iterate over subshells (``s.n``, ``s.l``, ``s.electrons``)
   * - ``ionize(n)``
     - ``ionize_idealized(n)``; or ``Element.ionize(n)`` for real ions
   * - ``slater_screening(n, o, alle)``
     - ``slater_screening("3d", include_self=...)``
   * - ``shell_capactity``
     - ``shell_capacity``
   * - ``atomre`` / ``shellre`` arguments
     - removed

Configurations are now immutable, so ``ec.conf[...] = ...`` is no longer possible;
``conf`` is a read-only mapping.
