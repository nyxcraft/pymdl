"""Files and channels: OPEN, CLOSE, RESET, RENAME and the era filespec.

<OPEN>/<OPEN-NR>/<CLOSE>/<RESET>/<RENAME>/<FILE-EXISTS?>/<CHANLIST>/<BUFOUT>
/<LINPOS>/<TTYECHO>/<ECHOPAIR>, with the machinery underneath: parsing an era
filespec ("LIBMUD;NPCK 26", "PS:<COMPIL>NEWOP.MUD"), resolving it against the
search path, the ITS ">" newest-version rule, and the CHANNEL's own name slots
that MAKE-FILENAME rebuilds a pathname from.

Split out of system.py, which was 1786 lines and is now the system SUBRs it
says it is -- BLOCK/ENDBLOCK, the ch23 process names, RANDOM, TIME and the
net stubs.  This group is two thirds of what was left and has ZERO edges back,
measured by tools/split_closure.py, which also named the nine other files that
import from it.
"""

from __future__ import annotations

import os as _os

from .. import types as T
from ..env import MDLError
from .io import _is_terminal_chan
from .oblist import get_oblist
from .registry import subr

_MDLLIB = _os.path.join(
    _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "mdl", "mdllib"
)
_LIBMUD = _os.path.join(_os.path.dirname(_MDLLIB), "libmud")

# MPROG; -- where pymdl's own library-package SOURCES live (the era kept its
# MDL programs there too, and npck's default L-SEARCH-PATH names it).  The
# library directory holds only INSTALLED COPIES, which the build produces.
_MPROG = _os.path.join(_os.path.dirname(_MDLLIB), "mprog")
_MDL_ROOT = _os.path.dirname(_MDLLIB)  # the ITS "disk": snames live here
_MUDBUG_HELP = _os.path.join(_os.path.dirname(_MDLLIB), "mudbug", "help")


@subr("RESET")
def s_reset(interp, args):
    """<RESET channel> — "like OPENing it afresh, with only the file-name slots
    preserved" (ch11.7.7).  A named file channel re-opens from its mode/name
    slots: input back to the start; output starts the file over -- destroying
    prior output unless the mode is "PRINTO" (which re-seeds from the file); an
    unopened CHANNEL (from the CHANNEL SUBR) opens for the first time.  A
    failed opening returns OPEN's #FALSE (reason file-spec status).  The TTY
    and INT/STY/NET channels have nothing to re-open and just rewind.

    11.7.7 also says that for an INPUT channel resetting means "emptying all
    input buffers", and pymdl has one such buffer: the character <NEXTCHR>
    peeked and did not consume.  It survived a RESET, so <NEXTCHR> then
    <RESET> then <READCHR> handed back the peeked character instead of the
    reset channel's first one -- and for an INT/STY/NET channel this SUBR
    returned before touching anything at all.

    The terminal is the other half of that sentence, and it is now HALF
    closed.  <TYI> under a programmatic line source opens a line and serves it
    one character at a time, so a partly-consumed line IS a console input
    buffer, and this SUBR empties it above.  What is still missing is the
    era's read-AHEAD: at interrupt level INCHAR built each finished line and
    appended it to the channel's EXBUFR, so a queue of typed-ahead lines
    existed for DRESET to throw away (it SETZMs the slot).  pymdl reads on
    demand and never holds a completed line it was not asked for -- so there
    is no queue of whole lines here for RESET to discard.  The divergence THAT
    leaves is real and worth naming:
    a program driven from a pipe or a script will run commands the era would
    have dropped, because the era discarded what had ALREADY ARRIVED and
    pymdl never took it off the terminal in the first place.  1977 Zork
    relies on this -- it RESETs before every prompt precisely so that moves
    typed blind are not queued.  Closing it means deciding that RESET may
    discard input that is merely readable, which is a change to how pymdl
    treats its input as a whole, not a change to this SUBR."""
    ch = args[0] if args else None
    if getattr(ch, "type_name", "") != "CHANNEL":
        return ch if ch is not None else T.False_()
    # "emptying all input buffers" (11.7.7), before any early return below
    if getattr(ch, "_int_peek", None) is not None:
        ch._int_peek = None
    # the console's buffer, now that there is one: <TYI> opens a line from a
    # programmatic source and serves it a character at a time, so a partly
    # consumed line is exactly the queue this sentence is about.  Still not
    # the era's EXBUFR of whole typed-ahead LINES -- pymdl does not read
    # ahead, so that half stays open (see the note below).
    if _is_terminal_chan(ch) and getattr(interp, "_tyi_chars", ""):
        interp._tyi_chars = ""
    if getattr(ch, "_era_store", None) is not None:
        ch._wordpos = 0  # the word store stays live (nlup's
        return ch  # GROW-ALLOC RESETs around a PRINTB)
    special = any(
        getattr(ch, a, None) is not None for a in ("_int_read", "_int_write", "_sty", "_net_sock")
    )
    mode = ch.nth(2)
    fn1 = ch.nth(3)
    names = [
        s if isinstance(s, T.String) else T.String("") for s in (ch.nth(i) for i in (3, 4, 5, 6))
    ]  # positional: keep ""s
    if not special and isinstance(mode, T.String) and isinstance(fn1, T.String) and fn1.value:
        res = s_open(interp, [mode] + names)
        if isinstance(res, T.False_):
            return res
        for a in (
            "_filedata",
            "_filepos",
            "_wbuf",
            "_wpos",
            "_wpath",
            "_binary",
            "_eof",
            "_era_store",
            "_era_words",
            "_wordpos",
            "_rpath",
            "_nbin_words",
            "_nlib_store",
        ):
            if a in ch.__dict__:
                del ch.__dict__[a]
            if a in res.__dict__:
                ch.__dict__[a] = res.__dict__[a]
        for i in list(range(1, 3)) + list(range(7, 20)):  # all but the name slots
            if i <= res.length():
                ch.set(i, res.nth(i))
        chans = interp._channels
        chans[:] = [c for c in chans if c is not res]
        if not any(c is ch for c in chans):
            chans.append(ch)
        return ch
    if getattr(ch, "_filedata", None) is not None:
        ch._filepos = 0
    elif not special and getattr(ch, "_wbuf", None) is not None:
        ch._wbuf[:] = []  # nameless output: start over (11.7.7)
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
    rest = [c for c in getattr(interp, "_channels", []) if not any(x is c for x in tty)]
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
            hits = sorted(glob.glob(os.path.join(os.path.dirname(new) or ".", base + ".*")))
            if len(hits) == 1:
                new = hits[0]
        os.makedirs(os.path.dirname(new) or ".", exist_ok=True)
        try:
            if os.path.isfile(old) and old != new:
                os.replace(old, new)  # already-flushed content moves too
        except OSError as e:
            return T.False_([T.String(str(e)), T.Fix(0)])
        ch._wpath = new  # CLOSE/BUFOUT now flush to the new name
        _set_channel_names(interp, ch, [p for p in parts[1:] if isinstance(p, T.String)], new)
        return T.Atom("T")
    to_i = next((i for i, a in enumerate(parts) if isinstance(a, T.Atom) and a.name == "TO"), None)

    def resolve(specs):
        cands = _candidate_paths(interp, [p for p in specs if isinstance(p, T.String)])
        return cands[0] if cands else None

    fail = lambda why: T.False_([T.String(why), T.Fix(0)])
    try:
        if to_i is not None:  # (a) rename old -> new
            old, new = resolve(parts[:to_i]), resolve(parts[to_i + 1 :])
            if not (old and new and os.path.isfile(old)):
                return fail("rename: source not found")
            os.makedirs(os.path.dirname(new) or ".", exist_ok=True)
            os.rename(old, new)
            return T.Atom("T")
        path = resolve(parts)  # (b) delete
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
            from .. import its36  # NBIN mixed text/binary stream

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


_CHAN_SEQ = [2]  # 1 and 2 are the terminal's (appendix 5)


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
    v.set(13, T.Fix(80))  # line length (rightmost column) -- PP reads <13 ch>
    v.set(14, T.Fix(0))  # current output column -- PP reads <14 ch>
    v.set(18, T.Fix(10))  # radix for FIX conversion (11.2.8)
    v.set(19, T.String(""))  # buffer / internal source-sink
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


def _parse_filespec(parts, interp=None):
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
        return "", "", "", ""  # all four names default (11.2.1)
    if len(strs) >= 2:  # name1 name2 [dev] [snm]
        dev = strs[2] if len(strs) > 2 else ""
        sname = strs[3] if len(strs) > 3 else ""
        return dev, sname, strs[0], strs[1]
    s = strs[0].strip()
    dev = sname = ""
    if ":" in s:  # device prefix
        dev, _, s = s.partition(":")
    if s.startswith("<") and ">" in s:  # TOPS-20 <DIR>
        sname, _, s = s[1:].partition(">")
    elif ";" in s and getattr(interp, "os_name", "ITS") == "ITS":  # ITS SNAME;
        sname, _, s = s.partition(";")
    if getattr(interp, "os_name", "ITS") != "ITS":
        # THE TENEX/TOPS-20 RULE, measured against MDL 105 itself
        # (2026-08-29): after the device and directory, the names split at
        # the FIRST "." OR ";" and everything after it is the second name --
        # "A.B.C" is A and "B.C", NOT "A.B" and "C" -- and a SPACE IS NOT A
        # SEPARATOR: "A B" is one name, taking the default second name, so
        # <OPEN "READ" "A B"> asks for A B.MUD.  ";" separates NAMES here,
        # it does not introduce a directory the way it does on ITS.
        cut = min((s.find(c) for c in ".;" if c in s), default=-1)
        if cut >= 0:
            fn1, fn2 = s[:cut], s[cut + 1 :]
        else:
            fn1, fn2 = s, ""
        return dev, sname, fn1, fn2
    s = s.strip()
    if " " in s:  # ITS FN1 FN2
        fn1, _, fn2 = s.partition(" ")
        fn2 = fn2.strip()
    elif "." in s:  # TOPS-20 FN1.FN2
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
    cands = [
        n for n in names if n.lower().startswith(pre) and os.path.isfile(os.path.join(dirpath, n))
    ]
    if not cands:
        return None

    def key(name):
        fn2 = name[len(pre) :]
        m = _re.match(r"^(.*?)(\d+)([^\d]*)$", fn2)
        if not m:
            # no digits: LEAST for '>' and GREATEST for '<' -- avoided in
            # favour of any numbered file, but a legitimate answer alone
            return (0, 0, fn2.upper()) if want == ">" else (1, 0, fn2.upper())
        head, digits, tail = m.groups()
        # right-adjusted SIXBIT of the name through its digits
        word = 0
        for ch in (head + digits).upper()[-6:].rjust(6):
            word = (word << 6) | ((ord(ch) - 0o40) & 0o77)
        return (1, word, tail.upper()) if want == ">" else (0, word, tail.upper())

    cands.sort(key=key)
    return os.path.join(dirpath, cands[-1 if want == ">" else 0])


# ITS's DIRECTORY-AS-A-FILE.  Opening `.FILE. (DIR)` does not name a file on
# disk: the file system makes it up, and the open SUCCEEDS exactly when the
# directory exists.  It is how an era program asks "is there such a
# directory?", and pymdl -- which serves an ITS universe -- was answering no
# to every such question, because it resolved the name to a host path like any
# other and found nothing there.
#
# VERIFIED FROM ITS SOURCE, not from description (~/its/src/system):
#
#   ts3tty.402:1536  FLDRCK: CAMN A,[SIXBIT /.FILE./]
#                            CAME B,[SIXBIT /(DIR)/]
#                            POPJ P,          ; skip iff BOTH names match
#   disk.1228:385    QSKDP2: PUSHJ P,FLDRCK   ; the DSK device calls the SAME
#                             JRST QSKDP9     ;   routine, and on a match
#                            JUMPN W,QPNL11   ;   errors unless this is a
#                            JUMPL D,QPNL11   ;   NORMAL READ, then
#                            JRST QLISTF      ;   serves the user directory
#   disk.1228:372    MFDCK:  CAMN A,[SIXBIT /M.F.D./]
#                            CAME B,[SIXBIT /(FILE)/]   -> QMLSTF, the MASTER
#                                                          file directory
#   salv.317:6117    the salvager .OPENs DSK: .FILE. (DIR) .BII and .IOTs
#                    2000 (octal) words out of it -- so it is READ as binary
#   sysjob.119:634   .OPEN TPLI,[SIXBIT /   TPL.FILE.(DIR)/]  "MAKE SURE FILE
#                    DIR IN CORE" -- the same convention on a third device
#
# So it is one convention shared across devices through one routine, which is
# why grepping the DISK driver for the literal name finds nothing: disk.1228
# only CALLS FLDRCK, and the name comparison lives in ts3tty.402.
#
# A WRONG CLAIM OF ABSENCE ONCE STOOD HERE, and it is worth keeping the
# correction rather than just deleting it.  This comment used to say the
# entries were NOT DONE because "QLISTF is referenced at disk.1228:390 and
# DEFINED NOWHERE in this ITS tree, so the entry format cannot be read from
# source here".  The first half is true and the conclusion was false: the
# format IS in this tree, in the C library rather than the kernel, and it is
# cited in full below.  The search had been for the KERNEL routine that
# WRITES the block; the specification was a READER of it, one directory over.
#
# That is the expensive kind of unverified claim.  Being wrong about what
# something DOES invites the next reader to check; asserting that something
# is ABSENT forecloses the search that would refute it, and nothing
# downstream looks again.  A peer session found c10fd.c precisely because it
# did not believe this sentence.  Prefer "not found by <the search actually
# run>" over "not available".
_ITS_DIR_FILES = {(".FILE.", "(DIR)"): "sname", ("M.F.D.", "(FILE)"): "root"}

# THE ENTRY FORMAT, from ITS's own C library -- ~/its/src/clib/c10fd.c, whose
# directory reader IS the specification:
#
#     # define DIRSIZ 02000            1024 words
#     # define ENTSIZ 5                five words to an entry
#     # define _FILE_  0164651544516   .FILE. in SIXBIT
#     # define _PDIRP_ 0104451621100   (DIR)  in SIXBIT
#
#     f = open (&fs, BII);             BINARY IMAGE input -- block mode
#     sysread (f, buf, DIRSIZ);        ONE read of the whole block
#     n = (DIRSIZ - buf[1]) / ENTSIZ;  the count follows from the offset
#     p = buf + buf[1];                word 1 says where entries start
#     while (--n >= 0) {
#             n1 = *p++;               UNFN1, SIXBIT
#             n2 = *p++;               UNFN2, SIXBIT
#             d  = *p++ >> 18;         UNRNDM, the LEFT half
#             p =+ 2;                  UNDATE and UNREF
#             if (d & 060) continue;   deleted/ignored
#             if (opt & d) continue;   01 link, 02 backed up, 04 locked
#     }
#
# Checked against the SIXBIT constant digit by digit: '.'=016 'F'=046 'I'=051
# 'L'=054 'E'=045 '.'=016 packs to 0164651544516, which is _FILE_.
#
# WHAT IS REAL HERE AND WHAT IS NOT, stated because a reader cannot tell by
# looking: the two NAMES are real and the DATE is the host file's mtime in the
# same ITS disk-date encoding CRDATE already uses.  UNRNDM is ZERO -- nothing
# here is a link, backed up or locked, so no entry is skipped by either test --
# and UNREF is left ZERO.  UNREF carries the reference date, author and byte
# size, and pymdl has no author to report; a program reading a LENGTH from
# this gets zero rather than a confidently wrong number.
_ITS_DIRSIZ = 0o2000  # DIRSIZ
_ITS_ENTSIZ = 5  # ENTSIZ


def _sixbit(name):
    """*name* packed into one SIXBIT word, as ITS stores UNFN1/UNFN2: six
    characters at six bits each, the character less 040, space-padded.  A
    longer name is truncated at six, which is all a SIXBIT word holds -- so
    this is ITS's own limit showing through, not a shortcut."""
    w = 0
    for i in range(6):
        c = name[i].upper() if i < len(name) else " "
        w = (w << 6) | ((ord(c) - 0o40) & 0o77)
    return w


def _its_mfd_words(root):
    """The `M.F.D. (FILE)` image: the MASTER file directory, which lists the
    DIRECTORIES, and which is NOT shaped like a user directory.

    c10fd.c's reader for it is `rdmfd`, and it is much looser:

        n = sysread (ch, v, DIRSIZ);
        e = v+n;
        p = v+v[1];                    word 1 is still the offset
        q = v;
        while (p<e) if (x = *p++) *q++ = x;    EVERY NON-ZERO WORD IS A NAME

    So the only contract is: from the offset onward, a non-zero word IS a
    directory name and everything else must be ZERO.  Names go two words
    apart, the second zero, which satisfies that and matches what apsim
    serves -- but the constraint rdmfd actually imposes is the zeroes, not
    the stride.

    THIS IS WHY IT CANNOT SHARE _its_dir_words.  Serving the MFD with the
    five-word user-directory entry was a real bug, shipped in 124da36 and
    caught by a peer citing rdmfd: UNDATE is non-zero, so rdmfd would have
    kept every file's DATE as if it were the name of a directory -- and it
    listed FILES in the root rather than the directories under it, which is
    the wrong question entirely.  Both wrong answers, from one reader this
    code had not read."""
    import os

    try:
        dirs = sorted(e for e in os.listdir(root) if os.path.isdir(os.path.join(root, e)))
    except OSError:
        dirs = []
    room = (_ITS_DIRSIZ - 2) // 2
    dirs = dirs[:room]
    words = [0] * _ITS_DIRSIZ
    words[1] = _ITS_DIRSIZ - 2 * len(dirs)
    p = words[1]
    for d in dirs:
        words[p] = _sixbit(d)
        words[p + 1] = 0  # nothing else non-zero: rdmfd would read it as a name
        p += 2
    return words


def _its_dir_words(target):
    """The 1024-word `.FILE. (DIR)` image for a host directory.

    Entries occupy the TAIL of the block -- c10fd.c derives their count from
    where they start, `(DIRSIZ - buf[1]) / ENTSIZ`, so the offset in word 1 is
    the only length there is.  A directory with more names than the block
    holds is truncated to what fits, because that is the whole of what the
    format can say."""
    import os

    from ..subrs.nlibdb import _era_date

    try:
        leaves = sorted(e for e in os.listdir(target) if os.path.isfile(os.path.join(target, e)))
    except OSError:
        leaves = []
    room = (_ITS_DIRSIZ - 2) // _ITS_ENTSIZ
    leaves = leaves[:room]
    words = [0] * _ITS_DIRSIZ
    words[1] = _ITS_DIRSIZ - _ITS_ENTSIZ * len(leaves)
    p = words[1]
    for leaf in leaves:
        # the host leaf back into an ITS pair.  _fname joins them with "." and
        # lowercases, so the split is at the FIRST "." -- an ITS FN1 is six
        # SIXBIT characters and does not usually carry one, while an FN2 can
        # (the era writes "FOO BAR.BAZ" far less often than "FOO BAR").
        fn1, _, fn2 = leaf.partition(".")
        try:
            date = _era_date(os.stat(os.path.join(target, leaf)).st_mtime)
        except OSError:
            date = 0
        words[p] = _sixbit(fn1)
        words[p + 1] = _sixbit(fn2)
        words[p + 2] = 0  # UNRNDM: not a link, not backed up, not locked
        words[p + 3] = date & ((1 << 36) - 1)  # UNDATE
        words[p + 4] = 0  # UNREF: no author, no size -- see above
        p += _ITS_ENTSIZ
    return words


def _its_dir_pseudo_file(interp, parts, mode):
    """A CHANNEL on ITS's directory-as-a-file, or None if this is not one.

    Returns the ch11.2.1 FALSE for a directory that does not exist, and for a
    non-READ mode -- disk.1228's `JUMPN W,QPNL11 / JUMPL D,QPNL11`, which
    errors unless the open is a normal read."""
    import os

    if getattr(interp, "os_name", "ITS") != "ITS":
        return None  # a Tenex/TOPS-20 universe has no such convention
    p = _parse_filespec(parts, interp)
    if p is None:
        return None
    _dev, sname, fn1, fn2 = p
    which = _ITS_DIR_FILES.get((fn1.upper(), fn2.upper()))
    if which is None:
        return None
    root = getattr(interp, "_file_root", None)
    if root is None:
        return _open_fail(parts, interp=interp)  # no file system at all
    if which == "root":
        target = root
    else:
        snm = sname or _value_str(interp, "SNM") or _gval_str(interp, "SNM")
        target = os.path.join(root, snm.lower()) if snm else root
    if not mode.startswith("READ") or not os.path.isdir(target):
        return _open_fail(parts, interp=interp)
    ch = _channel()
    ch.set(1, T.Fix(_next_channel_number()))
    ch.set(2, T.String(mode))
    from ..reader import _intern

    ch.set(13, T.Form([T.Atom("ERROR"), _intern(get_oblist(interp, "ERRORS"), "END-OF-FILE")]))
    ch.set(18, T.Fix(10))
    # the ENTRIES, in ITS's own format (see above).  READB reads whole 36-bit
    # words off _era_words, which is exactly c10fd.c's block-mode
    # `sysread (f, buf, DIRSIZ)`; _filedata is the same words rendered as
    # characters, five per word, so the character path and the EOF position
    # agree with every other era-binary channel.
    from .. import its36

    words = _its_mfd_words(target) if which == "root" else _its_dir_words(target)
    ch._era_words = words
    ch._filedata = "".join(its36.ascii_word(w) for w in words)
    ch._filepos = 0
    ch._rpath = target  # CRDATE reads the DIRECTORY's mtime, which it has
    if mode == "READB":
        ch._binary = True
    _set_channel_names(interp, ch, parts, target)
    interp._channels.append(ch)
    return ch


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
    p = _parse_filespec(parts, interp)
    if p is None:
        p = ("", "", "", "")
    dev, sname, fn1, fn2 = p
    # ch11.2.1: absent name parts default to the VALUEs of NM1/NM2/SNM (the
    # lexical bindings first) -- nlup binds NM2 so "SNM;_LIBMUD" resolves to
    # _libmud.nlib, and its OPEN-DAT-FILE gets " DAT" the same way
    if not fn1:
        fn1 = _value_str(interp, "NM1") or "INPUT"  # 11.2.1's own fallback
    if not fn2:
        fn2 = _value_str(interp, "NM2")
    tenex_default_fn2 = False
    if not fn2 and getattr(interp, "os_name", "ITS") != "ITS":
        # ch11.2.1: the Tenex/TOPS-20 default second name is "MUD" (the ITS
        # default is ">", the newest version) -- <OPEN "PRINT" "TPL"> names
        # DSK:TPL.MUD there where ITS names DSK:TPL >.  The bare name is
        # appended as a LATER candidate, so a Tenex-mode session still
        # reaches an extensionless host file when no .mud exists.
        fn2 = "MUD"
        tenex_default_fn2 = True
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
    if tenex_default_fn2:
        for d in dirs:
            out.append(os.path.join(d, _fname(fn1, "")))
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
        for root_dir in data.split(_os.pathsep) if data else ():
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

    p = _parse_filespec(parts, interp)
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
        rfn1, rfn2 = (fn1 or stem), ext  # as the file is named on disk
    for slot, val in (
        (3, fn1),
        (4, fn2),
        (5, dev),
        (6, sname),
        (7, rfn1),
        (8, rfn2),
        (9, dev or "DSK"),
        (10, real_dir),
    ):
        ch.set(slot, S(val))


def _net_spec(args):
    """(host, port, listen?) for an OPEN NET call, or None if it isn't one.
    "NET:host:port" connects ("*"/empty host listens); bare "NET" with the
    classic <local "NET" foreign> listens when foreign is -1 (a FIX foreign host
    has no modern meaning -> (None,...) => unsupported)."""
    for i, a in enumerate(args):
        if isinstance(a, T.String) and a.value.upper().startswith("NET"):
            v = a.value
            if len(v) > 3 and v[3] == ":":  # "NET:host:port"
                bits = v[4:].split(":")
                host = bits[0]
                port = int(bits[1]) if len(bits) > 1 and bits[1].lstrip("-").isdigit() else 0
                return (host, port, host in ("", "*"))
            local = args[i - 1].value if i > 0 and isinstance(args[i - 1], T.Fix) else 0
            foreign = (
                args[i + 1].value if i + 1 < len(args) and isinstance(args[i + 1], T.Fix) else -1
            )
            return ("", local, True) if foreign == -1 else (None, 0, False)
    return None


def _net_open(interp, mode, spec):
    import socket

    host, port, listen = spec
    ch = _channel()
    ch.set(1, T.Fix(_next_channel_number()))
    ch._net_mode = "READ" if mode.startswith("READ") else "PRINT"
    try:
        if listen:
            srv = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            srv.bind(("127.0.0.1", port))
            srv.listen(1)
            ch._net_listen = srv
            ch.set(2, T.Fix(srv.getsockname()[1]))  # the actual local port
        elif host is None:
            return T.False_([T.String("NET: use NET:host:port to connect"), T.Fix(0), T.Fix(0)])
        else:
            ch._net_sock = socket.create_connection((host or "127.0.0.1", port))
    except OSError as e:
        return T.False_([T.String(str(e)), T.Fix(0), T.Fix(0)])
    interp._channels.append(ch)
    return ch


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
    if not (low.endswith((".dat", ".nlib", ".file")) or re.search(r"\.(sav|fix)\d+$", low)):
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
            if len(_era_cache) >= 4:  # the databases are megawords;
                _era_cache.pop(next(iter(_era_cache)))  # keep a small LRU
            _era_cache[key] = hit
    except Exception:
        return
    words, rendering = hit
    if low.endswith(".nbin") or not (
        low.endswith((".dat", ".nlib", ".file")) or re.search(r"\.(sav|fix)\d+$", low)
    ):
        ch._nbin_words = words  # code sections: the ^C handler reads
    ch._era_words = words  # the raw words (content-sniffed files
    ch._filedata = rendering  # are code, not database, formats)


_era_cache = {}


def _open_fail(parts, reason="FILE NOT FOUND", interp=None, status=0o4000000):
    """OPEN's failure value, ch11.2.1: #FALSE (reason:string file-spec:string
    status:fix).  The status stays a FIX -- RECOPEN probes <3 .CH> for the
    ITS-specific error codes and must fall through on this generic one.

    THE SPEC IS RENDERED IN THE RUNNING SYSTEM'S OWN SYNTAX (ch11.2.1): the
    ITS form dev:sname;fn1 fn2, or the Tenex/TOPS-20 form dev:<dir>fn1.fn2
    with the defaults filled in.  MDL 105 itself answers <OPEN "READ" "TPL">
    with "DSK:<MUDDLE>TPL.MUD" and <OPEN "READ" "FOO" "BAR" "DSK" "GUEST">
    with "DSK:<GUEST>FOO.BAR" (mdl105-under-apsim, 2026-08-29 -- OPEN fails
    informatively there, which is how the whole resolution surface became
    observable without a file ever opening).  pymdl rendered the ITS form
    in both personalities.
    """
    parsed = _parse_filespec(parts, interp) or ("", "", "", "")
    dev, snm, fn1, fn2 = parsed
    tenex = getattr(interp, "os_name", "ITS") != "ITS" if interp is not None else False
    if tenex:
        if not fn1:
            fn1 = _value_str(interp, "NM1") or "INPUT"
        if not fn2:
            fn2 = _value_str(interp, "NM2") or "MUD"
        if not snm:
            snm = _value_str(interp, "SNM") or _gval_str(interp, "SNM") or ""
        spec = "%s:%s%s.%s" % (dev or "DSK", "<%s>" % snm if snm else "", fn1, fn2)
    else:
        spec = "%s:%s%s%s" % (dev or "DSK", snm + ";" if snm else "", fn1, " " + fn2 if fn2 else "")
    # status 0o4000000 is the ITS "file not found" code -- era code tests it
    # (nlup's HARD-LOCK creates the lock file when it sees exactly this)
    return T.False_([T.String(reason), T.String(spec), T.Fix(status)])


def _os_open_fail(parts, e, interp=None):
    """An OS-level failure inside OPEN.  ch11.2.1: a failed open answers
    #FALSE (reason spec status) with the reason and status "supplied by the
    operating system" -- never a raised error.  The host's strerror is the
    reason, in the era's all-caps rendering; only a true file-not-found
    carries the ITS FILE-NOT-FOUND status FIX (era code -- nlup's HARD-LOCK --
    tests that exact code, so a permission or path failure must not wear it)."""
    import errno

    if getattr(e, "errno", None) == errno.ENOENT:
        return _open_fail(parts, interp=interp)
    reason = (getattr(e, "strerror", None) or str(e) or type(e).__name__).upper()
    return _open_fail(parts, reason, interp=interp, status=0)


@subr("OPEN")
def s_open(interp, args):
    """<OPEN mode name1 name2 dev snm>.  Serves real files under the version's
    file root: READ/READB -> a read channel (INFO/HELP, LOG-CONS); PRINT -> a
    fresh write channel; PRINT[O/B/I] -> a write channel seeded with the existing
    file (append/update, for RECORD's cumulative log).  Buffer flushes on CLOSE.
    A missing read file -> FALSE (callers print "File not found.").

    File serving is gated by interp._file_root (None = none: READ answers
    FALSE unless the shipped system library resolves it, PRINT buffers to
    nowhere).  repl.py roots it at the process cwd, mudinq.py honors
    $PYMDL_FILE_ROOT; an embedder driving Interpreter directly must set it."""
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
        ch = _channel()
        ch.set(1, T.Fix(0))  # "0 for internal or closed"
        ch.set(2, T.String(mode or "READ"))
        ch.set(5, T.String("INT"))
        ch.set(9, T.String("INT"))
        # <OPEN "READ" "INT:EDIT;MACRO CHAN" ,RDR> on the 55 fills the name
        # slots from the spec -- 3/7 "MACRO", 4/8 "CHAN", 6/10 "EDIT" -- and
        # puts the function itself in slot 19 ("sink for an internal CHANNEL")
        for a in args:
            if isinstance(a, T.String) and a.value.upper().startswith("INT:"):
                sname, _, names = a.value[4:].rpartition(";")
                n1, _, n2 = names.partition(" ")
                for i, part in ((3, n1), (4, n2), (6, sname)):
                    if part:
                        ch.set(i, T.String(part))
                        ch.set(i + 4, T.String(part))
                break
        if fn is not None:
            ch.set(19, fn)
        ch.set(13, T.Fix(0))  # no line geometry on an internal CHANNEL
        ch.set(11, T.Fix(-1))  # the 55's status word for one
        if mode.startswith("READ"):
            ch._int_read = fn
        else:
            ch._int_write = fn
        interp._channels.append(ch)
        return ch
    # STY device (ch11.8): an ITS/Tenex pseudo-terminal, used to drive an inferior
    # job.  Its defining behavior is non-blocking input: a READ STY channel returns
    # FIX -1 (not the eof-routine, not a block) when no input is queued -- the poll
    # STYI-DRY <REPEAT () <AND <==? -1 <READCHR .C>> <RETURN>>> relies on, and where
    # READSTRING stops.  There is no inferior on the other side here, so the input
    # queue (ch._sty) is fed externally; PRINT STY captures output like a file.
    if any(isinstance(a, T.String) and a.value.upper().rstrip(":") == "STY" for a in args):
        ch = _channel()
        ch.set(1, T.Fix(_next_channel_number()))
        ch.set(2, T.String(mode or "READ"))
        ch.set(5, T.String("STY"))
        ch.set(9, T.String("STY"))
        if mode.startswith("READ"):
            ch._sty = []  # queued input CHARACTERs
        else:
            ch._wbuf = []
            ch._wpos = 0  # PRINT STY: output captured
        interp._channels.append(ch)
        return ch
    # NET device (ch11.10): the 1970s ARPAnet/NCP is gone, so this is a modern
    # TCP substitute, OFF by default (interp.allow_net) -> #FALSE = device
    # unavailable.  Addressing uses the Tenex string form "NET:host:port"
    # ("*"/empty host => listen) since NCP host/socket FIXes have no modern
    # meaning; the classic <... local "NET" -1 ...> form listens on `local`.
    netspec = _net_spec(args)
    if netspec is not None:
        if not getattr(interp, "allow_net", True):  # on by default; opt OUT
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
                return _open_fail(args[1:], interp=interp)
        else:
            return _channel()
    # ITS serves the DIRECTORY as a file under a reserved name; that has to be
    # decided before the name is resolved to a host path, because there is no
    # host file by that name and the ordinary resolution answers FALSE.
    pseudo = _its_dir_pseudo_file(interp, args[1:], mode)
    if pseudo is not None:
        return pseudo
    cands = _candidate_paths(interp, args[1:])
    if mode.startswith("READ"):
        path = next((c for c in cands if os.path.isfile(c)), None)
        if path is None:
            return _open_fail(args[1:], interp=interp)
        ch = _channel()
        ch.set(1, T.Fix(_next_channel_number()))  # slot 1: its channel number
        ch.set(
            2, T.String(mode)
        )  # slot 2: the mode (11.2.8)                      # slot 2: the mode (11.2.8)
        # an INPUT channel's slot 13 is the end-of-file routine -- "the value
        # used by default is a call to ERROR" (11.3; the 55 shows
        # <ERROR END-OF-FILE!-ERRORS> there) -- and slot 18 its input radix
        from ..reader import _intern

        ch.set(13, T.Form([T.Atom("ERROR"), _intern(get_oblist(interp, "ERRORS"), "END-OF-FILE")]))
        ch.set(18, T.Fix(10))
        # newline="" disables universal-newline translation: an MDL program reads
        # the file as a raw character stream and CR (ASCII 13) is significant -- e.g.
        # ZAP's FLUSH-COMMENT scans <READCHR> until <ASCII 13>, so stripping CR from
        # the CRLF-terminated .ZAP source would loop forever.
        try:
            ch._filedata = open(path, encoding="latin-1", newline="").read()
        except OSError as e:  # exists but unreadable (or raced away)
            return _os_open_fail(args[1:], e, interp)
        ch._filepos = 0
        ch._rpath = path  # CRDATE reads its mtime
        _maybe_nbin(ch, path)
        if mode == "READB":  # binary input (READB/GC-READ)
            ch._binary = True
        _set_channel_names(interp, ch, args[1:], path)
        interp._channels.append(ch)
        return ch
    if mode.startswith("PRINT"):
        if not cands:
            return _open_fail(args[1:], "NO FILE NAME", interp=interp)
        path = cands[0]  # write to the sname subdir
        # the era OS opens the file NOW, so an unwritable directory fails the
        # OPEN itself (the ch11.2.1 FALSE) -- it must not surface later as a
        # raised error out of the CLOSE-time flush
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
        except OSError as e:
            return _os_open_fail(args[1:], e, interp)
        if not os.access(os.path.dirname(path), os.W_OK):
            return _os_open_fail(args[1:], PermissionError(13, "Permission denied"), interp)
        # "PRINTB" is a BINARY output channel (ch11.2): GC-DUMP/PRINTB write raw
        # bytes to it.  "PRINTO"/"PRINTI" update a file in place (seed with its
        # current text); plain "PRINT" and "PRINTB" start empty.
        binary = mode == "PRINTB"
        seed = mode in ("PRINTO", "PRINTI") and os.path.isfile(path)
        ch = _channel()
        ch.set(1, T.Fix(_next_channel_number()))  # slot 1: its channel number
        ch.set(2, T.String(mode))  # slot 2: the mode (11.2.8)
        try:
            ch._wbuf = list(open(path, encoding="latin-1").read()) if seed else []
        except OSError as e:  # PRINTO/PRINTI seed unreadable
            return _os_open_fail(args[1:], e, interp)
        ch._wpos = len(ch._wbuf)
        ch._wpath = path
        import re as _re

        if path.lower().endswith((".nlib", ".nbin", ".file")) or _re.search(
            r"\.(sav|fix)\d+$", path.lower()
        ):
            # an era-binary write channel: a 36-bit WORD store is the live
            # content (PRINTB/MYIOT/DB-ACCESS operate on words; CLOSE/BUFOUT
            # encode it back to the evacuated format).  PRINTO seeds from the
            # existing file; PRINT/PRINTB start it afresh.  ".file" and
            # SAVnn/FIXnn names are the pure-mapping databases and their
            # per-'file' recovery copies (ch4.2 -- newlf's GET-FILE output).
            from .. import its36

            try:
                words = (
                    its36.decode(open(path, "rb").read()) if seed and os.path.isfile(path) else []
                )
            except OSError as e:  # era-binary seed unreadable
                return _os_open_fail(args[1:], e, interp)
            ch._era_store = [T.Fix(w - (1 << 36) if w & (1 << 35) else w) for w in words]
            ch._wordpos = 0
            ch._wbuf = []
        if binary:
            ch._binary = True
        _set_channel_names(interp, ch, args[1:], path)
        interp._channels.append(ch)
        return ch
    return _channel()  # other modes: idle channel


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
    tty = {id(interp.gval(nm)) for nm in ("INCHAN", "OUTCHAN") if interp.gassigned(nm, None)}
    if ch is not None and id(ch) in tty:
        raise MDLError("ATTEMPT-TO-CLOSE-TTY-CHANNEL", ch)
    store = getattr(ch, "_era_store", None)
    wbuf = getattr(ch, "_wbuf", None)
    mixed = wbuf is not None and any(isinstance(x, int) for x in wbuf)
    if mixed and getattr(ch, "_wpath", None):  # NBIN mixed stream: an
        from .. import its36  # RSUBR was printed here

        with open(ch._wpath, "wb") as f:
            f.write(its36.encode(its36.pack_stream(wbuf)))
    elif store is not None and getattr(ch, "_wpath", None):
        from .. import its36  # era-binary write channel:

        with open(ch._wpath, "wb") as f:  # encode the word store
            f.write(its36.encode([x.value for x in store if isinstance(x, T.Fix)]))
    elif wbuf is not None:  # flush a write channel to disk
        with open(ch._wpath, "w", encoding="latin-1") as f:
            f.write("".join(wbuf))
    for attr in ("_net_sock", "_net_listen"):  # close any NET sockets
        s = getattr(ch, attr, None)
        if s is not None:
            try:
                s.close()
            except OSError:
                pass
    chans = getattr(interp, "_channels", None)
    if chans and ch in chans:
        chans.remove(ch)  # no longer open (CHANLIST)
    if ch is not None and hasattr(ch, "set"):
        try:
            ch.set(1, T.Fix(0))  # mark closed
        except Exception:
            pass
    return ch if ch is not None else T.False_()
