"""System / interrupt / scoping SUBRs.

The interrupt subsystem (HANDLER/EVENT/ON/OFF/DISMISS/INT-LEVEL) and lexical
blocking (BLOCK/ENDBLOCK) are stubbed enough to let the world files load and run;
faithful interrupt semantics and a real search-path are later work.
"""
from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import subr
from .oblist import get_oblist, Oblist

# the shipped system library.  ONE library under two names -- PS:<MDLLIB> on
# Tenex, LIBMUD; on ITS, which is what npck's default L-SEARCH-PATH names --
# and it is ours: a real .nlib+.dat pair built by the authentic LUP over our
# own packages.  mdl/libmud/ keeps the library SYSTEM's sources (npck, LIB, L,
# LUP), which is what the era LIBMUD; directory held beside the database.
#
# The MIT-DM installation's own 257-package database is no longer served here.
# It was, and it was the environment's library, which is how <USE "DATIME">
# came to hand back RSUBR-ENTRYs pointing into a purified group we do not have.
# It is era material now, kept and read as such with the rest of the era
# corpus rather than shipped as this installation's library.
import os as _os
_MDLLIB = _os.path.join(_os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))),
                        "mdl", "mdllib")
_LIBMUD = _os.path.join(_os.path.dirname(_MDLLIB), "libmud")
# MPROG; -- where pymdl's own library-package SOURCES live (the era kept its
# MDL programs there too, and npck's default L-SEARCH-PATH names it).  The
# library directory holds only INSTALLED COPIES, which the build produces.
_MPROG = _os.path.join(_os.path.dirname(_MDLLIB), "mprog")
_MDL_ROOT = _os.path.dirname(_MDLLIB)          # the ITS "disk": snames live here
_MUDBUG_HELP = _os.path.join(_os.path.dirname(_MDLLIB), "mudbug", "help")


# --- interrupt system: see subrs/interrupts.py (ch21) ----------------------


# --- lexical blocking (search path) ----------------------------------------

@subr("BLOCK")
def s_block(interp, args):
    """<BLOCK (oblist ...)> -- bind the reader's current OBLIST path (``.OBLIST``).

    A bare PNAME read while this is in effect resolves along the path in order,
    and a PNAME found nowhere is interned into the path's first oblist.  This is
    read-time state the Reader consults during file loading (read and eval
    interleave, so a <BLOCK> form governs the forms read after it, until the
    matching <ENDBLOCK>)."""
    path = args[0] if args else None
    # the 55 checks it: <BLOCK 5> is FIRST-ARG-WRONG-TYPE BLOCK (2026-08-16),
    # where pymdl fell back to the default path and carried on
    if not (isinstance(path, Oblist)
            or any(isinstance(o, Oblist) for o in getattr(path, "items", []))):
        e = MDLError("FIRST-ARG-WRONG-TYPE", T.Atom("BLOCK"))
        e._era_args = [T.Atom("FIRST-ARG-WRONG-TYPE", "ERRORS"), T.Atom("BLOCK")]
        raise e
    if isinstance(path, Oblist):
        # <BLOCK <ROOT>> -- .OBLIST may be a single OBLIST (15.5, "reasonable
        # but not standard"); npck.mud pre-interns its entry names this way
        val = path
    else:
        obs = [o for o in getattr(path, "items", []) if isinstance(o, Oblist)]
        val = path if obs else T.List([get_oblist(interp, "INITIAL"),
                                       get_oblist(interp, "ROOT")])
    interp.bind("OBLIST", val)            # rebind .OBLIST (pushed; ENDBLOCK pops)
    return val


@subr("ENDBLOCK")
def s_endblock(interp, args):
    """<ENDBLOCK> -- restore the OBLIST path bound by the matching <BLOCK> and
    return the resultant (now-current) .OBLIST (15.6)."""
    if args:                                   # the 55 takes none
        e = MDLError("TOO-MANY-ARGUMENTS-SUPPLIED", T.Atom("ENDBLOCK"))
        e._era_args = [T.Atom("TOO-MANY-ARGUMENTS-SUPPLIED", "ERRORS"),
                       T.Atom("ENDBLOCK")]
        raise e
    interp.unbind("OBLIST")
    try:
        return interp.lval("OBLIST")
    except Exception:
        return T.False_()


# --- misc system -----------------------------------------------------------

@subr("RESET")
def s_reset(interp, args):
    """<RESET channel> — "like OPENing it afresh, with only the file-name slots
    preserved" (ch11.7.7).  A named file channel re-opens from its mode/name
    slots: input back to the start; output starts the file over -- destroying
    prior output unless the mode is "PRINTO" (which re-seeds from the file); an
    unopened CHANNEL (from the CHANNEL SUBR) opens for the first time.  A
    failed opening returns OPEN's #FALSE (reason file-spec status).  The TTY
    and INT/STY/NET channels have nothing to re-open and just rewind."""
    ch = args[0] if args else None
    if getattr(ch, "type_name", "") != "CHANNEL":
        return ch if ch is not None else T.False_()
    if getattr(ch, "_era_store", None) is not None:
        ch._wordpos = 0                     # the word store stays live (nlup's
        return ch                           # GROW-ALLOC RESETs around a PRINTB)
    special = any(getattr(ch, a, None) is not None
                  for a in ("_int_read", "_int_write", "_sty", "_net_sock"))
    mode = ch.nth(2)
    fn1 = ch.nth(3)
    names = [s if isinstance(s, T.String) else T.String("")
             for s in (ch.nth(i) for i in (3, 4, 5, 6))]   # positional: keep ""s
    if (not special and isinstance(mode, T.String)
            and isinstance(fn1, T.String) and fn1.value):
        res = s_open(interp, [mode] + names)
        if isinstance(res, T.False_):
            return res
        for a in ("_filedata", "_filepos", "_wbuf", "_wpos", "_wpath",
                  "_binary", "_eof", "_era_store", "_era_words", "_wordpos",
                  "_rpath", "_nbin_words", "_nlib_store"):
            if a in ch.__dict__:
                del ch.__dict__[a]
            if a in res.__dict__:
                ch.__dict__[a] = res.__dict__[a]
        for i in list(range(1, 3)) + list(range(7, 20)):   # all but the name slots
            if i <= res.length():
                ch.set(i, res.nth(i))
        chans = interp.__dict__.setdefault("_channels", [])
        chans[:] = [c for c in chans if c is not res]
        if not any(c is ch for c in chans):
            chans.append(ch)
        return ch
    if getattr(ch, "_filedata", None) is not None:
        ch._filepos = 0
    elif not special and getattr(ch, "_wbuf", None) is not None:
        ch._wbuf[:] = []                    # nameless output: start over (11.7.7)
        ch._wpos = 0
    return ch


@subr("FILE-EXISTS?")
def s_file_exists(interp, args):
    """<FILE-EXISTS? name1 name2 dev snm> — T if the named file exists under the
    file root, else #FALSE (reason status) (ch11.2.4)."""
    import os
    for c in _candidate_paths(interp, args):
        if os.path.isfile(c):
            return T.Atom("T")
    return T.False_([T.String("FILE NOT FOUND"), T.Fix(0)])


@subr("CHANLIST")
def s_chanlist(interp, args):
    """<CHANLIST> — a LIST of the currently-open CHANNELs; "the first two
    elements are usually .INCHAN and .OUTCHAN" (ch11.2.6)."""
    tty = []
    for nm in ("INCHAN", "OUTCHAN"):
        try:
            c = interp.gval(nm)
        except Exception:
            continue
        if getattr(c, "type_name", "") == "CHANNEL" and not any(x is c for x in tty):
            tty.append(c)
    rest = [c for c in getattr(interp, "_channels", [])
            if not any(x is c for x in tty)]
    return T.List(tty + rest)


@subr("RENAME")
def s_rename(interp, args):
    """<RENAME old TO new> renames; <RENAME name> deletes; <RENAME channel
    new...> renames the CHANNEL's open file, which continues under the new name
    (UN-DFL renames its scratch over the edited source); returns T or #FALSE
    (reason status) (ch11.7.9)."""
    import os
    parts = list(args)
    if parts and getattr(parts[0], "type_name", "") == "CHANNEL":
        ch = parts[0]
        strs = [p for p in parts[1:] if isinstance(p, T.String)]
        cands = _candidate_paths(interp, strs)
        if getattr(ch, "_wpath", None) is None or not cands:
            return T.False_([T.String("rename: not a named write channel"), T.Fix(0)])
        old, new = ch._wpath, cands[0]
        # the ITS "fn1 >" spec means the newest version of fn1; with extension
        # naming, replace the existing fn1.* file (UN-DFL's default filename)
        if any(s.value == ">" for s in strs) and not os.path.isfile(new):
            import glob
            base = strs[0].value if strs else ""
            hits = sorted(glob.glob(os.path.join(os.path.dirname(new) or ".",
                                                 base + ".*")))
            if len(hits) == 1:
                new = hits[0]
        os.makedirs(os.path.dirname(new) or ".", exist_ok=True)
        try:
            if os.path.isfile(old) and old != new:
                os.replace(old, new)          # already-flushed content moves too
        except OSError as e:
            return T.False_([T.String(str(e)), T.Fix(0)])
        ch._wpath = new                       # CLOSE/BUFOUT now flush to the new name
        _set_channel_names(interp, ch, [p for p in parts[1:]
                                        if isinstance(p, T.String)], new)
        return T.Atom("T")
    to_i = next((i for i, a in enumerate(parts)
                 if isinstance(a, T.Atom) and a.name == "TO"), None)
    def resolve(specs):
        cands = _candidate_paths(interp, [p for p in specs if isinstance(p, T.String)])
        return cands[0] if cands else None
    fail = lambda why: T.False_([T.String(why), T.Fix(0)])
    try:
        if to_i is not None:                              # (a) rename old -> new
            old, new = resolve(parts[:to_i]), resolve(parts[to_i + 1:])
            if not (old and new and os.path.isfile(old)):
                return fail("rename: source not found")
            os.makedirs(os.path.dirname(new) or ".", exist_ok=True)
            os.rename(old, new)
            return T.Atom("T")
        path = resolve(parts)                             # (b) delete
        if not (path and os.path.isfile(path)):
            return fail("rename: file not found")
        os.remove(path)
        return T.Atom("T")
    except OSError as e:
        return fail(str(e))


@subr("BUFOUT")
def s_bufout(interp, args):
    """<BUFOUT channel> — flush a write channel's buffered output to disk without
    closing it; returns the channel (ch11.7.8)."""
    ch = args[0] if args else None
    store = getattr(ch, "_era_store", None)
    if store is not None and getattr(ch, "_wpath", None):
        from .. import its36
        with open(ch._wpath, "wb") as f:
            f.write(its36.encode([x.value for x in store if isinstance(x, T.Fix)]))
        return ch
    wbuf = getattr(ch, "_wbuf", None)
    if wbuf is not None and getattr(ch, "_wpath", None):
        if any(isinstance(x, int) for x in wbuf):
            from .. import its36            # NBIN mixed text/binary stream
            with open(ch._wpath, "wb") as f:
                f.write(its36.encode(its36.pack_stream(wbuf)))
        else:
            with open(ch._wpath, "w", encoding="latin-1") as f:
                f.write("".join(wbuf))
    try:
        interp.out.flush()
    except Exception:
        pass
    return ch if ch is not None else T.False_()


@subr("XUNAME")
def s_xuname(interp, args):
    """<XUNAME> -> the job's ACCOUNTING name (ch23.2).  On ITS it is normally
    the same as the uname and is set alongside it by LOGIN, so it follows
    _xuname when a login set one, else the uname, else the default."""
    return T.String(getattr(interp, "_xuname", None)
                    or getattr(interp, "_uname", "player"))


@subr("TTYECHO")
def s_ttyecho(interp, args):
    """<TTYECHO channel pred> -- turn typed-character echo off/on (ch11.8.2),
    according to whether pred is FALSE.  The state lives on the CHANNEL (the
    era line editor and <TYI> consult it -- in character mode the session owns
    the terminal's real ECHO bit); outside a tty session, also toggle the real
    terminal ECHO bit.  Returns the CHANNEL."""
    if args and len(args) > 1:
        try:
            args[0]._ttyecho = not T.is_false(args[1])
        except Exception:
            pass
    fd = getattr(interp, "_tty_fd", None)
    if fd is None and len(args) > 1:
        try:
            import sys
            if sys.stdin.isatty():
                fd = sys.stdin.fileno()
        except Exception:
            fd = None
    # inside a character-mode session (repl.tty_session) the ECHO bit stays
    # off and the line editor consults the channel flag; otherwise toggle the
    # real terminal bit
    if fd is not None and len(args) > 1 and not getattr(interp, "_tty_session", False):
        try:
            import termios
            attrs = termios.tcgetattr(fd)
            if T.is_false(args[1]):
                attrs[3] &= ~termios.ECHO
            else:
                attrs[3] |= termios.ECHO
            termios.tcsetattr(fd, termios.TCSANOW, attrs)
        except Exception:
            pass
    return args[0] if args else T.False_()


@subr("ECHOPAIR")
def s_echopair(interp, args):
    """<ECHOPAIR in out> -- tie an input CHANNEL to the output CHANNEL its editing
    echo goes to (ch11.8.1), and return the input CHANNEL.  The interactive listener
    routes its line-editing echo (rubout/^@/^D/^L, and typed characters) through
    this pairing, so a program can redirect or capture what an input channel echoes
    (e.g. to a file or capture CHANNEL); by default INCHAN is paired to OUTCHAN."""
    if not args:
        return T.False_()
    if len(args) > 1 and args[1] is not None:
        args[0]._echopair = args[1]
    return args[0]


# ITS radix-40 ("squoze") character codes: space 0-9 A-Z . $ %  -- the order
# MUDSAV;SQUOZE TAB55 decodes with (its symbol words name FINIS/MPOPJ/$TLOSE/
# NUMPRI with this charset and no other)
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
        v |= (args[1].value & 0xF) << 32       # DDT flag bits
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
        v = _squoze_table(interp).get(w) if w else None    # 0 = the empty name
        return T.Fix(v) if v is not None else T.False_()
    else:
        return T.False_()
    if not name:
        return T.False_()
    w = 0                                       # encode the name to its squoze
    for c in name.upper().ljust(6)[:6]:
        d = _SQUOZE_CHARS.find(c)
        if d < 0:
            return T.False_()
        w = w * 40 + d
    v = _squoze_table(interp).get(w)
    return T.Fix(v) if v is not None else T.False_()


@subr("IBEGIN-HACK")
def s_begin_hack(interp, args):
    """OPHACK's bracket, under an I- name so era source can own BEGIN-HACK.

    BTB;OPHACK's own BEGIN-HACK READBs the OPS.VEC/OPS.OVEC opcode tables and
    installs the ` read macro; when a tool supplies that, its <ENTRY
    BEGIN-HACK> must be free to claim the name, so pymdl's stand-in lives at
    IBEGIN-HACK and mudbug aliases it for the tools that need it.
    (BTB;OPHACK GBIN, a compiled helper we cannot load):
    on the era machine it prepared pure-space patching for the BTB opcode
    vectors; nothing to prepare here."""
    return T.Atom("T")


@subr("IEND-HACK")
def s_end_hack(interp, args):
    return T.Atom("T")


@subr("SET-PUR")
def s_set_pur(interp, args):
    """<SET-PUR> -- restore pure-page mapping mode (NOPURE's inverse);
    nothing to restore here.  Answers T."""
    return T.Atom("T")


@subr("REPURE")
def s_repure(interp, args):
    """<REPURE> -- write modified pure pages back (the PURITY companion of
    NOPURE).  Object-level purity has nothing to write back; answers T."""
    return T.Atom("T")


@subr("NOPURE")
def s_nopure(interp, args):
    """<NOPURE> -- keep pure space unmapped/writable while purification
    tooling (SUBRFY, PURITY) rewrites RSUBRs.  pymdl never page-maps pure
    storage, so the condition NOPURE establishes always holds; it answers T
    (the era SUBR is absent from the release-55 sources and symbol export --
    a later-MUDDLE addition the tools call defensively)."""
    return T.Atom("T")


@subr("LINPOS")
def s_linpos(interp, args):
    """<LINPOS channel> -- the current character position on the output line
    (CHANNEL slot 14); a compiled-only helper era tools use for layout."""
    ch = args[0] if args else None
    try:
        v = ch.nth(14)
        return v if isinstance(v, T.Fix) else T.Fix(0)
    except Exception:
        return T.Fix(0)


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
            slot = a.nth(1)                   # [code name decl]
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
            nm = "".join(chr(((ws[i] >> (30 - 6 * k)) & 0o77) + 0o40)
                         for k in range(6)).strip()
            if nm:
                tab.setdefault(nm, ws[i + 1])
    if not tab:                                  # no OPS.VEC: use the OP oblist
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


@subr("IBEGIN-MHACK")
def s_begin_mhack(interp, args):
    """MUDHAK's bracket -- the real behavior, from its surviving interpreted
    source (muddle/mudhak.2), not a no-op: install the '|' read-macro
    (MUDREFIN) in the READ-TABLE and give MUDREF its symbolic PRINTTYPE, so
    |SYMBOL| interpreter references read and print during assembler/UNASSM
    work."""
    rt = interp.gval("READ-TABLE") if interp.gassigned("READ-TABLE", None) else None
    if not isinstance(rt, T._Seq) or rt.length() < 128:
        rt = T.Vector([T.Fix(0) for _ in range(128)])
    interp.setg("READ-TABLE", rt)
    interp.set_lval("READ-TABLE", rt)
    rt.set(ord("|") + 1, interp.gval("MUDREFIN"))
    from .spec_subrs import s_printtype
    s_printtype(interp, [T.Atom("MUDREF"), interp.gval("MUDREF-PRINTER")])
    return T.Atom("T")


@subr("IEND-MHACK")
def s_end_mhack(interp, args):
    """The closing MUDHAK bracket (muddle/mudhak.2): remove the '|' read-macro
    and restore MUDREF to ordinary printing."""
    if interp.gassigned("READ-TABLE", None):
        rt = interp.gval("READ-TABLE")
        if isinstance(rt, T._Seq) and rt.length() > ord("|"):
            rt.set(ord("|") + 1, T.Fix(0))
    interp.__dict__.setdefault("_printtypes", {}).pop("MUDREF", None)
    return T.Atom("T")


@subr("UNAME")
def s_uname(interp, args):
    """<UNAME> -> the process's user name (ch23.2); pymdl's IPC identity name1."""
    return T.String(getattr(interp, "_uname", "player"))


@subr("JNAME")
def s_jname(interp, args):
    """<JNAME> -> the process's job name (ch23.2); pymdl's IPC identity name2."""
    # 23.2: a job name is SIXBIT -- <ASCII *40*>..<ASCII *137*>, no lowercase
    return T.String(getattr(interp, "_jname", "MDL").upper())


@subr("XJNAME")
def s_xjname(interp, args):
    """<XJNAME> -> intended job name; == <JNAME> off ITS (ch23.2)."""
    return T.String(getattr(interp, "_jname", "MDL").upper())


# --- exits (ch23.3): no superior process here, so these report failure ---------

@subr("LOGOUT")
def s_logout(interp, args):
    """<LOGOUT> -- only succeeds for a top-level/disowned process; pymdl is not,
    so it returns #FALSE () (ch23.3)."""
    return T.False_()


@subr("VALRET")
def s_valret(interp, args):
    """<VALRET string-or-fix> -- pass a message to MDL's superior (ch23.3).
    With the mini-DDT resident (the RDB tool loaded -- 'running under DDT',
    ch7.2) the string is DDT commands and the superior acts on them; with no
    superior it returns #FALSE ()."""
    ddt = getattr(interp, "_ddt", None)
    if ddt is not None and args and isinstance(args[0], T.String):
        ddt.valret(args[0].value)
        return T.Atom("T")
    return T.False_()


@subr("DEMSIG")
def s_demsig(interp, args):
    """<DEMSIG daemon:string> -- signal a system daemon to run; T if it exists,
    else #FALSE () (ch23.4.5).  pymdl has no ITS daemons, but a host may register
    one in ``interp.daemons`` (name -> a Python callable(interp, name), or an MDL
    applicable): DEMSIG then invokes it and returns T.  Unregistered names, and
    the default empty registry, give #FALSE -- the manual's "no such daemon"."""
    name = args[0].value if args and isinstance(args[0], T.String) else None
    cb = (getattr(interp, "daemons", None) or {}).get(name)
    if cb is None:
        if getattr(interp, "demsig_strict", False):    # dev: catch un-wired daemons
            raise MDLError("DEMSIG: no daemon registered (interp.daemons)", args[0]
                           if args else T.False_())
        return T.False_()
    if T.is_applicable(cb):                     # an MDL applicable registered as a daemon
        from .. import eval as _ev
        _ev.apply_evaluated(interp, cb, [])
    elif callable(cb):                          # a Python callback
        cb(interp, name)
    return T.Atom("T")


@subr("GET-NAME")
def s_get_name(interp, args):
    return T.False_()           # fall back to XUNAME in START


@subr("GETSYS")
def s_getsys(interp, args):
    return T.False_()


# --- ch22 storage management ------------------------------------------------
# pymdl's storage manager IS Python's collector, so these SUBRs act on it for
# real.  The storage unit is a Python heap object/block, not a PDP-10 word.

@subr("GC")
def s_gc(interp, args):
    """<GC min exh? ms-freq> (ch22.5) -- run the garbage collector now; returns
    the amount of storage reclaimed (unreachable objects found by the real
    collection).  An explicit *min* permanently changes the min-free parameter
    (also settable via BLOAT); *exh?* and *ms-freq* select/tune the mark-sweep
    algorithm in real MDL -- here every collection is already exhaustive.
    An explicit call is the manual's "copying" collection: with GC-MON on it
    prints the era's own GIN line (agc.mbt104: cause USER CALLED-, caller
    GC) and GOUT with the seconds appended (the later lineage's nicety;
    release 55 printed GOUT bare)."""
    import gc as _pygc
    import time as _time
    _gc_account(interp)
    if args and isinstance(args[0], T.Fix):
        interp._gc_min = args[0].value
    if len(args) > 2 and isinstance(args[2], T.Fix):
        interp._gc_msfreq = args[2].value
    interp._gc_user_count = getattr(interp, "_gc_user_count", 0) + 1
    mon = not T.is_false(getattr(interp, "_gc_mon", T.False_()))
    out = getattr(interp, "out", None)
    interp._gc_explicit = True          # the monitor callback stands down
    try:
        if mon and out is not None:
            out.write("GIN USER CALLED- GC \n")
        t0 = _time.monotonic()
        n = _pygc.collect()
        if mon and out is not None:
            out.write("GOUT %.3f\n" % (_time.monotonic() - t0))
    finally:
        interp._gc_explicit = False
    # 21.8.4: "GC occurs just after every garbage collection" -- deliver the
    # occurrence NOW (the 55 runs an <ON "GC" ...> handler before <GC>
    # returns), not at the next EVAL poll
    from .interrupts import _drain_gc
    _drain_gc(interp)
    return T.Fix(n)


@subr("BLOAT")
def s_bloat(interp, args):
    """<BLOAT fre stk lcl glb typ sto pstk min plcl pglb ptyp imp pur dpstk dstk>
    (ch22.6) -- ensure at least *fre* words of free movable storage (storage here
    grows on demand, so the guarantee holds without a collection); the
    second-line arguments permanently set the GC parameters.  Returns the free
    movable storage now guaranteed available."""
    vals = [a.value if isinstance(a, T.Fix) else 0 for a in args]
    params = ("_gc_min", "_gc_plcl", "_gc_pglb", "_gc_ptyp",
              "_gc_imp", "_gc_pur", "_gc_dpstk", "_gc_dstk")
    for name, v in zip(params, vals[7:]):
        setattr(interp, name, v)
    # NOTE `_gc_dpstk` is RECORDED and not reported: the era's internal stack
    # is the PDP-10 pushdown stack, and pymdl's analog is Python's own, whose
    # capacity BLOAT-STAT reads live from the recursion limit.  `_gc_imp` IS
    # reported, because "immovable storage" has no pymdl referent at all and
    # a program's own request is the only meaningful number available.
    fre = vals[0] if vals else 0
    return T.Fix(max(fre, getattr(interp, "_gc_min", 8192)))


def _purify_mark(interp, obj):
    """Transitively mark *obj*'s storage pure (ch22.9.2): every backing store
    reachable from it becomes read-only and permanently referenced (never
    collected)."""
    seen = set()
    work = [obj]
    while work:
        v = work.pop()
        if id(v) in seen or v is None:
            continue
        seen.add(id(v))
        if isinstance(v, (T._Seq, T.String)):
            T._PURE_STORES[id(v.store)] = v.store
            if isinstance(v, T._ConsList):        # follow PUTREST-linked spines
                node, hops = v, 0
                while isinstance(node, T._ConsList) and not node._empty():
                    T._PURE_STORES[id(node.store)] = node.store
                    work.append(node.store[node.offset])
                    node = node._rest()
                    hops += 1
                    if hops > T._CYCLE_CAP:
                        break
            elif not isinstance(v, T.String):
                work.extend(v.store)


@subr("PURIFY")
def s_purify(interp, args):
    """<PURIFY any-1 ... any-N> (ch22.9.2) -- make the arguments (and their
    components) pure: sharable, permanently retained, ignored by the
    collector; returns the last.  In the CREATING session purified storage
    stays writable -- the era witness is SUBRFY itself, which PURIFYs its
    RSUBRs and then rewrites their code words in pass 2; the
    ATTEMPT-TO-MUNG-PURE-STRUCTURE fault belongs to pure pages MAPPED IN
    from an FBIN (T._LOCKED_STORES).  No argument may be of PRIMTYPE
    PROCESS/LOCD/ASOC or live on the control stack."""
    for a in args:
        if isinstance(a, (T.Process, T.Locative, T.Asoc)):
            raise MDLError("PURIFY: argument of PRIMTYPE PROCESS/LOCD/ASOC", a)
        if getattr(a, "_activation", None) is not None:   # a stack TUPLE
            raise MDLError("PURIFY: argument lives on the control stack", a)
    for a in args:
        _purify_mark(interp, a)
    return args[-1] if args else T.False_()


@subr("PURE?")
def s_pure_p(interp, args):
    """<PURE? any> (env-manual 3.10.4, the UNLINK package's compiled UNPURE
    routine) -- is the object in pure storage?  T for a structure whose backing
    store was PURIFYed; #FALSE otherwise.  "Only meaningful for structures"."""
    o = args[0] if args else T.False_()
    if isinstance(o, (T._Seq, T.String)) and id(o.store) in T._PURE_STORES:
        return T.Atom("T")
    return T.False_()


@subr("HASHER")
def s_hasher(interp, args):
    """The compiled hash primitive (ITS "MUDDLE;HASHER NBIN", FLOADed by
    CLEAN) -- the REAL algorithm, from its surviving assembler source
    (muddle/hasher.ujil05): seed C with the 36-bit word of the FLOAT 3.1457,
    then per 7-bit character <TSC C D> / <ROT C (D)>: XOR the character into
    the LEFT half (the swapped mask) and rotate left by the character code.
    A STRING hashes its characters.  The era ATOM path hashed the atom's
    in-core value words -- address-dependent machine state with no analog
    here -- so an ATOM hashes its PNAME by the same character algorithm
    (deterministic, which is all CLEAN's bucketing needs).  Returns TYPE
    WORD (the source's TWORD); the DECL restricts arguments to
    <OR <PRIMTYPE ATOM> <PRIMTYPE STRING>>."""
    obj = args[0] if args else T.False_()
    if isinstance(obj, T.Atom):
        text = obj.name
    elif getattr(obj, "primtype", None) == T.STRING_PT:
        text = obj.value
    else:
        raise MDLError("HASHER: argument must be PRIMTYPE ATOM or STRING", obj)
    w36 = (1 << 36) - 1
    c = T.float_to_word(3.1457)
    for ch in text:
        d = ord(ch) & 0x7F
        c ^= d << 18                       # TSC: complement under the swapped char
        r = (d & 0xFF) % 36                # ROT count from E, mod the word size
        if r:
            c = ((c << r) | (c >> (36 - r))) & w36
    w = T.Fix(c - (1 << 36) if c & (1 << 35) else c)
    w.type_name = "WORD"
    return w


@subr("PUREQ")
def s_pureq(interp, args):
    """The compiled purity predicate (ITS "MUDDLE;PUREQ NBIN", FLOADed by the
    PURITY/CLEAN packages): is the object in pure storage?  Same answer as
    PURE? over ch22's purity marking."""
    return s_pure_p(interp, args)


@subr("UNPURIFY")
def s_unpurify(interp, args):
    """<UNPURIFY pure-object> (env-manual 3.10.4) -- make the storage of a
    PRIMTYPE VECTOR/UVECTOR object writable again ("defeat the safety
    interlock").  A non-pure argument is left alone (step 1 of the ITS
    algorithm).  As on ITS, the unpurified storage is still never reclaimed --
    "the MDL garbage collector does not examine unpurified objects"."""
    o = args[0] if args else T.False_()
    if getattr(o, "primtype", None) not in ("VECTOR", "UVECTOR"):
        raise MDLError("UNPURIFY needs a PRIMTYPE VECTOR or UVECTOR", o)
    store = T._PURE_STORES.pop(id(o.store), None)
    if store is not None:
        interp.__dict__.setdefault("_unpurified_keep", []).append(store)
    return T.Atom("T")


def _gc_account(interp):
    """The cumulative-reclaim accumulator: a lightweight gc callback that
    sums what the REAL collector reclaims, so BLOAT-STAT's "used since
    start" is genuinely cumulative (current + everything ever freed)."""
    if getattr(interp, "_gc_acct_cb", None) is None:
        import gc as _pygc

        def _cb(phase, info):
            if phase == "stop":
                interp._gc_reclaimed_total = (
                    getattr(interp, "_gc_reclaimed_total", 0)
                    + info.get("collected", 0))
        interp._gc_acct_cb = _cb
        _pygc.callbacks.append(_cb)


@subr("BLOAT-STAT")
def s_bloat_stat(interp, args):
    """<BLOAT-STAT uvector> (ch22.7) -- fill a length-27 UTYPE-FIX UVECTOR
    with storage statistics, in release 55's own layout (stbuil.mcr003
    BLOATSTAT: slots 1-8 the BSTGC pressure-cause counters -- GCNO+0, the
    USER CALLED count, is EXCLUDED by the era's own copy, oracle-verified
    on the live MDL 55 -- and slots 9-27 the BSTAT area in address order,
    which is also the manual's list).  Every slot is a live measurement:
    "word" here is a Python allocation-block equivalent; the control stack
    is the real tuple stack; immovable/internal space is the persistent
    Machine's regions when built, else the era initial sizes."""
    import gc as _pygc
    import sys as _sys
    _gc_account(interp)
    blocks = _sys.getallocatedblocks()
    prev_blocks = getattr(interp, "_stat_blocks", blocks)
    interp._stat_blocks = blocks
    hi = max(getattr(interp, "_stat_hiwater", blocks), blocks)
    interp._stat_hiwater = hi
    # cumulative allocation, observed: each BLOAT-STAT adds the growth plus
    # what the collector reclaimed since the last look (freed words were
    # allocated words) -- monotone by construction, era USEFRE semantics
    r = getattr(interp, "_gc_reclaimed_total", 0)
    cumulative = interp.__dict__.get("_stat_cum")
    if cumulative is None:
        cumulative = blocks
    else:
        cumulative += max(0, (blocks - interp._stat_cum_blocks)
                          + (r - interp._stat_cum_reclaimed))
    interp._stat_cum = cumulative
    interp._stat_cum_blocks = blocks
    interp._stat_cum_reclaimed = r
    # the control stack = the ch9 tuple stack, in real words
    ts = interp.__dict__.get("_tuple_stack")
    tsp = getattr(interp, "_tuple_sp", 0)
    tlen = len(ts) if ts is not None else getattr(interp, "_gc_dstk", 4096)
    tphi = max(getattr(interp, "_stat_tp_hi", 0), tsp)
    interp._stat_tp_hi = tphi
    from .spec_subrs import _BUILTIN_PRIMTYPE
    ntypes = len(_BUILTIN_PRIMTYPE) + len(getattr(interp, "newtypes", {}))
    nlcl = sum(1 for s in interp.lvals.values() if s)
    plcl = getattr(interp, "_gc_plcl", 64)
    pglb = getattr(interp, "_gc_pglb", 64)
    ptyp = getattr(interp, "_gc_ptyp", 32)
    # immovable + internal: the Machine's regions when it exists
    m = interp.__dict__.get("_pdp10_m")
    if m is not None:
        from .. import pdp10 as _P
        code_used = m._code_next - _P._CODE_BASE
        heap_used = m._marshal.free - _P._DATA_BASE
        sto_used = code_used + heap_used
        sto_free = max(0, _P._DATA_BASE - m._code_next)
        sto_total = sto_used + sto_free
    else:
        # NO MACHINE: pymdl has no immovable region at all.  Every object is a
        # Python object on one heap, and "immovable storage" is a PDP-10
        # notion -- code and STORAGE pages the collector could not move.
        # This used to answer the era's initial 1024, which reports storage
        # that does not exist; 0 is the truthful figure, and it is the same
        # answer dbmain gives for the FIXUP data base ("truthfully empty")
        # and for free-storage figures ("truthfully zero: a directory-backed
        # base has no internal storage to fragment").
        # ch22.6's BLOAT can REQUEST an immovable size; honour that if a
        # program set one, so the BLOAT -> BLOAT-STAT connection survives.
        # Absent a request the figure is 0, not the era's initial 1024.
        sto_total = sto_free = getattr(interp, "_gc_imp", 0)
    # The era's "internal stack" is the PDP-10 pushdown stack (P).  pymdl HAS
    # an analog and it is measurable, so measure it rather than repeat the
    # era's initial 512: Python's own stack, whose capacity is the recursion
    # limit and whose use is the current frame depth.
    pstk = _sys.getrecursionlimit()
    pdepth = 0
    try:
        _f = _sys._getframe()
        while _f is not None and pdepth < pstk:
            pdepth += 1
            _f = _f.f_back
    except Exception:
        pdepth = 0
    interp._stat_p_hi = max(getattr(interp, "_stat_p_hi", 0), pdepth)
    # pressure-cause GCs: the REAL collector's cycles minus explicit <GC>
    # calls (the era excludes USER CALLED from these counters)
    ncoll = sum(s["collections"] for s in _pygc.get_stats())
    user = getattr(interp, "_gc_user_count", 0)
    stat = [0] * 27
    stat[0] = max(0, ncoll - user)      # 1: movable-exhaustion collections
    #    2-8: stack/vector overflow causes -- cannot occur here; honestly 0
    stat[8] = blocks                    # 9: NOWFRE  movable storage words
    stat[9] = max(0, blocks - prev_blocks)   # 10: CURFRE since last stat
    stat[10] = hi                       # 11: MAXFRE max ever existing
    stat[11] = cumulative               # 12: USEFRE used since MDL began
    stat[12] = tlen                     # 13: NOWTP  control-stack size
    stat[13] = tsp                      # 14: CURTP  in use
    stat[14] = tphi                     # 15: CTPMX  max ever reached
    stat[15] = nlcl + plcl              # 16: NOWLVL top-level LVAL slots
    stat[16] = nlcl                     # 17: CURLVL existing
    stat[17] = len(interp.gvals) + pglb  # 18: NOWGVL global-vector slots
    stat[18] = len(interp.gvals)        # 19: CURGVL GVALs existing
    stat[19] = ntypes + ptyp            # 20: NOWTYP TYPE-vector slots
    stat[20] = ntypes                   # 21: CURTYP TYPEs existing
    stat[21] = sto_total                # 22: NOWSTO immovable storage words
    stat[22] = sto_free                 # 23: CURSTO unused
    stat[23] = sto_free                 # 24: CURMAX largest contiguous block
    stat[24] = pstk                     # 25: NOWP   internal-stack capacity
    stat[25] = pdepth                   # 26: CURP   in use, right now
    stat[26] = getattr(interp, "_stat_p_hi", 0)   # 27: CPMX max ever
    vec = args[0] if args and isinstance(args[0], T._Seq) else None
    cells = [T.Fix(v) for v in stat]
    if vec is not None and vec.length() >= 27:
        for i, c in enumerate(cells):
            vec.set(i + 1, c)
        return vec
    return T.Uvector(cells)


@subr("QUIT")
def s_quit(interp, args):
    raise SystemExit(0)


# RANDOM is MDL's actual generator (mdl-1971-1987 mudsys/arith.mbd092, MFUNCTION
# RANDOM): a two-word (RHI,RLOW) shift-XOR recurrence.  Each call --
#   RLOW := old RHI
#   out  := ((RHI,RLOW) shifted right 1, low word) XOR old RHI ;  RHI := out
# -- and returns *out* sign-extended to a FIX.  The default seeds are the exact
# values that module ships, so a fresh interpreter reproduces MDL's debugging
# sequence bit-for-bit; <RANDOM s1 s2> resets the seeds (s1->RHI, s2->RLOW), and
# <RANDOM s1> resets RHI only, both matching the arg dispatch in the SUBR.
_RAND_MASK = (1 << 36) - 1
_RAND_DEFAULT = (0o267762113337, 0o155256071112)      # RHI, RLOW (arith.mbd092:848-849)


def _rand_state(interp):
    st = interp.__dict__.get("_rand")
    if st is None:
        st = list(_RAND_DEFAULT)
        interp._rand = st
    return st


def seed_random(interp, seed=None):
    """Re-seed RANDOM at the Python level.  By default RANDOM is deterministic
    (manual 3.5: a fresh MDL always returns the same sequence -- now MDL's *own*
    default sequence); call this -- e.g. from an embedder or `repl --random` -- to
    vary play across runs.  ``seed`` None draws real entropy; an int gives a
    chosen, reproducible stream."""
    import os
    s = int(seed) if seed is not None else int.from_bytes(os.urandom(9), "big")
    hi, lo = s & _RAND_MASK, (s >> 36) & _RAND_MASK
    interp._rand = [hi or 0o1234567, lo]


@subr("RANDOM")
def s_random(interp, args):
    """<RANDOM [seed1 [seed2]]> -> a FIX uniformly over the whole (signed) FIX range
    (manual 3.5).  MDL's exact two-word shift-XOR generator (arith.mbd092); a fresh
    interpreter reproduces MDL's default sequence, and seed_random() varies it."""
    st = _rand_state(interp)
    if args and isinstance(args[0], T.Fix):               # seed1 -> RHI
        st[0] = args[0].value & _RAND_MASK
        if len(args) > 1 and isinstance(args[1], T.Fix):  # seed2 -> RLOW
            st[1] = args[1].value & _RAND_MASK
    a, b = st[0], st[1]
    st[1] = a                                             # RLOW := old RHI
    b_shifted = ((b >> 1) | ((a & 1) << 35)) & _RAND_MASK  # LSHC (RHI,RLOW) >> 1, low word
    out = (b_shifted ^ a) & _RAND_MASK                    # XOR old RHI -> output = new RHI
    st[0] = out
    return T.Fix(out - (1 << 36) if out & (1 << 35) else out)   # sign-extend to a FIX


_CHAN_SEQ = [2]                        # 1 and 2 are the terminal's (appendix 5)


def _next_channel_number():
    """11.2.8: slot 1 is the "channel number (ITS) or JFN", and the 55 hands
    out a fresh one per OPEN -- its first disk channel is 4, not another 1."""
    _CHAN_SEQ[0] += 1
    return _CHAN_SEQ[0]


def _channel(status=196691):
    """A CHANNEL with the era's own shape (11.2.8): elements 1-19 are the
    visible structure, and BELOW them sit element 0 (device-dependent
    information) and element -1 (the transcript-channel LIST) -- reachable
    only through <NTH <TOP channel> 1|2>, which is why the object is a VIEW
    at offset 2 of a 21-element store (the 55: <LENGTH ch> is 19, <LENGTH
    <TOP ch>> is 21, and <NTH <TOP ch> 1> is a LIST).

    Field 3 is the open/status word; the high-score RECORD loop polls it --
    196691 means 'done/idle' so RECORD's <RETURN T> fires instead of looping
    forever on an IPC server we don't have."""
    store = [T.List([]), T.Fix(0)] + [T.Fix(0) for _ in range(19)]
    v = T.Vector(store).view(2)
    v.set(3, T.Fix(status))
    v.set(13, T.Fix(80))               # line length (rightmost column) -- PP reads <13 ch>
    v.set(14, T.Fix(0))                # current output column -- PP reads <14 ch>
    v.set(18, T.Fix(10))               # radix for FIX conversion (11.2.8)
    v.set(19, T.String(""))            # buffer / internal source-sink
    return v.chtype("CHANNEL")


def _gval_str(interp, name):
    try:
        v = interp.gval(name)
        return v.value if isinstance(v, T.String) else ""
    except Exception:
        return ""


def _value_str(interp, name):
    """<VALUE name> as a string: the LVAL if assigned, else the GVAL, else ""
    (the ch11.2.1 name-defaulting rule)."""
    try:
        if interp.assigned(name):
            v = interp.lval(name)
            return v.value if isinstance(v, T.String) else ""
    except Exception:
        pass
    return _gval_str(interp, name)


def _parse_filespec(parts):
    """Parse OPEN's file arguments (everything after the mode) into
    (dev, sname, fn1, fn2) -- four STRINGs, "" when absent.

    Two forms are accepted (ch11.2.1):
      * the multi-argument form  <OPEN mode name1 name2 device sname>; and
      * a single filespec STRING in ITS or Tenex/TOPS-20 syntax --
          DEV:SNAME;FN1 FN2   DEV:FN1 FN2   SNAME;FN1 FN2   FN1 FN2   (ITS)
          DEV:<DIR>FN1.FN2     FN1.FN2       FN1                      (TOPS-20)
    A second name of ">" or "<" is the ITS 'next/highest version' marker, not a
    real extension.  Everything here is reversible: a filespec rebuilt from the
    resolved name slots -- <STRING <10 ch> ";" <7 ch> " " <8 ch>>, as MUDINQ and
    NPCK do -- re-parses to the same (sname, fn1, fn2), hence the same file."""
    strs = [p.value for p in parts if isinstance(p, T.String)]
    if not strs:
        return "", "", "", ""            # all four names default (11.2.1)
    if len(strs) >= 2:                                   # name1 name2 [dev] [snm]
        dev = strs[2] if len(strs) > 2 else ""
        sname = strs[3] if len(strs) > 3 else ""
        return dev, sname, strs[0], strs[1]
    s = strs[0].strip()
    dev = sname = ""
    if ":" in s:                                         # device prefix
        dev, _, s = s.partition(":")
    if s.startswith("<") and ">" in s:                   # TOPS-20 <DIR>
        sname, _, s = s[1:].partition(">")
    elif ";" in s:                                       # ITS SNAME;
        sname, _, s = s.partition(";")
    s = s.strip()
    if " " in s:                                         # ITS FN1 FN2
        fn1, _, fn2 = s.partition(" ")
        fn2 = fn2.strip()
    elif "." in s:                                       # TOPS-20 FN1.FN2
        fn1, _, fn2 = s.rpartition(".")
    else:
        fn1, fn2 = s, ""
    return dev, sname, fn1, fn2


def _fname(fn1, fn2):
    """The filesystem leaf for a parsed (fn1, fn2), lowercased.  A ">"/"<" version
    marker (or an empty second name) means 'no explicit extension'."""
    if fn2 and fn2 not in (">", "<"):
        return (fn1 + "." + fn2).lower()
    return fn1.lower()


def _qlook_versions(dirpath, fn1, want):
    """ITS's own `>` / `<` resolution (DSK disk.1228 QLOOK5/QLOOK7): every
    file with this FN1 is a candidate; the sort key is the FN2 up through
    its TRAILING DIGITS compared as a right-adjusted SIXBIT word, with the
    peeled alpha tail as tiebreak, and an FN2 with NO digits ranks LEAST for
    `>` and GREATEST for `<` -- so `UNLINK >` really does resolve to UNLINK
    PLAN in a directory holding only that.  Returns the chosen path, or
    None."""
    import os
    import re as _re
    try:
        names = os.listdir(dirpath)
    except OSError:
        return None
    pre = fn1.lower() + "."
    cands = [n for n in names if n.lower().startswith(pre)
             and os.path.isfile(os.path.join(dirpath, n))]
    if not cands:
        return None

    def key(name):
        fn2 = name[len(pre):]
        m = _re.match(r"^(.*?)(\d+)([^\d]*)$", fn2)
        if not m:
            # no digits: LEAST for '>' and GREATEST for '<' -- avoided in
            # favour of any numbered file, but a legitimate answer alone
            return ((0, 0, fn2.upper()) if want == ">"
                    else (1, 0, fn2.upper()))
        head, digits, tail = m.groups()
        # right-adjusted SIXBIT of the name through its digits
        word = 0
        for ch in (head + digits).upper()[-6:].rjust(6):
            word = (word << 6) | ((ord(ch) - 0o40) & 0o77)
        return ((1, word, tail.upper()) if want == ">"
                else (0, word, tail.upper()))

    cands.sort(key=key)
    return os.path.join(dirpath, cands[-1 if want == ">" else 0])


def _candidate_paths(interp, parts):
    """An OPEN filespec -> candidate filesystem paths under the file root.  The
    sname (explicit, else the ,SNM global) maps to a subdir, exactly how the repo
    mirrors ``LCF;`` -> ``lcf/`` (so ``DSK:MDL;MADADV INFO`` ->
    ``<root>/mdl/madadv.info``); the bare root is a fallback.

    The SYSTEM library directories -- Tenex ``PS:<MDLLIB>`` and ITS
    ``LIBMUD;`` (npck's default L-SEARCH-PATH names both) -- additionally
    resolve to the shipped trees, AFTER any file-root candidate (the local
    site shadows the installation, era-style).  Both names reach the SAME
    library, ``mdl/mdllib/`` -- one library, called LIBMUD; on ITS and
    PS:<MDLLIB> on Tenex -- and ``LIBMUD;`` additionally reaches
    ``mdl/libmud/``, which holds the library system's own sources, as the era
    LIBMUD; directory did beside its database."""
    import os
    root = getattr(interp, "_file_root", None)
    p = _parse_filespec(parts)
    if p is None:
        p = ("", "", "", "")
    dev, sname, fn1, fn2 = p
    # ch11.2.1: absent name parts default to the VALUEs of NM1/NM2/SNM (the
    # lexical bindings first) -- nlup binds NM2 so "SNM;_LIBMUD" resolves to
    # _libmud.nlib, and its OPEN-DAT-FILE gets " DAT" the same way
    if not fn1:
        fn1 = _value_str(interp, "NM1") or "INPUT"   # 11.2.1's own fallback
    if not fn2:
        fn2 = _value_str(interp, "NM2")
    snm = sname or _value_str(interp, "SNM") or _gval_str(interp, "SNM")
    fname = _fname(fn1, fn2)
    version = fn2 if fn2 in (">", "<") else None
    out = []
    dirs = []
    if root:
        if snm:
            dirs.append(os.path.join(root, snm.lower()))
        dirs.append(root)
    if version is not None:
        # `FN1 >` / `FN1 <`: resolve the version among the real files here
        for d in dirs:
            hit = _qlook_versions(d, fn1, version)
            if hit is not None:
                out.append(hit)
    for d in dirs:
        out.append(os.path.join(d, fname))
    if not snm and fn1.lower() == "libmud":
        # 4.1.1's FIRST search-path element is the bare string "LIBMUD": the
        # user's PERSONAL library, on <SNAME>, searched BEFORE the public one.
        # pymdl's own packages -- the pymacs above all, which no era database
        # can hold -- are exactly that: a personal library, not a rival public
        # one.  Serving them here is what the era provides for, and it is why
        # they need not masquerade as a second system library.
        out.append(os.path.join(_MDLLIB, fname))
    if snm and snm.lower() in ("mdllib", "libmud"):
        # ONE library, under the name each system called it.  LIBMUD; also
        # reaches mdl/libmud/, which still holds the library system's own
        # sources -- the era directory kept them beside the database.
        if snm.lower() == "libmud":
            out.append(os.path.join(_LIBMUD, fname))
        out.append(os.path.join(_MDLLIB, fname))
    if snm and snm.lower() == "mudbug":
        # the tools' own help files (env-manual 3.2's EDIT ? / ??): the era
        # names carry '?', which no host filesystem likes -- vendored as
        # mudbug/help/edit_q and edit_qq
        leaf = fn1.lower().replace("?", "_q" if fn1.count("?") == 1 else "_qq")
        if "?" in fn1:
            leaf = fn1.lower().replace("??", "_qq").replace("?", "_q")
        out.append(_os.path.join(_MUDBUG_HELP, leaf))
    if snm and snm.lower() in ("clr", "btb", "muddle"):
        # the era helper binaries the tools FLOAD (CLR;BYTER NBIN,
        # BTB;LOC NBIN, MUDDLE;RAND NBIN, ...).  The tree mirrors the ITS SNAME
        # layout, so a sname resolves to the directory of that name; the
        # siblings are tried too because a file's era home is not always the
        # sname the caller asks under (BTB;LOC NBIN lives in MUDDLE; on
        # 9006255).  All AFTER any file-root candidate, so a mounted corpus
        # still wins.
        # The era helper binaries the tools FLOAD (CLR;BYTER NBIN, MUDDLE;RAND
        # NBIN, ...) are PDP-10 machine code, so they are not shipped in the
        # package: pymdl must be installable and runnable without any era
        # material present.  A harness that wants them points PYMDL_PDP10_DATA
        # at a tree of ITS SNAME directories (tests/conftest.py does).  Running
        # era code stays possible; requiring it does not.
        # PYMDL_PDP10_DATA may name SEVERAL archive roots (os.pathsep): the era
        # helpers are spread over tapes -- MUDDLE; on one, CLR; on another --
        # and nothing in the tree carries them, so a caller points at whichever
        # archives it has.
        data = _os.environ.get("PYMDL_PDP10_DATA")
        for root_dir in (data.split(_os.pathsep) if data else ()):
            seen = []
            for d in (snm.lower(), "muddle", "clr", "btb"):
                if d not in seen:
                    seen.append(d)
                    out.append(os.path.join(root_dir, d, fname))
    return out


def _set_channel_names(interp, ch, parts, path=None):
    r"""Record an OPENed file's names in the CHANNEL's name slots (ch11.2.8.1):
    3/4/5/6 = name1/name2/device/sname *arguments*, 7/8/9/10 = the *resolved*
    names.  Per the manual these are all of TYPE STRING on a successful open, so
    every one is a STRING (empty when absent), never the vector's initial FIX-0.

    The layout is what the authentic programs expect: slot 7 = first file name,
    slot 8 = second file name (bare, e.g. "ZIL"), slot 9 = device, slot 10 =
    directory -- so MAT's MAKE-FILENAME <STRING <9> !\: !\< <10> !\> <7> !\. <8>>,
    NPCK's <STRING <9> !\: <10> !\; <7> !\  <8>>, and MUDINQ's reply
    <STRING <10> ";" <7> " " <8>> all rebuild a valid, re-openable filespec.  The
    real directory is the subdir actually used under the file root (so the rebuilt
    filespec reopens the *same* file); the real device defaults to the ITS "DSK"."""
    import os
    p = _parse_filespec(parts)
    if p is None:
        return
    dev, sname, fn1, fn2 = p
    real_dir = sname
    root = getattr(interp, "_file_root", None)
    if path and os.path.dirname(os.path.abspath(path)) == _MDLLIB:
        # the shipped system library: its real directory is MDLLIB, so a
        # rebuilt filespec re-resolves there even with no file root
        real_dir = "MDLLIB"
        if not fn1:
            fn1 = os.path.splitext(os.path.basename(path))[0]
    elif path and root:
        d = os.path.dirname(os.path.abspath(path))
        real_dir = "" if d == os.path.abspath(root) else os.path.basename(d).upper()
        if not fn1:
            fn1 = os.path.splitext(os.path.basename(path))[0]
    S = T.String
    # slots 7/8 are the RESOLVED names: a ">"/"<" version marker in the
    # argument resolves to the real file's second name (DFL's UN-DFL
    # compares <8 .ICH> with <8 .OCH> to see whether a later version exists)
    rfn1, rfn2 = fn1, fn2
    if path and fn2 in (">", "<"):
        base = os.path.basename(path)
        stem, _, ext = base.partition(".")
        rfn1, rfn2 = (fn1 or stem), ext        # as the file is named on disk
    for slot, val in ((3, fn1), (4, fn2), (5, dev), (6, sname),
                      (7, rfn1), (8, rfn2), (9, dev or "DSK"), (10, real_dir)):
        ch.set(slot, S(val))


def _net_spec(args):
    """(host, port, listen?) for an OPEN NET call, or None if it isn't one.
    "NET:host:port" connects ("*"/empty host listens); bare "NET" with the
    classic <local "NET" foreign> listens when foreign is -1 (a FIX foreign host
    has no modern meaning -> (None,...) => unsupported)."""
    for i, a in enumerate(args):
        if isinstance(a, T.String) and a.value.upper().startswith("NET"):
            v = a.value
            if len(v) > 3 and v[3] == ":":                 # "NET:host:port"
                bits = v[4:].split(":")
                host = bits[0]
                port = int(bits[1]) if len(bits) > 1 and bits[1].lstrip("-").isdigit() else 0
                return (host, port, host in ("", "*"))
            local = args[i - 1].value if i > 0 and isinstance(args[i - 1], T.Fix) else 0
            foreign = args[i + 1].value if i + 1 < len(args) and isinstance(args[i + 1], T.Fix) else -1
            return ("", local, True) if foreign == -1 else (None, 0, False)
    return None


def _net_open(interp, mode, spec):
    import socket
    host, port, listen = spec
    ch = _channel(); ch.set(1, T.Fix(_next_channel_number()))
    ch._net_mode = "READ" if mode.startswith("READ") else "PRINT"
    try:
        if listen:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(("127.0.0.1", port)); srv.listen(1)
            ch._net_listen = srv
            ch.set(2, T.Fix(srv.getsockname()[1]))         # the actual local port
        elif host is None:
            return T.False_([T.String("NET: use NET:host:port to connect"),
                             T.Fix(0), T.Fix(0)])
        else:
            ch._net_sock = socket.create_connection((host or "127.0.0.1", port))
    except OSError as e:
        return T.False_([T.String(str(e)), T.Fix(0), T.Fix(0)])
    interp.__dict__.setdefault("_channels", []).append(ch)
    return ch


@subr("NETSTATE")
def s_netstate(interp, args):
    """<NETSTATE channel> -> [state close-code bits-available] (ch11.10.1).
    state: 1 connected, 2 listening, 0 closed; bits = available input * 8."""
    import select, socket as _s
    ch = args[0] if args else None
    sock = getattr(ch, "_net_sock", None)
    state = 1 if sock is not None else (2 if getattr(ch, "_net_listen", None) else 0)
    bits = 0
    if sock is not None:
        try:
            r, _, _ = select.select([sock], [], [], 0)
            if r:
                bits = len(sock.recv(65536, _s.MSG_PEEK)) * 8
        except OSError:
            state = 0
    return T.Uvector([T.Fix(state), T.Fix(0), T.Fix(bits)])


@subr("NETACC")
def s_netacc(interp, args):
    """<NETACC channel> — accept a connection on a listening NET channel; returns
    the channel (now connected), or #FALSE (ch11.10.2)."""
    ch = args[0] if args else None
    srv = getattr(ch, "_net_listen", None)
    if srv is None:
        return T.False_()
    try:
        conn, _addr = srv.accept()
    except OSError:
        return T.False_()
    ch._net_sock = conn
    return ch


@subr("NETS")
def s_nets(interp, args):
    """<NETS channel> — force buffered network output out (ch11.10.3).  TCP
    sendall already flushes, so this just returns its argument."""
    return args[0] if args else T.False_()


def _maybe_nbin(ch, path):
    """Era binary files are itstar-evacuated 36-bit images: an .nbin object
    file (ch19.8) or a LIBMUD .dat datfile (ch4.1.6).  Decode and serve the
    words' 5-chars-per-word ASCII rendering as the channel text, so the
    reader's char position maps to the era character position (the .nlib
    ACCPTRs count era characters, and a packed CRLF is two of them) and, for
    NBIN, the control-C handler can reach the raw words."""
    low = path.lower()
    _log = _os.environ.get("PYMDL_BINARY_LOG")
    if _log and low.endswith((".nbin", ".fbin", ".xbin", ".ibin", ".gbin")):
        # which era OBJECT FILES a run actually reaches -- the punch list for a
        # pure-Python baseline is the ones we cannot rebuild from source
        with open(_log, "a") as _fh:
            _fh.write(_os.path.basename(path) + "\n")
    # ".file" is the pure-mapping library pair (MUDSAV;SAV FILE / FIXUP FILE,
    # ch4.2); ".sav55"/".fix55"-style names are the demon's between-dumps
    # recovery copies of individual database 'files' (MUDRST, MUDTMP).
    # Beyond the known extensions, sniff CONTENT: an itstar-evacuated
    # binary file's first byte is in the 0o360-0o377 word-marker family,
    # where a text file starts ASCII -- the era's own binaries under odd
    # names (MUDBUG;DFL CRUFT is ordinary NBIN-mechanism binary) load the
    # same way.
    import re
    # ".nbin" sniffs too, rather than being forced: a real NBIN always starts
    # with a word marker, so nothing changes for one -- but it lets a source
    # file stand in for an object file under the name its FLOAD asks for, which
    # is how the era compiler is loaded from MDL sources instead of binaries.
    # ".dat"/".nlib"/".file" stay forced: those are era databases whose decoded
    # form IS text, so a leading "<" says nothing about them.
    if not (low.endswith((".dat", ".nlib", ".file"))
            or re.search(r"\.(sav|fix)\d+$", low)):
        try:
            with open(path, "rb") as f:
                lead = f.read(1)
        except OSError:
            return
        if not lead or lead[0] < 0o360:
            return
    from .. import its36
    try:
        import os
        st = os.stat(path)
        key = (path, st.st_mtime_ns, st.st_size)
        hit = _era_cache.get(key)
        if hit is None:
            words = its36.decode(open(path, "rb").read())
            hit = (words, "".join(its36.ascii_word(w) for w in words))
            if len(_era_cache) >= 4:            # the databases are megawords;
                _era_cache.pop(next(iter(_era_cache)))   # keep a small LRU
            _era_cache[key] = hit
    except Exception:
        return
    words, rendering = hit
    if low.endswith(".nbin") or not (
            low.endswith((".dat", ".nlib", ".file"))
            or re.search(r"\.(sav|fix)\d+$", low)):
        ch._nbin_words = words        # code sections: the ^C handler reads
    ch._era_words = words             # the raw words (content-sniffed files
    ch._filedata = rendering          # are code, not database, formats)


_era_cache = {}


def _open_fail(parts, reason="FILE NOT FOUND"):
    """OPEN's failure value, ch11.2.1: #FALSE (reason:string file-spec:string
    status:fix).  The status stays a FIX -- RECOPEN probes <3 .CH> for the
    ITS-specific error codes and must fall through on this generic one."""
    parsed = _parse_filespec(parts) or ("", "", "", "")
    dev, snm, fn1, fn2 = parsed
    spec = "%s:%s%s%s" % (dev or "DSK", snm + ";" if snm else "",
                          fn1, " " + fn2 if fn2 else "")
    # status 0o4000000 is the ITS "file not found" code -- era code tests it
    # (nlup's HARD-LOCK creates the lock file when it sees exactly this)
    return T.False_([T.String(reason), T.String(spec), T.Fix(0o4000000)])


@subr("OPEN")
def s_open(interp, args):
    """<OPEN mode name1 name2 dev snm>.  Serves real files under the version's
    file root: READ/READB -> a read channel (INFO/HELP, LOG-CONS); PRINT -> a
    fresh write channel; PRINT[O/B/I] -> a write channel seeded with the existing
    file (append/update, for RECORD's cumulative log).  Buffer flushes on CLOSE.
    A missing read file -> FALSE (callers print "File not found.")."""
    import os
    mode = (args[0].value if args and isinstance(args[0], T.String) else "").upper()
    # INT device (ch11.9): an internal CHANNEL backed by a function -- for READ
    # the function yields a CHARACTER per call; for PRINT it is handed each
    # CHARACTER.  No external device, so this works without a file root.
    # accept the device arg "INT", the bare single-spec form "INT:" (11.9's own
    # example <OPEN "PRINT" "INT:" ,FCN>), and a spec that merely NAMES the
    # internal channel after the prefix -- EDIT's macro facility opens
    # <OPEN "READ" "INT:EDIT;MACRO CHAN" ,RDR> (mudbug edit.mud MACSET)
    def _is_int_spec(a):
        if not isinstance(a, T.String):
            return False
        v = a.value.upper()
        return v.rstrip(":") == "INT" or v.startswith("INT:")
    if any(_is_int_spec(a) for a in args):
        fn = next((a for a in args if T.is_applicable(a)), None)
        ch = _channel(); ch.set(1, T.Fix(0))       # "0 for internal or closed"
        ch.set(2, T.String(mode or "READ"))
        ch.set(5, T.String("INT")); ch.set(9, T.String("INT"))
        # <OPEN "READ" "INT:EDIT;MACRO CHAN" ,RDR> on the 55 fills the name
        # slots from the spec -- 3/7 "MACRO", 4/8 "CHAN", 6/10 "EDIT" -- and
        # puts the function itself in slot 19 ("sink for an internal CHANNEL")
        for a in args:
            if isinstance(a, T.String) and a.value.upper().startswith("INT:"):
                sname, _, names = a.value[4:].rpartition(";")
                n1, _, n2 = names.partition(" ")
                for i, part in ((3, n1), (4, n2), (6, sname)):
                    if part:
                        ch.set(i, T.String(part)); ch.set(i + 4, T.String(part))
                break
        if fn is not None:
            ch.set(19, fn)
        ch.set(13, T.Fix(0))          # no line geometry on an internal CHANNEL
        ch.set(11, T.Fix(-1))         # the 55's status word for one
        if mode.startswith("READ"):
            ch._int_read = fn
        else:
            ch._int_write = fn
        interp.__dict__.setdefault("_channels", []).append(ch)
        return ch
    # STY device (ch11.8): an ITS/Tenex pseudo-terminal, used to drive an inferior
    # job.  Its defining behavior is non-blocking input: a READ STY channel returns
    # FIX -1 (not the eof-routine, not a block) when no input is queued -- the poll
    # STYI-DRY <REPEAT () <AND <==? -1 <READCHR .C>> <RETURN>>> relies on, and where
    # READSTRING stops.  There is no inferior on the other side here, so the input
    # queue (ch._sty) is fed externally; PRINT STY captures output like a file.
    if any(isinstance(a, T.String) and a.value.upper().rstrip(":") == "STY"
           for a in args):
        ch = _channel(); ch.set(1, T.Fix(_next_channel_number()))
        ch.set(2, T.String(mode or "READ"))
        ch.set(5, T.String("STY")); ch.set(9, T.String("STY"))
        if mode.startswith("READ"):
            ch._sty = []                               # queued input CHARACTERs
        else:
            ch._wbuf = []; ch._wpos = 0                # PRINT STY: output captured
        interp.__dict__.setdefault("_channels", []).append(ch)
        return ch
    # NET device (ch11.10): the 1970s ARPAnet/NCP is gone, so this is a modern
    # TCP substitute, OFF by default (interp.allow_net) -> #FALSE = device
    # unavailable.  Addressing uses the Tenex string form "NET:host:port"
    # ("*"/empty host => listen) since NCP host/socket FIXes have no modern
    # meaning; the classic <... local "NET" -1 ...> form listens on `local`.
    netspec = _net_spec(args)
    if netspec is not None:
        if not getattr(interp, "allow_net", True):     # on by default; opt OUT
            return T.False_([T.String("NET disabled"), T.Fix(0), T.Fix(0)])
        return _net_open(interp, mode, netspec)
    if getattr(interp, "_file_root", None) is None:
        # no file serving configured: a READ open has no file to read, so it must
        # FALSE (else callers like SEARCH/L-DATUM take a truthy idle channel for a
        # real file and then <READ> it -- which falls through to TTY input and exits).
        # Other modes (PRINT/...) keep the idle-channel behavior (write to nowhere).
        # Exception: the shipped SYSTEM LIBRARY (PS:<MDLLIB>) resolves for READ
        # even with no file serving -- as the era system directories did.
        if mode.startswith("READ"):
            cands = _candidate_paths(interp, args[1:])
            if not any(os.path.isfile(c) for c in cands):
                return _open_fail(args[1:])
        else:
            return _channel()
    cands = _candidate_paths(interp, args[1:])
    if mode.startswith("READ"):
        path = next((c for c in cands if os.path.isfile(c)), None)
        if path is None:
            return _open_fail(args[1:])
        ch = _channel()
        ch.set(1, T.Fix(_next_channel_number()))       # slot 1: its channel number
        ch.set(2, T.String(mode))                      # slot 2: the mode (11.2.8)                      # slot 2: the mode (11.2.8)
        # an INPUT channel's slot 13 is the end-of-file routine -- "the value
        # used by default is a call to ERROR" (11.3; the 55 shows
        # <ERROR END-OF-FILE!-ERRORS> there) -- and slot 18 its input radix
        from ..reader import _intern
        from .oblist import get_oblist
        ch.set(13, T.Form([T.Atom("ERROR"),
                           _intern(get_oblist(interp, "ERRORS"), "END-OF-FILE")]))
        ch.set(18, T.Fix(10))
        # newline="" disables universal-newline translation: an MDL program reads
        # the file as a raw character stream and CR (ASCII 13) is significant -- e.g.
        # ZAP's FLUSH-COMMENT scans <READCHR> until <ASCII 13>, so stripping CR from
        # the CRLF-terminated .ZAP source would loop forever.
        ch._filedata = open(path, encoding="latin-1", newline="").read()
        ch._filepos = 0
        ch._rpath = path                               # CRDATE reads its mtime
        _maybe_nbin(ch, path)
        if mode == "READB":                            # binary input (READB/GC-READ)
            ch._binary = True
        _set_channel_names(interp, ch, args[1:], path)
        interp.__dict__.setdefault("_channels", []).append(ch)
        return ch
    if mode.startswith("PRINT"):
        if not cands:
            return _open_fail(args[1:], "NO FILE NAME")
        path = cands[0]                                # write to the sname subdir
        os.makedirs(os.path.dirname(path), exist_ok=True)
        # "PRINTB" is a BINARY output channel (ch11.2): GC-DUMP/PRINTB write raw
        # bytes to it.  "PRINTO"/"PRINTI" update a file in place (seed with its
        # current text); plain "PRINT" and "PRINTB" start empty.
        binary = mode == "PRINTB"
        seed = mode in ("PRINTO", "PRINTI") and os.path.isfile(path)
        ch = _channel()
        ch.set(1, T.Fix(_next_channel_number()))       # slot 1: its channel number
        ch.set(2, T.String(mode))                      # slot 2: the mode (11.2.8)
        ch._wbuf = list(open(path, encoding="latin-1").read()) if seed else []
        ch._wpos = len(ch._wbuf)
        ch._wpath = path
        import re as _re
        if (path.lower().endswith((".nlib", ".nbin", ".file"))
                or _re.search(r"\.(sav|fix)\d+$", path.lower())):
            # an era-binary write channel: a 36-bit WORD store is the live
            # content (PRINTB/MYIOT/DB-ACCESS operate on words; CLOSE/BUFOUT
            # encode it back to the evacuated format).  PRINTO seeds from the
            # existing file; PRINT/PRINTB start it afresh.  ".file" and
            # SAVnn/FIXnn names are the pure-mapping databases and their
            # per-'file' recovery copies (ch4.2 -- newlf's GET-FILE output).
            from .. import its36
            words = its36.decode(open(path, "rb").read()) \
                if seed and os.path.isfile(path) else []
            ch._era_store = [T.Fix(w - (1 << 36) if w & (1 << 35) else w)
                             for w in words]
            ch._wordpos = 0
            ch._wbuf = []
        if binary:
            ch._binary = True
        _set_channel_names(interp, ch, args[1:], path)
        interp.__dict__.setdefault("_channels", []).append(ch)
        return ch
    return _channel()                                  # other modes: idle channel


@subr("OPEN-NR")
def s_open_nr(interp, args):
    """<OPEN-NR ...> — like OPEN but does not RESET the channel (ch11.2.2).  Our
    channels open at their start either way, so this is OPEN."""
    return s_open(interp, args)


@subr("CLOSE")
def s_close(interp, args):
    ch = args[0] if args else None
    # ch11.7.4 / appendix-4: closing a TTY CHANNEL is an error.  Identify the TTY
    # by IDENTITY with the process's ,INCHAN/,OUTCHAN GVALs (precise, unlike a
    # device-class test).  Not the LVALs: a program may rebind .OUTCHAN to a file
    # channel (MAT, MUDINQ) and must be able to CLOSE that.
    tty = {id(interp.gval(nm)) for nm in ("INCHAN", "OUTCHAN")
           if interp.gassigned(nm, None)}
    if ch is not None and id(ch) in tty:
        raise MDLError("ATTEMPT-TO-CLOSE-TTY-CHANNEL", ch)
    store = getattr(ch, "_era_store", None)
    wbuf = getattr(ch, "_wbuf", None)
    mixed = wbuf is not None and any(isinstance(x, int) for x in wbuf)
    if mixed and getattr(ch, "_wpath", None):          # NBIN mixed stream: an
        from .. import its36                           # RSUBR was printed here
        with open(ch._wpath, "wb") as f:
            f.write(its36.encode(its36.pack_stream(wbuf)))
    elif store is not None and getattr(ch, "_wpath", None):
        from .. import its36                           # era-binary write channel:
        with open(ch._wpath, "wb") as f:               # encode the word store
            f.write(its36.encode([x.value for x in store if isinstance(x, T.Fix)]))
    elif wbuf is not None:                             # flush a write channel to disk
        with open(ch._wpath, "w", encoding="latin-1") as f:
            f.write("".join(wbuf))
    for attr in ("_net_sock", "_net_listen"):          # close any NET sockets
        s = getattr(ch, attr, None)
        if s is not None:
            try:
                s.close()
            except OSError:
                pass
    chans = getattr(interp, "_channels", None)
    if chans and ch in chans:
        chans.remove(ch)                               # no longer open (CHANLIST)
    if ch is not None and hasattr(ch, "set"):
        try:
            ch.set(1, T.Fix(0))                        # mark closed
        except Exception:
            pass
    return ch if ch is not None else T.False_()


@subr("TIME")
def s_time(interp, args):
    """<TIME ...> — elapsed execution (CPU) time in seconds, as a FLOAT (ch23).
    Arguments are evaluated by the caller but ignored."""
    import time
    return T.Float(time.process_time())
