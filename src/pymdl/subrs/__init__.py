"""Built-in SUBR/FSUBRs, grouped roughly as in the MDL manual."""
from .registry import register_all, REGISTRY, subr, fsubr

__all__ = ["register_all", "REGISTRY", "subr", "fsubr"]
