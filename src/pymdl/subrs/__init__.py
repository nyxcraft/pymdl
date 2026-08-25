"""Built-in SUBR/FSUBRs, grouped roughly as in the MDL manual."""

from .registry import REGISTRY, fsubr, register_all, subr

__all__ = ["register_all", "REGISTRY", "subr", "fsubr"]
