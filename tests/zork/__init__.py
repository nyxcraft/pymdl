"""The Zork tree: vendored game-version sources plus the version-aware loader.

``zork.versions`` holds the (game-agnostic) MDL loader infrastructure and the
bridge that imports each version's own Python from ``<version>/py/``.  The
interpreter core stays in the separate, game-agnostic ``pymdl`` package.
"""
