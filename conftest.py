"""Make the src-layout package importable in tests.

The interpreter package lives at ``src/pymdl`` (src layout), so add ``src`` to
sys.path before test collection.  For CLI use, run with ``PYTHONPATH=src`` (e.g.
``PYTHONPATH=src python -m pymdl.versions``) or use the scripts under
``src/zork/<version>/py/`` which add it themselves.
"""
import os
import sys

_SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src")
if _SRC not in sys.path:
    sys.path.insert(0, _SRC)
