"""Bindings and control flow for the evaluator (Phase 2).

MDL has two value cells per ATOM: a GVAL (global) and an LVAL (local).  Locals
are bound dynamically — a function/PROG/REPEAT pushes bindings that are visible
to everything it calls and are popped on exit.  We model that with a per-name
stack of values.

Form-head resolution uses GVAL-then-LVAL (manual ch.4); evaluating a bare ATOM
elsewhere uses LVAL only.
"""
from __future__ import annotations

import sys

from . import types as T


class MDLError(Exception):
    """An MDL-level ERROR (Phase 2: surfaced to the REPL, no LISTEN levels yet)."""
    def __init__(self, message, *irritants):
        super().__init__(message)
        self.message = message
        self.irritants = irritants


class Unbound(MDLError):
    pass


# --- non-local control transfers -------------------------------------------

class _Transfer(Exception):
    """Base for RETURN/AGAIN/MAPLEAVE etc., matched to an activation."""
    def __init__(self, activation, value=None):
        self.activation = activation
        self.value = value


class ReturnTransfer(_Transfer):
    pass


class AgainTransfer(_Transfer):
    pass


class MapLeave(Exception):
    def __init__(self, value):
        self.value = value


class MapStop(Exception):
    def __init__(self, values):
        self.values = values


class Activation:
    """A target for RETURN/AGAIN — one per PROG/REPEAT/FUNCTION entry."""
    __slots__ = ("name",)
    _counter = 0

    def __init__(self, name=None):
        self.name = name


class Interpreter:
    def __init__(self):
        self.gvals: dict[str, T.Object] = {}
        self.lvals: dict[str, list] = {}     # name -> stack of values
        self.activations: list = []          # PROG/REPEAT/FUNCTION targets
        self.newtypes: dict[str, str] = {}   # NEWTYPE name -> primtype
        self.assocs: dict = {}               # (item-key, indicator-key) -> value
        self.oblists: dict = {}              # oblist name -> {atom-name: Atom}
        self.out = sys.stdout                # current output channel (TTY)
        self.input_lines: list = []          # queued input lines (scripted play)
        self.input_reader = None             # or a callable () -> str for stdin
        self.scripted = False                # scripted play ends when queue empties

    def _read_line(self) -> str:
        if self.input_lines:
            return self.input_lines.pop(0)
        if self.input_reader is not None:
            try:
                return self.input_reader()
            except EOFError:
                raise SystemExit(0)
        raise SystemExit(0)                  # end of scripted input

    # -- globals (keyed by (name, oblist) so vocabulary atoms interned in the
    #    WORDS/ACTIONS/... OBLISTs don't collide with same-named default-oblist
    #    functions/constructors -- e.g. the direction word EXIT vs the EXIT
    #    constructor) --------------------------------------------------------
    def setg(self, name: str, value: T.Object, oblist=None) -> T.Object:
        self.gvals[(name, oblist)] = value
        return value

    def gval(self, name: str, oblist=None) -> T.Object:
        key = (name, oblist)
        if key not in self.gvals:
            raise Unbound(f"GVAL of unassigned atom: {name}")
        return self.gvals[key]

    def gassigned(self, name: str, oblist=None) -> bool:
        return (name, oblist) in self.gvals

    # -- locals (dynamic) ---------------------------------------------------
    def lval(self, name: str) -> T.Object:
        stk = self.lvals.get(name)
        if not stk:
            raise Unbound(f"LVAL of unbound atom: {name}")
        return stk[-1]

    def assigned(self, name: str) -> bool:
        return bool(self.lvals.get(name))

    def set_lval(self, name: str, value: T.Object) -> T.Object:
        stk = self.lvals.get(name)
        if stk:
            stk[-1] = value
        else:
            self.lvals[name] = [value]       # lenient top-level SET
        return value

    def bind(self, name: str, value: T.Object) -> None:
        self.lvals.setdefault(name, []).append(value)

    def unbind(self, name: str) -> None:
        stk = self.lvals.get(name)
        if stk:
            stk.pop()

    # -- form-head value: GVAL then LVAL ------------------------------------
    def head_value(self, name: str, oblist=None) -> T.Object:
        key = (name, oblist)
        if key in self.gvals:
            return self.gvals[key]
        stk = self.lvals.get(name)
        if stk:
            return stk[-1]
        raise Unbound(f"undefined function / unassigned atom: {name}")
