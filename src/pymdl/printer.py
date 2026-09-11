"""The MDL printer — UNPARSE / PRINT / PRINC.

``unparse`` produces text that the reader reads back to an equal object
(round-trip faithful).  ``princ`` is the human form: strings and characters are
emitted without their quoting syntax.
"""

from __future__ import annotations

import re

from . import types as T

_PREFIX = {"LVAL": ".", "GVAL": ",", "QUOTE": "'"}
_SPECIAL = set("()[]<>{}\";',.%#!\\ \t\n\r\f")

# Cyclic-structure guard (ch7.8).  Real MDL PRINT of a self-referencing structure
# recurses until PDL (control-stack) overflow.  pymdl matches that by DEFAULT: past
# _MAX_DEPTH levels it raises an MDLError -- the "PDL overflow" analog -- rather than
# looping forever.  The cap (200) is far deeper than any legitimate structure, so
# only runaway/cyclic prints hit it; the corpus never does (gameplay prints text,
# not raw cyclic room structures, and the tools -- MUDBUG/MAT/MUDINQ -- stay well
# under it).  A host/tool that wants to inspect cyclic structures without crashing
# can switch to safe truncation ("...") via set_print_limit(errors=False).
_MAX_DEPTH = 200
_DEPTH_ERRORS = True


def set_print_limit(max_depth: int | None = 200, errors: bool = True) -> None:
    """Configure the §7.8 cyclic-structure guard (process-wide, like the radix).

    Defaults reproduce MDL: recurse up to ``max_depth`` and, past it, raise an
    ``MDLError`` ("PDL overflow") instead of looping forever.  Pass
    ``errors=False`` for the safe alternative -- truncate with ``"..."`` at the cap
    (handy for tools that must print possibly-cyclic structures without crashing).
    ``max_depth=None`` removes the explicit cap, deferring to Python's recursion
    limit (a ``RecursionError`` is caught and re-raised as the same PDL overflow)."""
    global _MAX_DEPTH, _DEPTH_ERRORS
    _MAX_DEPTH, _DEPTH_ERRORS = max_depth, errors


def _atom_name(a: T.Atom, princ: bool = False) -> str:
    # PRINC of an ATOM suppresses the \-quoting of special characters and any
    # OBLIST trailer -- it prints the bare PNAME (manual 11.1.2.3).
    if princ:
        return a.name
    out = []
    for k, ch in enumerate(a.name):
        # a '.' is a prefix only at token start (mid-token it is PNAME:
        # DMX.MAKE, UNIQ.SIZE); the other specials are quoted anywhere
        if ch in _SPECIAL and (ch != "." or k == 0):
            out.append("\\")
        out.append(ch)
    name = "".join(out)
    if _NUMERIC_PNAME.fullmatch(a.name):
        # a PNAME that READ would take for a number is led by a backslash
        # (the 55: \1.2.345, \123456789, \-3, \1E3, \3. -- but 12A and
        # *77* bare)
        name = "\\" + name
    if getattr(a, "uninterned", False) or getattr(a, "_homeless", False):
        name += "!-#FALSE ()"  # an ATOM on no OBLIST (ch15.7.4/.5)
    elif a.oblist is not None:
        # 15.4: PRINT emits "as little of the trailer as is necessary" -- none
        # at all if this atom is the first of its PNAME on the current .OBLIST
        # path (so a bare re-READ finds it), else "!-" and the name of the
        # OBLIST recursively PRIN1ed.  Only PRINT proper knows the path
        # (_PRINT_INTERP); internal unparse shows the registry key.
        if not (_PRINT_INTERP is not None and _first_on_path(_PRINT_INTERP, a)):
            name += "!-" + _trailer_name(a)
    return name


# number-characters only, digit-led (or a sign / point before a digit): what
# the 55's PRIN1 backslashes; *octal* is not led by a digit ("*77*" prints bare)
_NUMERIC_PNAME = re.compile(r"[+-.]?\d[0-9.E+-]*")


def _trailer_name(a):
    """The trailer text for a's OBLIST: the PRIN1 of the OBLIST's name ATOM
    (15.4 -- recursively, so B!-C prints as such), when the printing
    interpreter knows it; else the registry key."""
    ip = _PRINT_INTERP
    if ip is not None:
        ob = getattr(ip, "oblists", {}).get(a.oblist)
        if ob is not None:
            try:
                from .subrs.assoc import getprop

                nm = getprop(ip, ob, T.Atom("OBLIST"))
            except Exception:
                nm = None
            if isinstance(nm, T.Atom):
                return _atom_name(nm)
    return a.oblist


def _first_on_path(ip, a):
    """True if a bare READ of a's PNAME along the current OBLIST path would
    find this very atom (15.4's no-trailer condition)."""
    try:
        from .reader import _oblist_path

        for ob in _oblist_path(ip):
            hit = ob.table.get(a.name)
            if hit is not None:
                return hit is a
    except Exception:
        pass
    return False


def _shorthand(form: T.Form):
    """Return '.'/','/''' prefix if a Form is an LVAL/GVAL/QUOTE pair."""
    if len(form.items) == 2 and isinstance(form.items[0], T.Atom):
        head = form.items[0]
        if head.oblist is None and head.name in _PREFIX:
            return _PREFIX[head.name]
    return None


# The TYPEs that have a printed representation of their own (6.2): everything
# else prints as `#type representation-as-if-it-were-its-primtype`.  Keyed by
# TYPE name, valued by TYPEPRIM, because which representation is used is a
# question about the object's TYPE and not about the Python class carrying it
# -- the same rule EVAL follows (2.2).  A LOSE UVECTOR CHUTYPEd to FORM and
# then to LIST is a LIST and prints `()`, though the elements are still Form
# objects; it printed `#LIST <>` until 2026-09-10, so the same value printed
# two different ways depending on how it had been made.
_SYNTAX_TYPES = {
    "LIST": "LIST",
    "FORM": "LIST",
    "SEGMENT": "LIST",
    "VECTOR": "VECTOR",
    "UVECTOR": "UVECTOR",
    "STRING": "STRING",
    "BYTES": "BYTES",
}


def _natural_type(obj: T.Object) -> str:
    """The TYPE whose printed representation this object gets.

    Normally the Python class's own -- but an object CHTYPEd (or CHUTYPEd)
    to another TYPE that has its OWN syntax over the same PRIMTYPE prints in
    that syntax, with no `#type` prefix.
    """
    # A non-Object (a Python None that leaked into an error's banner
    # arguments) must not raise here: the exception escapes the interactive
    # listener and ends the session.  MDL cannot print such a thing at all,
    # so name it and move on.
    cls = getattr(type(obj), "type_name", "LOSE")
    name = getattr(obj, "type_name", cls)
    if name != cls and _SYNTAX_TYPES.get(name) == _SYNTAX_TYPES.get(cls) is not None:
        return name
    return cls


def _repr_type(worn: str, obj: T.Object) -> str:
    """The syntax a `#TYPE ...` body is printed in: the PRIMTYPE of ``worn``
    when that is a TYPE with its own representation, else the object's own
    natural TYPE (which is all an unknown NEWTYPE can offer)."""
    from .subrs.spec_subrs import _BUILTIN_PRIMTYPE  # lazy: avoid an import cycle

    pt = _BUILTIN_PRIMTYPE.get(worn)
    if pt is None and _PRINT_INTERP is not None:
        # a NEWTYPE: only the interpreter knows what it was built on
        nt = getattr(_PRINT_INTERP, "newtypes", None)
        if nt is not None:
            pt = nt.get(worn)
            pt = _BUILTIN_PRIMTYPE.get(pt, pt)
    if pt in _SYNTAX_TYPES:
        return pt
    return _natural_type(obj)


# Current output radix for FIX printing (manual 2.6.1 / UNPARSE/FLATSIZE radix
# arg).  10 by default; set for the duration of an unparse/princ call.  Only FIXes
# honor it -- FLOATs are always decimal (2.6.2).
_RADIX = 10
# A digit above 9 is `'0' + digit`, NOT a letter.  MDL 55 (2026-08-16):
# <UNPARSE 10 16> is ":" , <UNPARSE 26 16> is "1:" and <UNPARSE 255 16> is
# "??" -- ASCII '0' is 0x30, so 10 lands on ':' and 15 on '?'.  The era does
# the arithmetic and never consults a letter table.
#
# It is NOT an inverse of PARSE above radix 10: <PARSE "1:" 16> answers the
# ATOM `1:` on both sides, because the READER's digit set stops at 9.  Above
# radix 10 the era can print a FIX it cannot read back -- witnessed, not
# assumed, and pymdl now does the same.
_DIGITS = "".join(chr(ord("0") + d) for d in range(36))


_FIX_MIN = -(1 << 35)  # -2^35: representable, but not READable


def _fix_str(v: int) -> str:
    if v == _FIX_MIN:
        # READ takes a decimal literal's digits as a MAGNITUDE, so 2^35 is
        # already past the largest FIX and -34359738368 cannot be read back.
        # The 55 prints this one value as its octal WORD instead (2026-08-16:
        # <CHTYPE *400000000000* FIX> answers *400000000000*), which keeps
        # PRINT and READ inverses -- Zork's own act1.38 writes it that way.
        return "*400000000000*"
    if _RADIX == 10:
        return str(v)
    neg = v < 0
    v = -v if neg else v
    if v == 0:
        s = "0"
    else:
        out = []
        while v:
            out.append(_DIGITS[v % _RADIX])
            v //= _RADIX
        s = "".join(reversed(out))
    return ("-" + s) if neg else s


_SINGLE_MIN = 2.0**-129  # smallest normalized PDP-10 single
_SINGLE_MAX = (2**27 - 1) * 2.0**100  # greatest (frac max, exp 127)


def _float_str(v: float, word=None) -> str:
    """PRINT a FLOAT with the era's own algorithm (print.mcr334 PFLOAT /
    FLOATB, translated in f36): fixed point for 0.1 <= |v| < 1E8 with
    truncating 8-significant-digit emission, the DDT E form outside, zero
    as 0.0000000 -- oracle-verified against the live MDL 55.  A CHTYPEd
    word rides along on the object: if it is UNNORMALIZED the era punts to
    the octal form (the caller prints ``#FLOAT *word*``).  Doubles outside
    the single range (never producible on the era) keep the double
    rendering."""
    from . import f36

    if word is None:
        if (
            v != v
            or v in (float("inf"), float("-inf"))
            or (v != 0.0 and not (_SINGLE_MIN <= abs(v) <= _SINGLE_MAX))
        ):
            r = repr(float("%.7e" % v) if v == v and v not in (float("inf"), float("-inf")) else v)
            if "e" not in r:
                return r
            mant, exp = r.split("e")
            if "." not in mant:
                mant += ".0"
            e = int(exp)
            return mant + "E" + ("+" if e >= 0 else "-") + str(abs(e))
        word = T.float_to_word(v)
    era = f36.print_float(word)
    if era is None:  # unnormalized: the octal punt
        return "#FLOAT *%012o*" % (word & f36.W36)
    return era


# PRINTTYPE dispatch (ch6.4.4): set to the interpreter by the PRINT/PRINC/PRIN1
# SUBRs so a TYPE's custom print ``how`` can run.  It is *not* set during internal
# unparse (round-trip, error formatting), so those stay structural and readable.
_PRINT_INTERP = None


def _custom_print(obj: T.Object, princ: bool = False):
    """If obj's TYPE has a user PRINTTYPE ``how`` (ch6.4.4), run it -- capturing its
    PRIN1-style output -- and return the text; else None.  A per-type guard and the
    fall-back-on-error keep a mis-written ``how`` from looping or crashing PRINT."""
    ip = _PRINT_INTERP
    if ip is None:
        return None
    tbl = ip.__dict__.get("_printtypes")
    if not tbl:
        return None
    tn = getattr(obj, "type_name", None)
    how = tbl.get(tn)
    if how is None:
        return None
    guard = ip.__dict__.setdefault("_printing", set())
    if tn in guard:  # how PRIN1s its own TYPE: avoid loop
        return None
    if isinstance(how, T.Atom):
        # a TYPE how: "treat type just like the TYPE given as how" -- the
        # BUILT-IN printing of that TYPE (<PRINTTYPE TIME FIX> prints 5000
        # on the 55; the manual's ROMAN-PRINT relies on TIME reaching the
        # digits, not FIX's own PRINTTYPE), on a view of the same data
        try:
            view = obj.chtype(how.name)
        except Exception:
            return None
        guard.add(how.name)
        try:
            return _emit(view, princ)
        finally:
            guard.discard(how.name)
    import io as _io

    from . import eval as _ev

    guard.add(tn)
    saved_out = ip.out
    ip.out = _io.StringIO()
    try:
        _ev.apply_evaluated(ip, how, [obj])
        return ip.out.getvalue()
    except Exception:
        return None  # broken how -> default structural print
    finally:
        ip.out = saved_out
        guard.discard(tn)


class _TooLong(Exception):
    """The bounded-measure abort (FLATSIZE's max, 11.1.2.5)."""


_MAX_CHARS = None  # when set, _emit aborts past this many characters
_CHARS = 0


def _emit(obj: T.Object, princ: bool, depth: int = 0) -> str:
    """Render obj, honouring the bounded-measure cap when one is set: every
    rendered piece counts, and a cons list is walked node by node, so even a
    circular structure (whose printing never terminates, ch7.8) stops as
    soon as it passes the cap."""
    if _MAX_CHARS is None:
        return _emit1(obj, princ, depth)
    global _CHARS
    if (
        isinstance(obj, T._ConsList)
        and obj.type_name in ("LIST", "FORM", "SEGMENT")
        and not obj._empty()
    ):
        open_c, close_c = {"LIST": ("(", ")"), "FORM": ("<", ">"), "SEGMENT": ("!<", "!>")}[
            obj.type_name
        ]
        _CHARS += len(open_c) + len(close_c)
        if _CHARS > _MAX_CHARS:
            raise _TooLong()
        parts = []
        for node in obj._nodes():  # yields forever when circular
            if parts:
                _CHARS += 1  # the separating space
                if _CHARS > _MAX_CHARS:
                    raise _TooLong()
            parts.append(_emit(node.store[node.offset], princ, depth + 1))
        return open_c + " ".join(parts) + close_c
    out = _emit1(obj, princ, depth)
    _CHARS += len(out)
    if _CHARS > _MAX_CHARS:
        raise _TooLong()
    return out


def measure(obj, radix, mx):
    """len(unparse(obj, radix)) if it is <= mx, else None -- without ever
    rendering more than mx characters."""
    global _MAX_CHARS, _CHARS
    prev, prevc = _MAX_CHARS, _CHARS
    _MAX_CHARS, _CHARS = mx, 0
    try:
        return len(unparse(obj, radix))
    except _TooLong:
        return None
    finally:
        _MAX_CHARS, _CHARS = prev, prevc


def _emit_system(obj: T.Object, princ: bool, depth: int) -> str | None:
    """The TYPEs whose printed form is bespoke, or None if this is not one.

    Two kinds live here.  Some have SURFACE SYNTAX that follows the TYPE rather
    than the underlying class -- a LIST CHTYPEd to FORM still prints as <...>,
    so these must be settled before the generic #TYPE wrapper.  The rest are
    system objects whose insides pymdl models differently from the era
    (LOCATIVEs, ASOCs, PROCESSes, ACTIVATIONs, IHEADERs) and which therefore
    print from their own state instead of by walking elements.

    Split out of _emit1, which was 243 lines and 38 sequential branches.  The
    branches themselves are mostly one to three lines and splitting each into a
    method would scatter a dispatch table that is worth reading in order; what
    was worth separating is the three PHASES -- guards, bespoke TYPEs, and the
    primtype dispatch -- so each can be read without the other two in the way.
    """
    # FORM / SEGMENT / FUNCTION / MACRO have surface syntax that depends on the
    # TYPE, not the underlying Python class -- so a LIST CHTYPEd to FORM still
    # prints as <...>, not #FORM (...).  Handle these before the generic #TYPE.
    if isinstance(obj, T._Seq) and not isinstance(obj, (T.Form, T.Segment)):
        tn = obj.type_name
        if tn == "FORM":
            return "<" + " ".join(_emit(x, princ, depth + 1) for x in obj.items) + ">"
        if tn == "SEGMENT":
            return "!<" + " ".join(_emit(x, princ, depth + 1) for x in obj.items) + "!>"
        if tn in ("FUNCTION", "MACRO"):
            return "#" + tn + " (" + " ".join(_emit(x, princ, depth + 1) for x in obj.items) + ")"

    # a TEMPLATE instance prints as #name {elements} (env-manual ch6.6)
    if isinstance(obj, T._Seq) and getattr(obj, "primtype", None) == T.TEMPLATE_PT:
        return (
            "#"
            + obj.type_name
            + " {"
            + " ".join(_emit(x, princ, depth + 1) for x in obj.items)
            + "}"
        )

    # a WORD (or BITS, a byte-pointer) always PRINTs in # format, octal, as 12
    # digits between *...* (ch18). FIX has PRIMTYPE WORD but prints decimal --
    # only the WORD/BITS *TYPE* prints octal.
    if getattr(obj, "type_name", None) in ("WORD", "BITS") and hasattr(obj, "value"):
        return f"#{obj.type_name} *{obj.value & ((1 << 36) - 1):012o}*"

    # a PCODE (pure-code pointer, ch19.4) PRINTs as a round-trippable read-eval
    # form %<PCODE name:string offset:fix> -- its name/offset, not its raw WORD.
    if getattr(obj, "type_name", None) == "PCODE" and hasattr(obj, "_pcode_name"):
        return '%<PCODE "' + obj._pcode_name + '" ' + str(obj._pcode_offset) + ">"

    # a LOCR (an RGLOC into a purified RSUBR's globals, ch19.4) PRINTs as the
    # round-trippable read-eval form %<RGLOC atom> -- the same shape NBIN
    # textual tails carry, and what GLUE reparses to recover the ATOM
    # (elmer: <2 <PARSE <REST <UNPARSE locr>>>>)
    if (
        getattr(obj, "type_name", None) == "LOCR"
        and getattr(obj, "kind", None) == "dict"
        and isinstance(getattr(obj, "key", None), tuple)
    ):
        nm, tag = obj.key
        return "%<RGLOC " + nm + ("!-" + tag if tag else "") + ">"

    if isinstance(obj, T.Locative):
        # appendix 3's B flag: a LOCATIVE prints as #TYPE followed by the object
        # it points to (the 55: #LOCD 10, #LOCV 2, #LOCS !\B, #LOCAS 5); a
        # GLOC as the read-eval form %<GLOC atom T> (its printed identity)
        if (
            obj.type_name == "LOCD"
            and obj.kind == "dict"
            and isinstance(getattr(obj, "key", None), tuple)
        ):
            nm, tag = obj.key
            return "%<GLOC " + nm + ("!-" + tag if tag else "") + " T>"
        try:
            pointed = obj.read()
        except Exception:
            pointed = None
        if pointed is None:
            return "#" + obj.type_name + " #OBJECT"
        return "#" + obj.type_name + " " + _emit(pointed, princ, depth + 1)

    # a TYPE-C / TYPE-W (ch19.5) PRINTs as the round-trippable read-eval form
    # %<TYPE-C type primtype> -- codes differ per run, so it carries the type name
    # and PRIMTYPE rather than its raw WORD.
    if getattr(obj, "type_name", None) in ("TYPE-C", "TYPE-W") and hasattr(obj, "_type_c_name"):
        rh = getattr(obj, "_type_c_right", 0)
        tail = f" {rh}" if rh else ""
        return f"%<{obj.type_name} {obj._type_c_name} {obj._type_c_prim}{tail}>"
    # a PRIMTYPE-C the same way, but it carries only the PRIMTYPE (the 55:
    # <PRIMTYPE-C WORD> is %<PRIMTYPE-C WORD>, 2026-08-16)
    if getattr(obj, "type_name", None) == "PRIMTYPE-C" and hasattr(obj, "_type_c_name"):
        return f"%<PRIMTYPE-C {obj._type_c_name}>"

    # a CLOSURE prints as #CLOSURE (function ((atom value) ...)) -- the 55
    # (2026-08-17): <CLOSURE <FUNCTION () 1>> is #CLOSURE (#FUNCTION (() 1) ())
    # and with captures #CLOSURE (#FUNCTION (() .A) ((A 1) (B 2))).  pymdl
    # printed a bare #CLOSURE, showing neither the function nor what it caught.
    if isinstance(obj, T.Closure):
        caps = " ".join("(%s %s)" % (nm, _emit(v, princ, depth + 1)) for nm, v in obj.captures)
        return "#CLOSURE (" + _emit(obj.fn, princ, depth + 1) + " (" + caps + "))"

    # an ASOC prints as #ASOC (item indicator value) (ch13.4)
    if isinstance(obj, T.Asoc):
        return (
            "#ASOC ("
            + _emit(obj.item, princ, depth + 1)
            + " "
            + _emit(obj.indicator, princ, depth + 1)
            + " "
            + _emit(obj.value, princ, depth + 1)
            + ")"
        )

    # a PROCESS prints as #PROCESS p, where p is its unique PROCESS number (ch20.1)
    if getattr(obj, "type_name", None) == "PROCESS" and hasattr(obj, "id"):
        return f"#PROCESS {obj.id}"

    # an ACTIVATION (ch9.8) prints as #ACTIVATION <function it activates>, not the
    # bare ATOM it is stored as (which would read back as "ACTIVATION")
    if getattr(obj, "type_name", None) == "ACTIVATION" and hasattr(obj, "_activation"):
        fn = getattr(obj._activation, "funct", None)
        return "#ACTIVATION " + (fn.name if isinstance(fn, T.Atom) else "?")

    # an ENVIRONMENT (ch9.7): print the function whose call-time world it captured
    if getattr(obj, "type_name", None) == "ENVIRONMENT" and hasattr(obj, "_env_threshold"):
        fr = getattr(obj, "_env_frame", None)
        fn = getattr(fr, "funct", None) if fr is not None else None
        return "#ENVIRONMENT " + (fn.name if isinstance(fn, T.Atom) else "?")

    # IHEADER/HANDLER are self-referencing (ch21.5): print only the most
    # interesting component to avoid infinite recursion on the doubly-linked list
    if getattr(obj, "type_name", None) == "IHEADER" and getattr(obj, "items", None):
        return f"#IHEADER {_emit(obj.items[0], princ, depth + 1)}"  # the name
    if getattr(obj, "type_name", None) == "HANDLER":
        its = getattr(obj, "items", None)
        if its and len(its) >= 3:
            return f"#HANDLER {_emit(its[2], princ, depth + 1)}"  # the applicable
        return "#HANDLER []"

    # under PRINC, anything whose PRIMTYPE is STRING (e.g. a PSTRING) prints as
    # its characters, with no #TYPE prefix -- matching MDL's PRINC.
    if princ and isinstance(obj, T.String):
        return obj.value
    return None


def _emit_natural(obj: T.Object, princ: bool, depth: int) -> str | None:
    """The PRIMTYPE dispatch: how each built-in type prints, or None.

    Reached only after _emit_system has declined and after the CHTYPE wrapper
    in _emit1 has unwrapped anything wearing a name that is not its own, so
    every object arriving here is printing AS its natural type.
    """
    if isinstance(obj, T.Fix):
        return _fix_str(obj.value)
    if isinstance(obj, T.Float):
        return _float_str(obj.value, getattr(obj, "_word", None))
    if isinstance(obj, T.Character):
        return obj.ch if princ else "!\\" + obj.ch
    if isinstance(obj, T.String):
        if princ:
            return obj.value
        esc = obj.value.replace("\\", "\\\\").replace('"', '\\"')
        return '"' + esc + '"'
    if isinstance(obj, T.Atom):
        return _atom_name(obj, princ)
    if isinstance(obj, T.Offset):
        # 14.8: the re-readable read-eval form (the 55: %<OFFSET 1 '<CHANNEL FIX>>)
        if obj.decl is None:
            return f"%<OFFSET {obj.index}>"
        # the pattern is QUOTEd only when it would evaluate on re-reading:
        # the 55 prints %<OFFSET 3 FIX> but %<OFFSET 1 '<CHANNEL FIX>>
        q = "" if isinstance(obj.decl, T.Atom) else "'"
        return f"%<OFFSET {obj.index} {q}{_emit(obj.decl, princ, depth + 1)}>"

    if isinstance(obj, (T.Subr, T.Fsubr)):
        return f"#{obj.type_name} {obj.name}"
    # the three PRIMTYPE LIST types share a Python class hierarchy but not a
    # syntax, so dispatch on the TYPE the object is wearing (see _natural_type)
    if isinstance(obj, (T.Form, T.Segment, T.List)):
        worn = _natural_type(obj)
        if worn == "LIST":
            return "(" + " ".join(_emit(x, princ, depth + 1) for x in obj.items) + ")"
        if worn == "SEGMENT":
            pre = _shorthand(obj)
            if pre is not None:
                return "!" + pre + _emit(obj.items[1], princ, depth + 1)
            return "!<" + " ".join(_emit(x, princ, depth + 1) for x in obj.items) + "!>"
    if isinstance(obj, T.Form):
        pre = _shorthand(obj)
        if pre is not None:
            return pre + _emit(obj.items[1], princ, depth + 1)
        return "<" + " ".join(_emit(x, princ, depth + 1) for x in obj.items) + ">"
    if isinstance(obj, T.Segment):
        # ch7.7.1: the pointed brackets are implicit in the period and comma
        # notation, so a SEGMENT that IS an LVAL/GVAL/QUOTE pair -- which is
        # what !.X reads as -- prints back as !.X, not !<LVAL X!>.
        pre = _shorthand(obj)
        if pre is not None:
            return "!" + pre + _emit(obj.items[1], princ, depth + 1)
        return "!<" + " ".join(_emit(x, princ, depth + 1) for x in obj.items) + "!>"
    if isinstance(obj, T.Bytes):
        elts = " ".join(_emit(x, princ, depth + 1) for x in obj.items)
        sz = getattr(obj, "byte_size", 8)
        # 7.2.5/7.6.7: a BYTES of byte-size n prints as #n {elts}; the size always
        # shows, so READ round-trips it (the reader parses #n {...} back to BYTES).
        return f"#{sz} {{{elts}}}"
    if isinstance(obj, T.List):
        return "(" + " ".join(_emit(x, princ, depth + 1) for x in obj.items) + ")"
    if isinstance(obj, T.Vector):
        return "[" + " ".join(_emit(x, princ, depth + 1) for x in obj.items) + "]"
    if isinstance(obj, T.Uvector):
        return "![" + " ".join(_emit(x, princ, depth + 1) for x in obj.items) + "!]"
    if isinstance(obj, T.ReadEval):
        return ("%%" if obj.discard else "%") + _emit(obj.obj, princ, depth + 1)
    # an OBLIST is PRIMTYPE UVECTOR of hash buckets (each a LIST of ATOMs, ch15.2);
    # print it as such -- #OBLIST ![ (atom ...) !] -- not a bare #OBLIST.  An ATOM
    # prints its OBLIST as a flat "!-name" string, so this can't recurse into the
    # oblist itself (no self-referential dump).  Big built-in oblists do print
    # large, exactly as real MDL.
    if getattr(obj, "type_name", None) == "OBLIST" and hasattr(obj, "table"):
        buckets = getattr(obj, "items", None) or []
        return "#OBLIST ![" + " ".join(_emit(b, princ, depth + 1) for b in buckets) + "!]"
    # higher-level objects (channels, ...) without dedicated syntax
    if isinstance(obj, T.Object):
        return f"#{obj.type_name}"
    return None


def _emit1(obj: T.Object, princ: bool, depth: int = 0) -> str:
    if _PRINT_INTERP is not None:
        custom = _custom_print(obj, princ)
        if custom is not None:
            return custom
    # guard against cyclic structures (rooms <-> exits <-> cexits form cycles);
    # real MDL would loop / PDL-overflow, but we fail safe by default.  A host can
    # opt into the faithful "PDL overflow" error via set_print_limit(errors=True).
    if _MAX_DEPTH is not None and depth > _MAX_DEPTH:
        if _DEPTH_ERRORS:
            from .env import MDLError

            raise MDLError("PDL overflow: structure too deep or self-referencing (ch7.8)")
        return "..."
    # A TUPLE is stack storage: once its frame has returned the words are
    # gone, and the era's PRIN1 refuses ILLEGAL-ARGUMENT-BLOCK when handed
    # one (ch9.2.1; MDL 55 oracle, 2026-08-12).  Scoped to "TUPLE"-parameter
    # tuples (the witnessed class): frame-args tuples stay printable because
    # pymdl's FRM/FRAMES emulation (era mdllib code running here) hands out
    # returned machinery frames the era's live-stack walk never surfaces.
    if getattr(obj, "_param_tuple", False):
        act = getattr(obj, "_activation", None)
        if act is not None and getattr(act, "dead", False):
            from .env import MDLError

            raise MDLError("ILLEGAL-ARGUMENT-BLOCK")

    # FALSE prints as #FALSE ( ... )
    if isinstance(obj, T.False_):
        return "#FALSE (" + " ".join(_emit(x, princ, depth + 1) for x in obj.items) + ")"

    got = _emit_system(obj, princ, depth)
    if got is not None:
        return got

    # any *other* PRIMTYPE WORD object -- a FIX CHTYPEd to a NEWTYPE on WORD/FIX
    # (GARGLE, the game's NOFFSET) or a LOSE -- PRINTs its 36-bit word in octal:
    # #TYPE *oooooooooooo* (ch6.2, "#GARGLE *000000000144*").  FIX itself prints
    # decimal and CHARACTER prints !\c (excluded: their natural TYPE isn't FIX with
    # a different name).  TYPE-C/TYPE-W keep their own form; PCODE and WORD/BITS are
    # already handled above, so this runs only for the remaining CHTYPEd-FIX cases.
    if (
        _natural_type(obj) == "FIX"
        and obj.type_name not in ("FIX", "TYPE-C", "TYPE-W")
        and hasattr(obj, "value")
    ):
        return f"#{obj.type_name} *{obj.value & ((1 << 36) - 1):012o}*"

    # a CHTYPEd object: #TYPE <primtype representation> -- except a TUPLE,
    # which prints as a bare [...] (appendix 3's B flag; the 55: [42])
    if obj.type_name != _natural_type(obj) and obj.type_name != "TUPLE":
        saved = obj.type_name
        # 6.2: what follows the `#TYPE` is the object as its PRIMTYPE -- which
        # is a property of the TYPE, not of the Python class carrying it.  An
        # "ARGS" LIST is a REST of the applying FORM, so it is a Form object
        # wearing TYPE LIST; CHTYPEd to FUNCTION (9.5's FUNCT1) it printed
        # `#FUNCTION <...>` until 2026-09-10, because the brackets came from
        # the class.  FUNCTION's PRIMTYPE is LIST, so they must be `(...)`.
        obj.type_name = _repr_type(saved, obj)
        try:
            return "#" + saved + " " + _emit(obj, princ, depth + 1)
        finally:
            obj.type_name = saved

    got = _emit_natural(obj, princ, depth)
    if got is not None:
        return got

    raise TypeError(f"cannot print {obj!r}")


def _with_radix(obj, princ_, radix):
    global _RADIX
    old = _RADIX
    _RADIX = radix if (isinstance(radix, int) and radix >= 2) else 10
    try:
        return _emit(obj, princ=princ_)
    finally:
        _RADIX = old


def _guard(fn):
    # A self-referencing structure recurses without bound; if the explicit cap did
    # not stop it first (e.g. it was removed with max_depth=None), Python's own
    # recursion limit does -- surface that as the same MDL "PDL overflow" (ch7.8).
    try:
        return fn()
    except RecursionError:
        from .env import MDLError

        raise MDLError("PDL overflow: structure too deep or self-referencing (ch7.8)")
    except (AttributeError, TypeError) as exc:
        # Something that is not an MDL object reached the printer -- a Python
        # None leaking into an error's banner arguments is how this was found
        # (<DECL? 1>, 2026-08-17).  Raising AttributeError from HERE is fatal:
        # the listener is usually printing an error report when it happens, so
        # the exception escapes and ends the session.  An MDLError keeps the
        # session alive and still makes the leak visible.
        from .env import MDLError

        raise MDLError("cannot PRINT a non-MDL value: %s" % (exc,))


def unparse(obj: T.Object, radix: int = 10) -> str:
    """Readable, round-trippable text (PRINT / PRIN1).  FIXes print in ``radix``
    (UNPARSE/FLATSIZE radix arg, manual 2.6.1); FLOATs are always decimal."""
    return _guard(
        lambda: _emit(obj, princ=False) if radix == 10 else _with_radix(obj, False, radix)
    )


def princ(obj: T.Object, radix: int = 10) -> str:
    """Human text — strings/characters without quoting (PRINC)."""
    return _guard(lambda: _emit(obj, princ=True) if radix == 10 else _with_radix(obj, True, radix))
