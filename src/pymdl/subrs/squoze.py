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
    """<MUDOBJ address> -- the SQUOZE name word of the interpreter symbol at
    that address, as a FIX, or #FALSE when no symbol is there.

    That is what the era's MUDOBJ was: muddle/mudhck.ubtb01 declares it
    ("VALUE" <OR FALSE FIX> <PRIMTYPE WORD>) and its body is ATOSQ's own
    internal entry, address in, squoze word out (7005458, 9006231, 9006255
    all carry the same text).  UNASSM's GET-SUBR CHTYPEs the answer to
    MUDREF and prints it, which is how `JRST 703120` comes out as
    `<JRST FINIS>`.  Served from the release symbol table SQUOTA answers
    from, read the other way.  It answered #FALSE for everything until
    2026-09-10, on the reasoning that pymdl has no core for an address to
    point into -- but the symbol table is not core, and the unassembler
    printed every interpreter reference as a bare octal number."""
    from .nlibdb import _squoze_table

    key = args[0] if args else None
    if key is None or not (isinstance(key, T.Fix) or getattr(key, "primtype", None) == "WORD"):
        return T.False_()
    addr = getattr(key, "value", 0) & ((1 << 18) - 1)
    rev = interp.__dict__.get("_squoze_by_address")
    if rev is None:
        rev = {}
        for w, a in _squoze_table(interp).items():
            rev.setdefault(a, w)
        interp.__dict__["_squoze_by_address"] = rev
    w = rev.get(addr)
    return T.Fix(w) if w is not None else T.False_()


# MDL NAME -> the era's ASSEMBLY LABEL, where the two differ.  Harvested from
# the interpreter's own MIDAS sources (mdl/int/*.mid.*, 43 files): every SUBR
# is declared `MFUNCTION label,SUBR[,name]`, and when the third field is there
# the label is NOT the name --
#
#     MFUNCTION MRETUR,SUBR,[RETURN]        eval.mid.125:3149
#     MFUNCTION GASCII,SUBR,ASCII           interr.mid.425:2595
#
# The release SYMBOL TABLE is keyed by the LABEL, so anything that asks the
# table about a SUBR by its MDL name misses on all 108 of these.  That is why
# ATOSQ answered #FALSE for #SUBR ASCII and #SUBR RETURN while answering fine
# for NTH and GVAL (whose labels ARE their names), and the compiler's
# unguarded <CHTYPE <ATOSQ ,.ITM> MUDREF> then died STORAGE-TYPES-DIFFER.
# Measured after adding this: all ten spot-checked labels resolve where the
# name did not.
SUBR_LABELS = {
    "*": "TIMES",
    "+": "PLUS",
    "-": "DIFFERENCE",
    "/": "DIVIDE",
    "0?": "ZEROP",
    "1?": "ONEP",
    "==?": "EQ",
    "=?": "EQUAL",
    "ACCESS": "MACCESS",
    "ACTIVATE-CHARS": "%ACCHRS",
    "ALLOW-NEW-ATOMS": "%NEWAT",
    "ALLOW-NEW-GVALS": "%NEWGV",
    "ALLOW-NEW-LVALS": "%NEWLV",
    "AND": "ANDA",
    "AND?": "ANDP",
    "ANDB": "%ANDB",
    "APPLICABLE?": "APPLIC",
    "ASCII": "GASCII",
    "ASSIGNED?": "ASSIGP",
    "BLOAT-STAT": "BLOATSTAT",
    "BLOCK": "BLK",
    "BOUND?": "BOUND",
    "BREAK-SEQ": "BREAKSEQ",
    "BYTE-SIZE": "BYTSIZ",
    "CLOSE": "FCLOSE",
    "DECL-CHECK": "%DECL",
    "DECL?": "CHECKD",
    "DEFINE": "DFNE",
    "DISABLE": "%DISABL",
    "EMPTY?": "EMPTY",
    "ENABLE": "%ENABL",
    "ENTRY-LOC": "LENTRY",
    "EQVB": "%EQVB",
    "ERROR": "ERROR%",
    "ERRORS": "GERRS",
    "EXIT": "MEXIT",
    "EXP": "IEXP",
    "FILE-EXISTS?": "FEXIST",
    "FILE-LENGTH": "FILLNT",
    "FILECOPY": "FCOPY",
    "FREE-RUN": "%%FREE",
    "G=?": "GEQP",
    "G?": "GREATERP",
    "GASSIGNED?": "GASSIG",
    "GBOUND?": "GBOUND",
    "GC-DUMP": "GCDUMP",
    "GC-MON": "GCDMON",
    "GC-READ": "GCREAD",
    "GET-DECL": "GETDECL",
    "GETPROP": "GETP",
    "INT-LEVEL": "INTLEV",
    "INTERRUPTS": "GINTS",
    "IPC-HANDLER": "IPCH",
    "IPC-OFF": "IPCOFF",
    "IPC-ON": "IPCON",
    "ITEM": "%ITEM",
    "IUVECTOR": "UVECTOR",
    "IVECTOR": "VECTOR",
    "L=?": "LEQP",
    "L?": "LESSP",
    "LEGAL?": "%LEGAL",
    "LENGTH?": "LNTHQ",
    "LOAD": "MLOAD",
    "LOCATIVE?": "%LOCA",
    "LSH": "%LSH",
    "MAIN": "MAIN%%",
    "MANIFEST?": "MANIFQ",
    "MONAD?": "MONAD",
    "MULTI-SECTION": "MMS",
    "N==?": "NEQ",
    "N=?": "NEQUAL",
    "NEXTCHR": "NXTRDC",
    "OBLIST?": "OBLQ",
    "OFFSET": "COFFSET",
    "OPEN": "FOPEN",
    "OPEN-NR": "NFOPEN",
    "OR?": "ORP",
    "ORB": "%ORB",
    "PRIMTYPE-C": "PTSATC",
    "PRINTSTRING": "PSTRNG",
    "PURIFY": "PURIF",
    "PUT-DECL": "PUTDECL",
    "PUTPROP": "PUTP",
    "READCHR": "RREADC",
    "READSTRING": "RSTRNG",
    "REP": "REPER",
    "REPEAT": "REP",
    "RESET": "FRESET",
    "RESUMER": "RESER",
    "RETURN": "MRETUR",
    "ROOT": "GROOT",
    "ROT": "%ROT",
    "RSUBR-ENTRY": "MENTRY",
    "RSUBR-LINK": "%RLINK",
    "RUNINT": "INTAPL",
    "SEND-WAIT": "SENDW",
    "SPECIAL-CHECK": "SPECC%",
    "SPECIAL-MODE": "SPECM%",
    "STRUCTURED?": "%STRUC",
    "SUBSTITUTE": "SUBSTI",
    "TYI": "UTYI",
    "TYPE-C": "%TYPEC",
    "TYPE-W": "%TYPEW",
    "TYPE?": "%TYPEQ",
    "UVECTOR": "EUVECTOR",
    "VALID-TYPE?": "%VTYPE",
    "VECTOR": "EVECTOR",
    "XORB": "%XORB",
}


def subr_label(name):
    """The era symbol a SUBR is known by in the release table: its assembly
    LABEL where that differs from its MDL name, else the name itself."""
    return SUBR_LABELS.get(name, name)


@subr("SUBR-LABEL")
def s_subr_label(interp, args):
    """<SUBR-LABEL atom-or-string> -- the era symbol that names it.

    The table above, and nothing else.  It exists because the release symbol
    table is keyed by ASSEMBLY LABEL, not by MDL name -- #SUBR RETURN is
    MRETUR there and #SUBR ASCII is GASCII -- and everything in pymdl that
    has to ask the table already asks under the label first (the pdp10 ATOSQ
    service, nlibdb's ISUBRAD).  Only MDL had no way to, so compil/atosq.mud
    squozed the MDL name and produced a word naming a symbol the assembler
    cannot resolve: RETURN rather than MRETUR, and #FALSE for TYPE? and +,
    whose names hold characters radix-40 does not encode while %TYPEQ and
    PLUS are ordinary.

    Answers the argument unchanged when it has no separate label, so it is
    safe to wrap any name in."""
    a = args[0] if args else None
    nm = getattr(a, "name", None)
    if nm is None:
        nm = getattr(a, "value", None)
    if not isinstance(nm, str):
        return T.False_()
    return T.String(subr_label(nm)) if isinstance(a, T.String) else T.Atom(subr_label(nm))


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


@subr("GET-MUDDLE-SUBR")
def s_get_muddle_subr(interp, args):
    """<GET-MUDDLE-SUBR address> -- the ATOM naming the interpreter SUBR whose
    entry is at that address.

    The era's (muddle/mudhck.ubtb01, beside MUDOBJ) is three instructions:
    MOVE B,@-1(A) -- the word before a SUBR's entry points at its name atom
    -- typed ATOM.  UNASSM's GET-SUBR calls it for an MCALL's target, so a
    compiled <MCALL 2 PRINTSTRING> lists by name.  pymdl has no core word
    before the entry, but it has the same two facts the word encoded: the
    release symbol table names the address (MUDOBJ), and the MCALL bridge
    knows which built-in each assembly label is (PSTRNG is PRINTSTRING,
    MRETUR is RETURN).  When no built-in answers to the label, the label
    itself is the atom, which is what a listing wants to see."""
    from ..pdp10 import _resolve_mcall

    sq = s_mudobj(interp, args)
    if not isinstance(sq, T.Fix):
        return T.False_()
    v = sq.value & ((1 << 32) - 1)
    out = []
    while v:
        v, d = divmod(v, 40)
        out.append(_SQUOZE_CHARS[d])
    label = "".join(reversed(out)).strip()
    name = _resolve_mcall(interp, label) or label
    return T.Atom(name)


@subr("MUDREF-PRINTER")
def s_mudref_printer(interp, args):
    """The MUDREF PRINTTYPE (UNASSM's OUTPUT-MUDREF, lost to an era FLOAD).

    A MUDREF's word is a SQUOZE name (coding.mud: <CHTYPE <SQUOZE <SPNAME
    .ITM>> MUDREF>; MUDOBJ answers one for an address), and the era's
    printer -- muddle/mudhck.ubtb01, <TITLE OUTPUT-MUDREF> -- writes `|`, the
    name decoded radix 50 (the SPT1 loop: IDIVI D,50, digits then letters),
    and a space.  So `<JRST |FINIS >`, which the `|` reader (MUDREFIN) reads
    straight back.  This printed the octal word until 2026-09-10, because it
    compared the word against a name->address table nothing ever filled."""
    from .io import _emit

    w = args[0] if args else T.Fix(0)
    v = getattr(w, "value", 0) & ((1 << 32) - 1)
    out = []
    while v:
        v, d = divmod(v, 40)
        out.append(_SQUOZE_CHARS[d])
    _emit(interp, "|" + "".join(reversed(out)).strip() + " ")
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
