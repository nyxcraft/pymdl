"""The MDL type system (Phase 1 subset).

Every MDL value is a triple (TYPE, PRIMTYPE, value).  We model that as a small
class hierarchy: each object carries a ``type_name`` (the MDL TYPE, e.g. ROOM,
FORM, FIX) and exposes a ``primtype`` (the storage class the type is built on).
``CHTYPE`` changes ``type_name`` while keeping the same underlying storage.

Phase 1 only needs enough to round-trip the *standard* MDL surface syntax through
reader and printer; the evaluator (Phase 2) builds on these same objects.
"""
from __future__ import annotations
from typing import List as _PyList


# ---------------------------------------------------------------------------
# PRIMTYPE names (the storage classes).  Kept as bare strings for simplicity.
# ---------------------------------------------------------------------------
WORD = "WORD"
FIX_PT = "WORD"      # FIX/CHARACTER are PRIMTYPE WORD
FLOAT_PT = "WORD"    # FLOAT is also PRIMTYPE WORD in MDL
LIST_PT = "LIST"
VECTOR_PT = "VECTOR"
UVECTOR_PT = "UVECTOR"
STRING_PT = "STRING"
ATOM_PT = "ATOM"


class Object:
    """Base class for every MDL object."""

    #: the MDL TYPE name; subclasses set a default, CHTYPE may override
    type_name: str = "OBJECT"
    #: the PRIMTYPE this object is stored as
    primtype: str = WORD

    def chtype(self, new_type: str) -> "Object":
        """Return self with its TYPE changed (storage unchanged).

        Permissive in Phase 1 — PRIMTYPE compatibility is enforced later by the
        DECL/type machinery (Phase 3).
        """
        self.type_name = new_type
        return self


# --- PRIMTYPE WORD scalars -------------------------------------------------

class Fix(Object):
    """A 36-bit integer (overflow semantics handled in Phase 2 arithmetic)."""
    type_name = "FIX"
    primtype = WORD

    def __init__(self, value: int):
        self.value = int(value)

    def __eq__(self, other):
        return isinstance(other, Fix) and other.value == self.value and other.type_name == self.type_name

    def __hash__(self):
        return hash((self.type_name, self.value))


class Float(Object):
    type_name = "FLOAT"
    primtype = WORD

    def __init__(self, value: float):
        self.value = float(value)

    def __eq__(self, other):
        return isinstance(other, Float) and other.value == self.value

    def __hash__(self):
        return hash((self.type_name, self.value))


class Character(Object):
    """A single character; PRIMTYPE WORD, read/printed as ``!\\c``."""
    type_name = "CHARACTER"
    primtype = WORD

    def __init__(self, ch: str):
        assert len(ch) == 1
        self.ch = ch

    def __eq__(self, other):
        return isinstance(other, Character) and other.ch == self.ch

    def __hash__(self):
        return hash((self.type_name, self.ch))


# --- PRIMTYPE STRING -------------------------------------------------------

class String(Object):
    type_name = "STRING"
    primtype = STRING_PT

    def __init__(self, value: str):
        self.value = value

    def __eq__(self, other):
        return isinstance(other, String) and other.value == self.value and other.type_name == self.type_name

    def __hash__(self):
        return hash((self.type_name, self.value))


# --- PRIMTYPE ATOM ---------------------------------------------------------

class Atom(Object):
    """An identifier.  ``oblist`` is the optional ``!-OBLIST`` trailer name.

    Phase 1 keeps atoms as plain (name, trailer) pairs; real interning into
    OBLISTs arrives with the evaluator/oblist module (Phase 2).
    """
    type_name = "ATOM"
    primtype = ATOM_PT

    def __init__(self, name: str, oblist: str | None = None):
        self.name = name
        self.oblist = oblist  # trailer text after '!-', or None

    def __eq__(self, other):
        return isinstance(other, Atom) and other.name == self.name and other.oblist == self.oblist

    def __hash__(self):
        return hash((self.type_name, self.name, self.oblist))


# --- PRIMTYPE LIST family --------------------------------------------------

class _Seq(Object):
    """Common storage for the sequence types."""
    def __init__(self, items: _PyList[Object] | None = None):
        self.items: _PyList[Object] = list(items) if items else []

    def __eq__(self, other):
        return (type(self) is type(other)
                and self.type_name == other.type_name
                and self.items == other.items)

    def __hash__(self):
        return hash((self.type_name, tuple(self.items)))


class List(_Seq):
    """( ... ) — PRIMTYPE LIST."""
    type_name = "LIST"
    primtype = LIST_PT


class Form(_Seq):
    """< ... > — an applicable LIST, evaluated by the evaluator."""
    type_name = "FORM"
    primtype = LIST_PT


class Segment(_Seq):
    """!< ... !> / !.X / !,X — a SEGMENT (splices when evaluated)."""
    type_name = "SEGMENT"
    primtype = LIST_PT


class Vector(_Seq):
    """[ ... ] — PRIMTYPE VECTOR."""
    type_name = "VECTOR"
    primtype = VECTOR_PT


class Uvector(_Seq):
    """![ ... !] — PRIMTYPE UVECTOR (uniform vector)."""
    type_name = "UVECTOR"
    primtype = UVECTOR_PT


# --- The canonical FALSE ---------------------------------------------------

class False_(_Seq):
    """#FALSE ( ... ) — PRIMTYPE LIST, the only "false" value in MDL.

    The empty form ``<>`` evaluates to ``#FALSE ()``; everything else is true.
    """
    type_name = "FALSE"
    primtype = LIST_PT


#: shared singleton-ish empty false used by the evaluator later
EMPTY_FALSE = False_()


# --- Read-time constructs we cannot evaluate yet ---------------------------

class ReadEval(Object):
    """``%obj`` (eval at read time) / ``%%obj`` (eval-and-discard).

    Phase 1 has no evaluator, so we preserve these structurally for round-trip
    and resolve them in Phase 2.
    """
    type_name = "READ-EVAL"
    primtype = LIST_PT

    def __init__(self, obj: Object, discard: bool = False):
        self.obj = obj
        self.discard = discard

    def __eq__(self, other):
        return (isinstance(other, ReadEval)
                and other.obj == self.obj and other.discard == self.discard)

    def __hash__(self):
        return hash((self.type_name, self.obj, self.discard))


def is_false(obj: Object) -> bool:
    """MDL truth: only FALSE-typed objects are false."""
    return isinstance(obj, False_) or obj.type_name == "FALSE"
