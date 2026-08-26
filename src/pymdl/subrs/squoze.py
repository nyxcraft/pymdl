"""SQUOZE, the release-55 symbol table, and the MUDREF reader.

SQUOZE/SQUOTA (the era's 6-character packed symbol format and the lookup into
MUDSAV;SQUOZE TAB55), HACK-NAME, MUDOBJ, RGLOC-CHTYPE, and the MUDREF NEWTYPE
with its reader and printer -- the `|FINIS` shape an emitted instruction reads
as, which the assembler resolves by fixup.

Split out of `system.py`, whose ch22 storage half left with `storage.py`.  This
group closes over 9 functions and needs one helper back (`_candidate_paths`,
which resolves an era filespec against the search path -- it belongs with the
file machinery that stayed).
"""

from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .channels import _candidate_paths
from .registry import subr

# the SQUOZE alphabet: index 0 is a space, then digits, letters, . $ %.  Moved
# here with the group -- system.py had no other use for it.  NOTE ddt.py keeps
# its own copy of this same string; a third would be worse than the second.
_SQUOZE_CHARS = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ.$%"


@subr("SQUOZE")
def s_squoze(interp, args):
    """<SQUOZE string [flags [only-good?]]> -- the DDT "squoze" (radix-40)
    encoding of up to six symbol characters (env-manual ch7.2's symbol
    format).  The optional flag word's low four bits are the DDT symbol-flag
    bits, carried in the top four bits of the result.  With only-good? true,
    an unsquozable character (e.g. the * of an accumulator-field symbol)
    yields FALSE -- the assembler's item dispatch relies on that to keep
    starred register names off the interpreter-symbol path."""
    s = args[0].value if args and isinstance(args[0], T.String) else ""
    only_good = len(args) > 2 and not isinstance(args[2], T.False_)
    v = 0
    for c in s.upper()[:6].ljust(6):
        d = _SQUOZE_CHARS.find(c)
        if d < 0:
            if only_good:
                return T.False_()
            d = 0
        v = v * 40 + d
    if len(args) > 1 and isinstance(args[1], T.Fix):
        v |= (args[1].value & 0xF) << 32  # DDT flag bits
    return T.Fix(v)


@subr("SQUOTA")
def s_squota(interp, args):
    """<SQUOTA symbol> -- the address of the interpreter-internal symbol with
    that squoze name, or FALSE when there is no such symbol (ch7.1.5's hook
    into interpreter internals).  Served from the release's own symbol export
    (MUDSAV;SQUOZE TAB55) -- the same table that validates FIXUPs.  Answering
    FALSE for unknown names is load-bearing: the assembler probes EVERY
    non-special atom here first, and only a FALSE lets opcodes and registers
    fall through to their OP-package GVALs."""
    from .nlibdb import _squoze_table

    key = args[0] if args else T.False_()
    if isinstance(key, T.Atom):
        name = key.name
    elif isinstance(key, T.String):
        name = key.value
    elif isinstance(key, T.Fix) or getattr(key, "primtype", None) == "WORD":
        w = getattr(key, "value", 0) & ((1 << 32) - 1)
        v = _squoze_table(interp).get(w) if w else None  # 0 = the empty name
        return T.Fix(v) if v is not None else T.False_()
    else:
        return T.False_()
    if not name:
        return T.False_()
    w = 0  # encode the name to its squoze
    for c in name.upper().ljust(6)[:6]:
        d = _SQUOZE_CHARS.find(c)
        if d < 0:
            return T.False_()
        w = w * 40 + d
    v = _squoze_table(interp).get(w)
    return T.Fix(v) if v is not None else T.False_()


@subr("RGLOC-CHTYPE")
def s_rgloc_chtype(interp, args):
    """<RGLOC-CHTYPE locr> -- the LOCR reinterpreted as its machine WORD
    (compiled "MUDDLE;RGLOCS NBIN", FLOADed by CLEAN; its era DECL, read
    from the NBIN, is ("VALUE" <PRIMTYPE WORD> LOCR)).  No core addresses
    exist, so this returns a stable per-slot stand-in word -- deterministic
    within a session, which is all CLEAN's structural HASH needs."""
    loc = args[0] if args else None
    key = getattr(loc, "key", None)
    k = key if isinstance(key, tuple) else id(loc)
    tab = interp.__dict__.setdefault("_rgloc_words", {})
    if k not in tab:
        tab[k] = 0o200000000000 + len(tab)
    w = T.Fix(tab[k])
    w.type_name = "WORD"
    return w


@subr("MUDOBJ")
def s_mudobj(interp, args):
    """<MUDOBJ address> -- the MDL object at that interpreter-core address, or
    #FALSE (UNASSM uses it to render operands that point at interpreter
    objects).  pymdl has no PDP-10 core, so no address holds an object; UNASSM
    then falls back to printing the operand numerically."""
    return T.False_()


@subr("HACK-NAME")
def s_hack_name(interp, args):
    """<HACK-NAME subr> -- the ATOM naming an applicable.

    The compiler's SBRNAM module (era `<TITLE HACK-NAME>`, fourteen lines of
    PDP-10) did this by fetching the word just before a SUBR's entry point,
    where MDL keeps its name.  There is no MDL-level way to ask, which is why
    it was assembly; here the name is simply an attribute, so it joins SQUOZE,
    SQUOTA, PUREQ, IOPCS and MUDREF-PRINTER as an era compiled-code primitive
    served natively."""
    a = args[0] if args else None
    nm = getattr(a, "name", None)
    if nm is None and getattr(a, "type_name", None) in ("RSUBR", "RSUBR-ENTRY"):
        try:
            slot = a.nth(1)  # [code name decl]
            return slot if isinstance(slot, T.Atom) else T.Atom(str(slot))
        except Exception:
            return T.False_()
    if nm is None:
        return T.False_()
    return T.Atom(nm)


@subr("MUDREF-PRINTER")
def s_mudref_printer(interp, args):
    """The MUDREF PRINTTYPE (UNASSM's OUTPUT-MUDREF, lost to an era FLOAD):
    print a MUDREF word as its interpreter-symbol name when it matches a
    SQUOTA stand-in address, else as the octal word."""
    from .io import _emit

    w = args[0] if args else T.Fix(0)
    v = getattr(w, "value", 0)
    for name, addr in interp.__dict__.get("_squota_tab", {}).items():
        if addr == v:
            _emit(interp, name)
            return w
    _emit(interp, "*%o*" % (v & ((1 << 36) - 1)))
    return w


def _opcs_table(interp):
    """BTB;OPHACK's opcode table: 419 (SIXBIT name, word) pairs read from
    PS:<COMPIL>OPS.VEC -- both the instruction mnemonics (MOVE ->
    200000000000) and the register designators the compiler writes its
    accumulator table with (A -> 1, A* -> 40000000, the AC field).  Cached.
    Falls back to the OP package's own OPCODE GVALs when the file is absent."""
    tab = interp.__dict__.get("_opcs_table")
    if tab is not None:
        return tab
    import os

    tab = {}
    paths = _candidate_paths(interp, [T.String("PS:<COMPIL>OPS.VEC")])
    path = next((p for p in paths if os.path.isfile(p)), None)
    if path is not None:
        from .. import its36

        try:
            ws = its36.decode(open(path, "rb").read())
        except Exception:
            ws = []
        for i in range(0, len(ws) - 1, 2):
            nm = "".join(chr(((ws[i] >> (30 - 6 * k)) & 0o77) + 0o40) for k in range(6)).strip()
            if nm:
                tab.setdefault(nm, ws[i + 1])
    if not tab:  # no OPS.VEC: use the OP oblist
        ob = getattr(interp, "oblists", {}).get("OP")
        for nm, atom in list(getattr(ob, "table", {}).items()) if ob else ():
            try:
                v = interp.gval(atom.name, atom.oblist)
            except Exception:
                continue
            if getattr(v, "type_name", None) == "OPCODE":
                tab[nm] = v.value
    interp.__dict__["_opcs_table"] = tab
    return tab


@subr("IOPCS")
def s_iopcs(interp, args):
    r"""BTB;OPHACK's backquote read-macro, a pymac peer of the compiled
    NT.NBIN OPCS: read the mnemonic that follows and answer its OPCODE word.

    `A is the accumulator number (1) and `A* its AC field (40000000);
    `MOVE is 200000000000.  COMPDEC writes its accumulator table as
    <CHTYPE [`A `A* ...] AC>, whose DECL wants <PRIMTYPE WORD> in those
    slots, so the answer is an OPCODE (PRIMTYPE WORD)."""
    ar = getattr(interp, "_active_reader", None)
    name = []
    depth = 0
    if ar is not None:
        while ar.i < ar.n:
            c = ar.s[ar.i]
            # A name may CONTAIN a matched paren pair -- the table's register
            # indirections are "(A)" ... "(P)", and CODGEN emits
            # <EMIT '<`SUBM `M* `(P) >> -- but a ")" at depth zero closes the
            # MDL form around the name, as in <ELSE `JUMPE)>.  "!" ends a name
            # too: these appear inside ![ ... !] uvector literals.
            if c == "(":
                depth += 1
            elif c == ")":
                if depth == 0:
                    break
                depth -= 1
            elif c in " \t\n\r\f" or c in "<>[]\"';,`|!":
                break
            ar.i += 1
            name.append(c)
    key = "".join(name).upper()
    tab = _opcs_table(interp)
    if key not in tab:
        raise MDLError("OPCODE NON-EXISTANT", T.String(key))
    # A FIX *is* the 36-bit word, read signed, so an opcode whose bit 0 is set
    # -- everything from HLL (500) up, HRRZ (550) among them -- comes back
    # NEGATIVE.  Left unsigned it exceeds the FIX range, and CODING's assembler
    # builds each instruction with <PUTBITS .INST .FULL <+ .INST .PART>>: the
    # very first HRRZ then overflows instead of ORing into the word.
    w = tab[key] & ((1 << 36) - 1)
    return T.Fix(w - (1 << 36) if w & (1 << 35) else w).chtype("OPCODE")


@subr("MUDREFIN")
def s_mudrefin(interp, args):
    """MUDHAK's '|' read-macro (muddle/mudhak.2): a SQUOZE symbol literal.
    ``|SYMBOL `` (up to six characters, delimiter-terminated -- the form
    UNASSM's own source uses: <SQUOTA |INTFLG >, '(|CIVEC |CIUVEC ...))
    reads as the symbol's radix-50 SQUOZE word."""
    ar = getattr(interp, "_active_reader", None)
    name = []
    if ar is not None:
        while ar.i < ar.n and len(name) < 6:
            c = ar.s[ar.i]
            if c in " \t\n\r\f" or c in "<>()[]\"'|;":
                break
            ar.i += 1
            name.append(c)
    w = s_squoze(interp, [T.String("".join(name))])
    # era MUDREFs are TYPE MUDREF (PRIMTYPE WORD): IEMIT's dispatch tests
    # <TYPE? item MUDREF> to add SQUOTA(item) instead of ORBing the raw
    # squoze word into the instruction
    return w.chtype("MUDREF")
