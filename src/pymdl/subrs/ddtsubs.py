"""RDB's machine boundary (env-manual ch7.2 / mudbug/rdb.mud).

The vendored RDB package is pure MDL except two 8-instruction TITLEs, both
supplied here as builtins (the nlibdb pattern) and wired by mudbug's
post-setup:

- ADR: "the address of object as a FIX".  For a code UVECTOR that is its
  loaded block base on the persistent Machine (loading it on first ask --
  the same base execute_rsubr runs it at, so RBREAK's breakpoint address
  and the executing PC agree).  Anything else answers its marshalled value
  word.
- SYM-TO-DDT: walk (squoze, offset) pairs and insert each symbol into the
  superior's table at offset+base -- the era's `.BREAK 0500 [400004,,C]`
  per pair, without needing the UUO: the builtin IS the superior's ear.
"""

from __future__ import annotations

from .. import types as T
from .registry import subr


@subr("IADR")
def s_iadr(interp, args):
    """<ADR object> -> the object's absolute machine address as a FIX
    (ch7.2).  Ensures the superior DDT exists: taking addresses is the
    start of every RDB flow."""
    from .. import pdp10
    from ..ddt import ensure_ddt

    ensure_ddt(interp)
    if not args:
        return T.False_()
    obj = args[0]
    m = pdp10._machine_for(interp)
    items = getattr(obj, "items", None)
    if (
        getattr(obj, "primtype", None) == "UVECTOR"
        and items is not None
        and all(isinstance(x, T.Fix) for x in items)
    ):
        return T.Fix(pdp10._load_block(m, obj))
    _tw, vw = m._marshal.pair(obj)
    return T.Fix(vw & 0o777777)


@subr("ISYMDDT")
def s_isymddt(interp, args):
    """<SYM-TO-DDT symtab:uvector nwords:fix base:fix> -- insert each
    (squoze, offset) pair as a symbol at offset+base."""
    from ..ddt import ensure_ddt, squoze_name

    d = ensure_ddt(interp)
    uv = args[0] if args else None
    num = args[1].value if len(args) > 1 and isinstance(args[1], T.Fix) else 0
    base = args[2].value if len(args) > 2 and isinstance(args[2], T.Fix) else 0
    items = list(getattr(uv, "items", []) or [])
    i = 0
    while num > 0 and i + 1 < len(items):
        sq = getattr(items[i], "value", 0)
        off = getattr(items[i + 1], "value", 0) & 0o777777
        name = squoze_name(sq)
        if name:
            d.defsym(name, (off + base) & 0o777777)
        i += 2
        num -= 2
    return T.Atom("T")
