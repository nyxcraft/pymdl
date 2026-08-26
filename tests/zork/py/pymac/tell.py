"""pymac for tell.mud — the assembly routines, in Python.

These are the ~16 hand-assembled PDP-10 routines from tell.mud (and, in the
1978-04 dated source, a few that live in crufty.1/pobl.1).  They are I/O and
string/system primitives that can't be interpreted, so the multi-version loader
installs these instead of the assembly source.  Where pymdl already has a core
implementation (TELL, DSKDATE, GXUNAME, GET-NAME, GETSYS) we reuse it.
"""

from __future__ import annotations

from pymdl import eval as _ev
from pymdl import types as T
from pymdl.printer import princ


def _sub(name, fn):
    return name, T.Subr(name, fn)


def install(interp):
    g = interp.gvals

    # TELL: the headline assembly routine.  DEFINED HERE, not borrowed from
    # the engine.  It was an engine builtin (subrs/prelude.py, and listed in
    # registry._PRELUDE_SHIMS) until 2026-08-25 -- which made an MDL
    # interpreter carry a Zork output routine.  No corpus MDL calls TELL; only
    # the game does.
    #
    # It stays PYTHON here only because THIS tree's TELL cannot be assembled:
    # the December generation needs symbols and constructs the assembler does
    # not yet resolve.  That is not true of every tree -- the complete June
    # 1977 build (~/zork-mdl/src/zork-06-12-1977) assembles its own tell.3 to
    # a real RSUBR with 82 words of CODE and plays on it, verified.  Making
    # Zork run authentically is that project's job, not this repo's; here the
    # game is a frozen test CORPUS.
    g[("TELL", None)] = T.Fsubr("TELL", _tell)

    # GXUNAME / GET-NAME / GETSYS are tell.mud routines too, and they belong
    # HERE rather than in the engine.  They are not MDL primitives: none is in
    # appendix 2, and MDL 55 answers UNBOUND-VARIABLE for <GXUNAME> and
    # <GETSYS>.  The engine used to define all three -- with <GXUNAME>
    # returning a hardcoded "player", which is a Zork notion of a user, and
    # which did NOT follow `.CALL LOGIN`: after logging in as KISSEB, <UNAME>
    # and <XUNAME> answered "KISSEB" while <GXUNAME> still said "player".
    #
    # GXUNAME reads the interpreter's uname state, so it tracks LOGIN as the
    # era's did (the game trims NULs itself on MUDDLE > 100 -- see nrooms'
    # <MAPF ,STRING ... <GXUNAME>>).
    def gxuname(interp, args):
        return T.String(interp._xuname or interp._uname)

    g[("GXUNAME", None)] = T.Subr("GXUNAME", gxuname)

    # GETSYS is FALSE, as the engine's stub was: no host referent.
    g[("GETSYS", None)] = T.Subr("GETSYS", lambda interp, args: T.False_())

    # GET-NAME is CONTESTED, and both claimants are real -- now on era
    # evidence rather than inference.  ~/zork-mdl/src/zork-12-12-1977/
    # tell.dec12, three days before this game's own date, is the MIDAS source
    # and it defines GET-NAME outright, beside TELL, DSKDATE, GXUNAME, GETSYS,
    # READST, STARTER, STRINGP, PSTRING and the rest.  So it IS a tell.mud
    # routine and belongs here.
    #
    # The LIBRARY has its own: the LIB package's db-entry accessor, used by
    # libmud/nlibma.1 as <FORM GET-NAME .DBDATA>, which is why mudbug's
    # _PRE_CLEAR clears the ROOT one before NLIB loads ("the ROOT host builtin
    # of that name must not poison its ENTRY").  Both survive because
    # _PRE_CLEAR still runs.
    #
    # Removing it from the engine and NOT providing it here was tried first:
    # the game stops booting, since START calls <GET-NAME> and falls back to
    # <XUNAME> only when it answers FALSE.  (An earlier note here guessed the
    # game's routine was ITS-GET-NAME in mprog/lsrtns.mud; that one exists too,
    # in MDL, and calls <LSR-ENTRY .UNAME>, but it is not this.)
    g[("GET-NAME", None)] = T.Subr("GET-NAME", lambda interp, args: T.False_())

    # DSKDATE stays an engine builtin, and the reasoning that put it there was
    # RIGHT BY ACCIDENT.  The note used to cite "libmud/nlupcr.8,
    # mdllib/lister.mud.24" -- but those are TDSKDATE, IDSKDATE and PDSKDATE,
    # matched as SUBSTRINGS.  (era_compiler.py warns about exactly this trap
    # with ITS-CODE inside GETBITS-CODE; I walked into it anyway.)
    #
    # The real evidence is better and says the same thing.  tell.dec12 defines
    # DSKDATE in MIDAS, so it IS Zork's -- and libmud/nlup.72:1199 defines it
    # too, in MDL:
    #
    #     <DEFINE DSKDATE () <COND (<G? ,MUDDLE 100> <TDSKDATE>) (<IDSKDATE>)>>
    #
    # so it is contested exactly as GET-NAME is.  Worth noting for later: in
    # the era DSKDATE is LIBRARY MDL over the TDSKDATE/IDSKDATE primitives,
    # not a primitive itself, and pymdl supplies all three as builtins.  The
    # era-faithful shape would let the library define it.

    # STARTER: number of the starting room batch -- the game uses <STARTER> as 1.
    def starter(interp, args):
        return T.Fix(1)

    # STRINGP: predicate, true for STRING / PSTRING (PRIMTYPE STRING).
    def stringp(interp, args):
        o = args[0]
        true = isinstance(o, T.String) or getattr(o, "primtype", None) == "STRING"
        return T.Atom("T") if true else T.False_()

    # PSTRING: a "packed string" -- model as the STRING itself (PRIMTYPE WORD in
    # the original; for us a STRING value is sufficient for the game's use).
    # The compiled prim (whose PSTRING this stands for) also NEWTYPEd it:
    # typhak's <PRINTTYPE PSTRING ,PSTRING-PRINT> needs the TYPE to exist
    # (PRINTTYPE checks its type argument, as the era does).
    if "PSTRING" not in interp.newtypes:
        interp.newtypes["PSTRING"] = "WORD"
        interp.__dict__.setdefault("_newtype_atoms", {})["PSTRING"] = T.Atom("PSTRING")

    def pstring(interp, args):
        s = args[0]
        if isinstance(s, T.String):
            return s.chtype("PSTRING") if hasattr(s, "chtype") else s
        return s

    # READST / READSTRING: read a line of input into the reader string -- OR, when
    # given an OPENed file channel (FILE-TO-TTY's INFO/HELP), read the file.
    def readst(interp, args):
        ch = args[1] if len(args) > 1 else None
        if getattr(ch, "_filedata", None) is not None:
            from pymdl.subrs.io import _readstring_file

            eof_routine = args[3] if len(args) > 3 else None
            if eof_routine is not None and ch._filepos >= len(ch._filedata):
                from pymdl import eval as _ev

                return _ev.evaluate(interp, eof_routine)
            res = _readstring_file(args[0], ch, ch._filedata, args[2] if len(args) > 2 else None)
            if eof_routine is not None and getattr(ch, "_eof", False):
                from pymdl import eval as _ev  # hit EOF before the break char

                return _ev.evaluate(interp, eof_routine)
            return res
        # classic READSTRING convention (1977-12-15 RDCOM, defs.63): fill the
        # caller's INBUF (arg 0) and return the FIX character count.  arg 2 is the
        # break-set (e.g. ,READER-STRING = ESC/CR/LF) -- do NOT overwrite it.
        # _read_line raises SystemExit when scripted input is exhausted, ending
        # the RDCOM loop (rather than spinning on empty lines forever).
        from pymdl.subrs.io import _fill_buf

        line = interp._read_line()
        _fill_buf(args[0], line)
        return T.Fix(len(line))

    # TTY-INIT / TTY-UNINIT / CTRL-S / CLEAR-UV: terminal setup -- no-ops here
    # (pymdl uses host stdio).  CLEAR-UV zeroes a uvector in place.
    def noop_t(interp, args):
        return T.Atom("T")

    def clear_uv(interp, args):
        uv = args[0]
        if isinstance(uv, T._Seq):
            for i in range(1, uv.length() + 1):
                uv.set(i, T.Fix(0))
        return uv

    # ATMFIX: ATOM -> the FIX an atom names (parser tokens); FIXSTR: FIX -> STRING.
    def atmfix(interp, args):
        o = args[0]
        return o if isinstance(o, T.Fix) else T.Fix(0)

    def fixstr(interp, args):
        o = args[0]
        return T.String(str(o.value) if isinstance(o, T.Fix) else "")

    # --- parser-oblist assembly routines (pobl.1) -------------------------
    # A POBLIST is a hash structure of (string -> value); we back it with a
    # Python dict stashed on the object so PLOOKUP/PINSERT work for the game.
    def _pkey(o):
        if isinstance(o, T.String):
            return o.value
        if isinstance(o, T.Atom):
            return o.name
        return str(getattr(o, "value", o))

    def pinsert(interp, args):  # <PINSERT string poblist value>
        s, pobl = args[0], args[1]
        val = args[2] if len(args) > 2 else T.False_()
        name = _pkey(s)
        d = getattr(pobl, "_pdict", None)
        if d is None:
            try:
                d = pobl._pdict = {}
            except Exception:
                d = None
        if d is not None:
            d[name] = val
        # Also intern the word as an ATOM in the WORDS oblist with GVAL=value, so
        # <LOOKUP str <GET WORDS OBLIST>> and ,that-atom resolve -- the net effect
        # the real (assembly) parser relies on, e.g. ADD-BUNCHER.
        wob = interp.oblists.get("WORDS")
        if wob is not None:
            if name not in wob.table:
                wob.table[name] = T.Atom(name, "WORDS")
            interp.setg(name, val, "WORDS")
        return val

    def plookup(interp, args):  # <PLOOKUP string poblist>
        s, pobl = args[0], args[1]
        d = getattr(pobl, "_pdict", None) or {}
        return d.get(_pkey(s), T.False_())

    def oget(interp, args):  # <OGET ...> object get -- stub
        return T.False_()

    def excruciating(interp, args):  # EXCRUCIATINGLY-UNTASTEFUL-CODE -- stub
        return T.False_()

    def dispatch(interp, args):  # the MDL apply primitive for non-ATOMs
        from pymdl.eval import _apply_index, apply_evaluated

        head = args[0]
        rest = list(args[1:])
        if isinstance(head, T.Offset):  # OFFSET: <DISPATCH off struct [val]> GET/PUT
            return _apply_index(interp, head.index, rest) if rest else head
        # an applicable (FUNCTION/RSUBR/...): apply it; a trailing <> MUMBLE
        # (from APPLY-RANDOM/APPLY-OBJECT) means "no extra argument".
        while rest and T.is_false(rest[-1]):
            rest.pop()
        return apply_evaluated(interp, head, rest)

    for name, fn in [
        ("STARTER", starter),
        ("STRINGP", stringp),
        ("DISPATCH", dispatch),
        ("PSTRING", pstring),
        ("READST", readst),
        ("READSTRING", readst),
        ("TTY-INIT", noop_t),
        ("TTY-UNINIT", noop_t),
        ("CTRL-S", noop_t),
        ("CLEAR-UV", clear_uv),
        ("ATMFIX", atmfix),
        ("FIXSTR", fixstr),
        ("PINSERT", pinsert),
        ("PLOOKUP", plookup),
        ("OGET", oget),
        ("EXCRUCIATINGLY-UNTASTEFUL-CODE", excruciating),
    ]:
        g[(name, None)] = T.Subr(name, fn)


_POST_CRLF = 1
_PRE_CRLF = 2


def _tell(interp, forms):
    """TELL: print STRING/value args in order; FIX args are CRLF control bits
    (1=POST-CRLF, 2=PRE-CRLF, 0=none); default is POST-CRLF if no bits given.
    Atoms D/CR are handled (D prints the current object's short description,
    as used by message tables); other atoms print via PRINC.

    A bare T or <> is NOT PRINTED.  It used to fall through to princ, so
    <TELL "The " T "lamp is now on."> printed "The Tlamp is now on." and a
    <>-carrying TELL put "#FALSE ()" in the middle of the prose -- reported
    from live play by the zork-player session, which counted 7 <> sites in
    the June 1977 tree and 3 bare-T sites in July.

    That is ALL this does with them: they are dropped from the output and
    they do not touch the CRLF disposition.  The restraint is the point.

    TELL IS GENERATIONAL, and that is why one routine can serve all of them:
    the two conventions are disjoint in the corpus.

    THE FIX MASK IS THIS TREE'S CONVENTION and is heavily used.  A census of
    every bracket-matched <TELL> form under tests/zork (1033 sites) finds 294
    with a FIX in argument 2 -- 201 of value 1, 87 of 0, 6 of 2 -- and they
    are in the ERA files, not the vendored ones: act1.37/.38 (70 each),
    rooms.98/.99 (35), np.92/.93 (17), act2.27 (15), melee.105 (16),
    act3.13 (3), with only 16 in 78melee.mud.  December's TELL declares
    argument 2 `"OPTIONAL" FIX` and its own note reads "fall-through
    TELL1..4, FIX 1 first default" (zork-1977-07, who has the assembler); a
    FIX 3 appears in the December-line trees, which is 2|1 and so settles the
    reading as a bit MASK rather than an enumeration.

    T AND <> NEVER APPEAR HERE.  The same census finds them in argument 2
    exactly twice each, both times in THIS FILE.  No source in this corpus
    passes either.  They are dropped anyway, because a June or July tree
    pointed at this pymac then behaves acceptably: those generations declare
    argument 2 `<OR ATOM FALSE>` and NEVER READ IT (the slot exists so
    TELL4's TP offsets line up after the one-argument entry pushes <MQUOTE
    T>), with an unconditional CRLF at DONE.  So dropping the value and
    leaving the CRLF alone is right for them, and free here.  Confirmed
    observationally against the era build under apsim: <TELL "C" T "D"> gives
    CD + newline, <TELL "E" <> "F"> gives EF + newline (mdl-1971-1987-45).
    Nothing but T ever sits in that slot in any tree -- no CR, no D -- so
    skipping only the atom T is safe rather than merely convenient.

    A NOTE ON THE EVIDENCE, because I got this wrong twice in both
    directions.  src/77patch.mud says

        ;"BITS FOR 2ND ARG OF CALL TO TELL (DEFAULT IS 1)"
        <MSETG PRE-CRLF 2>   <MSETG POST-CRLF 1>   <MSETG NO-CRLF 0>

    and its first line is "Additions to make this Zork run under Confusion",
    so it is a port to a later interpreter and is not FLOADed by any load
    here.  I cited it as era evidence (wrong -- it is not June or July's
    convention), then dismissed it as evidence about a different interpreter
    (also wrong -- it describes the December LINE, the generation this tree
    carries, accurately).  Either way it is not what this code rests on: the
    294 call sites above and December's own DECL are, and they can be checked
    from inside this repo.  LONG-TELL (2^35) is still not implemented; no
    call site in this corpus sets it.

    The 1977 routine as a selectable variant, if one is ever wanted: print
    argument 1, skip argument 2 by position whatever its type, print 3 and 4
    stopping at the first FALSE, then always CRLF.  It is strictly worse for
    THIS corpus, where argument 2 carries real bits.
    """
    vals = [_ev.evaluate(interp, f) for f in forms]
    bits = None
    for v in vals:
        if isinstance(v, T.Fix):
            bits = (bits or 0) | v.value
    if bits is None:
        bits = _POST_CRLF
    if bits & _PRE_CRLF:
        interp.out.write("\n")
    for v in vals:
        if isinstance(v, T.Fix):
            continue  # control bits, not printed
        if isinstance(v, T.Atom) and v.name == "T":
            continue  # a flag, not the letter T
        if T.is_false(v):
            continue  # a flag, not "#FALSE ()" in the middle of the prose
        if isinstance(v, T.Atom):
            if v.name in ("CR", "CRLF"):
                interp.out.write("\n")
            elif v.name == "D":
                interp.out.write(_describe_current(interp))
            else:
                interp.out.write(princ(v))
        else:
            interp.out.write(princ(v))
    if bits & _POST_CRLF:
        interp.out.write("\n")
    interp.setg("TELL-FLAG", T.Atom("T"))
    return T.Atom("T")


def _describe_current(interp):
    """The 'D' token: short description of the object being talked about
    (the parser direct object ,PRSO), used by message tables."""
    if interp.gassigned("PRSO"):
        obj = interp.gval("PRSO")
        if isinstance(obj, T._Seq) and obj.length() >= 3:
            d = obj.nth(3)  # ODESC2 slot
            if isinstance(d, T.String):
                return d.value
    return "creature"
