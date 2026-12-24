.. _installation:

************
Installation
************

Requirements
============

Python 3.11, 3.12, 3.13, 3.14, or 3.15.

User installation
=================

pip
---

.. code-block:: bash

   pip install mendeleev

With visualization support (bokeh, plotly, seaborn):

.. code-block:: bash

   pip install mendeleev[vis]

conda-forge
-----------

.. code-block:: bash

   conda install conda-forge::mendeleev

Latest from source
------------------

.. code-block:: bash

   pip install git+https://github.com/lmmentel/mendeleev.git


Development setup
=================

For contributors who want to run tests, build docs, or modify the code:

.. code-block:: bash

   git clone https://github.com/lmmentel/mendeleev.git
   cd mendeleev

   # Install core dependencies
   uv sync

   # With visualization extras
   uv sync --extra vis

   # Install pre-commit hooks (ruff lint + format)
   pre-commit install

   # Run tests
   uv run pytest

   # Build docs (one-time: install docs deps, then build)
   uv sync --group docs
   cd docs
   uv run make html

See :doc:`CONTRIBUTING` for full contribution guidelines.
