"""The ITS system-call layer: .CALL and the OS underneath compiled MDL.

This was 80 definitions inside pdp10.py, which made that file two subjects at
once -- a PDP-10 processor and the operating system it ran under.  They are
different things: nothing here decodes an instruction, and nothing in the CPU
knows what a channel or a directory is.

The seam is one edge wide.  The CPU side needs exactly `_its_call` from here
(the UUO 043 trap dispatches to it); this side needs the word format and the
MDL types.  That is the whole boundary, which is why the cut is here and not
somewhere that looked tidier.

HOW THIS COMPARES TO APSIM (~/pdp10-xdev/src/pdp10-apsim/apsim.c), the other
ITS simulation these projects run era code on.  Surveyed 2026-08-26, filtered
by relevance: MDL's own mudsys makes 23 distinct .CALLs (they go through a
DOTCAL macro, so grepping for a literal `.CALL` finds almost nothing, and the
files are `file`-typed data so `grep -a` is required).

  both implement   ACCESS CLOSE CORBLK FILLEN IOT OPEN RCPOS RDMPBT RFNAME
                   RQDATE SDMPBT TTYGET TTYSET
  apsim only       CORTYP DELETE RENMWO RSSIZE STATUS UNLOCK
  neither          FILBLK PGDUMP RCHST RENAME

The ten pymdl lacks do not bite today -- pymdl IS the interpreter, so mudsys
never runs here, and this layer only serves era code on pymdl's own PDP-10
(compiled RSUBRs, the era compiler, the assembled TELL).  That is the list to
check the day someone runs more era code here.

WHERE BOTH IMPLEMENT SOMETHING AND THEY DIFFER, which matters more than the
coverage:

  * TTYGET -- apsim writes 0 to every output word; pymdl returns the stored
    ST1/ST2/STS.  Its STS is _TS_CNS, "this is a console"; apsim's zero says
    it is not one.
  * TTYSET -- apsim advances the PC and discards the request; pymdl stores
    ST1/ST2 and carries the protected bits.  MDL's readch reads-then-SETS
    (readch.mcr187:786), so its request survives here and is dropped there.
  * SIOT argument form -- pymdl REQUIRES arguments 2 and 3 to be addressable
    and signals failure otherwise, because _calls.127 says both are updated as
    the transfer proceeds and an un-addressable one cannot be.  apsim reads
    all three by value and writes back only those typed OUT/BTW, noting that
    "MDL passes all three by value and reads none of them again".  So a caller
    using immediate arguments succeeds there and takes its failure arm here.
  * SIOT at end of file -- apsim steps the byte pointer BEFORE reading the
    channel, so EOF leaves it one past the last byte deposited; pymdl reads
    first and steps after, deliberately, so it points AT that byte.

AND A DIFFERENCE IN KIND, which explains more confusion than any of the above:
for a call it does not implement, pymdl raises with the call NAMED -- "an
invented answer would be worse than a stop that says what is missing" (see
_its_call).  apsim implements the terminal calls as plausible STUBS instead.
Zeros from TTYGET are an invented answer that happens to describe a specific
terminal (%TNPRT, no %TOLWR, no %TOCLC), and they were authoritative-looking
enough to carry three sessions of reasoning about a case-folding difference
that turned out to live in apsim's own tty_in_raw.
"""

from __future__ import annotations

# "Time the system has been up" has no better reading here than the time this
# engine has been up (SSTATU val 5).
import time as _time_mod

from . import types as T
from .env import MDLError
from .pdp10_word import W18, W36, _sixbit, _sixbit_of

# .CALL argument-word flags, its/src/sysen2/name.559: CIMM==1000,,0
# CRET==2000,,0 CERR==3000,,0 CTL==4000,,0 CTLI==5000,,0
_ITS_FLD = 0o7000  # the field those five names live in


_ITS_CIMM = 0o1000  # the RIGHT half IS the value


_ITS_CRET = 0o2000  # deliver the result here


_ITS_CERR = 0o3000  # deliver the error code here


_ITS_CTL = 0o4000  # control bits, fetched


_ITS_CTLI = 0o5000  # control bits, immediate


_ITS_LAST = 0o400000  # last argument word


# IOT per-transfer control bits for terminals (_calls.127, "ITS TTY"), in the
# n.m notation: group n of nine bits, bit m within it, counting from the
# right.  The same bit means different things by DIRECTION.
_TJSIO = 0o2000  # 2.2 out: super-image, no padding or cursor work


_TIPEK = 0o20000  # 2.5 in:  peek -- don't remove the char


# OPEN control bits (_calls.127): 1.1 read/write, 1.2 unit/block, 1.3
# ascii/image, and for the DSK device 2.7 %DOWOV, write-over
_OP_WRITE, _OP_BLOCK, _OP_IMAGE = 0o1, 0o2, 0o4


_OP_WOV = 0o100000


# CORBLK, SYSTEM;CORE core.83.  Mode bits -- the caller writes them in the
# RIGHT half and the kernel XORs it into the left before decoding (NCORBL's
# TSC A,CTLBTS(U) / TLC A,(A)), which is why %CB==0,,525252 exists.
_CB_WRT, _CB_RED, _CB_NDW = 0o400000, 0o200000, 0o100000


_CB_PUB, _CB_PRV, _CB_NDR = 0o40000, 0o20000, 0o10000


_CB_CPY, _CB_LOK, _CB_ULK = 0o4000, 0o2000, 0o1000


# job specs (core.83); %JSNUL and %JSALL are documented "NOT VALID FOR CORBLK"
_JS_SELF, _JS_TVB, _JS_NUL = -1, -2, -3


_JS_ALL, _JS_NEW, _JS_ABS = -4, -5, -6


ITS_PAGE = 1 << 10  # words per page: the era's own CORE-BLOCK turns a


# block number into an address with LSH B,10
ITS_PAGES = 1 << 8  # pages in a user's 18-bit address space


_ENGINE_UP = _time_mod.monotonic()


class _CallArg:
    """One .CALL argument word, resolved.

    name.559 names the flag field; the kernel's own decoder is NCORBL's
    ``TLNE C,1000 / TLZA C,-1 / UMOVE C,(C)``.  Bit 1000 in the LEFT half
    (CIMM) means the right half IS the value; otherwise the word is an
    ordinary effective-address spec -- indirect bit, index field, address --
    and the value is what that address holds.

    Both shapes are live in the corpus, which is why reading the word itself
    as the value is not good enough: MUDSAV;SUBRAD writes ``CIMM 777777``
    while the MDL CORE-BLOCK RSUBR (MPROG;CORBLK) writes ``1(AB)``, an index
    off the argument-block register.
    """

    __slots__ = ("word", "kind", "addr", "last")

    def __init__(self, mach, word):
        lh = word >> 18
        self.word = word
        self.kind = lh & _ITS_FLD
        self.last = bool(lh & _ITS_LAST)
        self.addr = (
            None if self.kind == _ITS_CIMM else mach.ea((lh >> 4) & 1, lh & 0o17, word & W18)
        )

    def value(self, mach):
        return self.word & W18 if self.addr is None else mach.rd(self.addr)

    def signed(self, mach):
        """The value as an integer.  An immediate carries 18 bits (the kernel
        reaches it with TLZA C,-1, so -1 arrives as 0,,777777 and is compared
        against %JSELF==,,-1); a fetched word carries all 36."""
        v = self.value(mach)
        if self.addr is None:
            return v - (1 << 18) if v & (1 << 17) else v
        return v - (1 << 36) if v & (1 << 35) else v

    def store(self, mach, w):
        if self.addr is not None:
            mach.wr(self.addr, w)


def _call_args(mach, block):
    """The block's argument words: everything after the header and the SIXBIT
    name, up to and including the one flagged LAST."""
    args = []
    for k in range(2, 20):
        a = _CallArg(mach, mach.rd(block + k))
        args.append(a)
        if a.last:
            break
    return args


def _page_clear(mach, page):
    """Leave nothing at this page: drop its mapping AND its own words.  ITS
    leaves the address unmapped and a reference faults; this machine's core is
    a sparse dict, so an absent word reads as zero.

    Both halves are needed.  Dropping only the mapping would expose whatever
    the page held BEFORE it was aliased, which is neither a deleted page nor
    NCORB5's fresh one.  The page it was mapped ONTO is untouched -- that is
    the other name for the same physical page, and it survives."""
    mach.shared.discard(page)
    mach.pagemap.pop(page, None)
    base = page << 10
    for a in range(base, base + ITS_PAGE):
        mach.core.pop(a, None)


def _chan_wordpos(ch):
    """A channel's access pointer, in WORDS.  pymdl rides word positions on
    the character position at five characters per word -- MYIOT's convention
    (subrs/nlibdb.py), which is the evacuated-text rendering's own."""
    pos = getattr(ch, "_wordpos", None)
    if pos is not None:
        return pos
    return (getattr(ch, "_filepos", 0) or 0) // 5


def _set_chan_wordpos(ch, w):
    if getattr(ch, "_era_store", None) is not None:
        ch._wordpos = w
    else:
        ch._filepos = w * 5
    try:
        from .subrs.io import _sync_access

        _sync_access(ch)  # slot 17, the access pointer
    except Exception:
        pass


def _map_file_page(mach, dest, store, filepage):
    """Read one page of the FILE into the destination page.  False when that
    page is past end of file (NCORE8's "REACHED EOF, CAN'T INSERT PAGE").

    Read EAGERLY, not held as a reference to the open channel: MDL maps its
    pure library and then CLOSES the channel while the mapping lives on, so
    the words have to be here already.  (%CBCPY, "make a copy -- disk files
    only", is therefore not observably different from a plain map here.)"""
    off = filepage * ITS_PAGE
    if off >= len(store):
        return False
    _page_clear(mach, dest)  # a new mapping replaces any old
    base = dest << 10
    for k in range(ITS_PAGE):
        i = off + k
        if i >= len(store):
            break
        w = getattr(store[i], "value", 0) & W36
        if w:
            mach.core[base + k] = w
    return True


def _corblk_done(disk, last):
    """ "When disk file pages are inserted, the access pointer is left
    pointing after the last word of the last page inserted" (_calls.127,
    arg 4)."""
    if disk is not None and last is not None:
        _set_chan_wordpos(disk, (last + 1) * ITS_PAGE)
    return True


def _its_corblk(mach, args):
    """CORBLK -- map, share or delete a page (SYSTEM;CORE core.83).

    (mode, into-job, into-page, from-job, from-page).  A missing 4th argument
    means the 2nd ("IF NO 4TH ARG, SAME AS 2ND"), a missing 5th the 3rd.  The
    3rd argument's LEFT half, when negative, is a BLOCK count: NCORX repeats
    the mapping with ``ADD C,[1,,1]`` and writes both page numbers back
    through SRN3/SRN4 each pass -- the 5th only if it was given.

    The source may also be a DISK CHANNEL -- "GET N'TH PAGE IN FILE"
    (NCORQ1) -- which is how MDL brings in its pure library.  Those pages are
    read EAGERLY rather than kept as a reference to the open file, because
    MDL closes the channel while the mapping lives on.
    """
    if len(args) < 3:
        return False
    mode = args[0].value(mach)
    flags = ((mode >> 18) ^ (mode & W18)) & W18  # "RH XOR'D INTO LH"
    if flags & _CB_NDW:  # NCORB9: force write
        flags |= _CB_WRT  # implies write
    into = args[1].signed(mach)
    src_job = args[3].signed(mach) if len(args) > 3 else into
    if into in (_JS_NUL, _JS_ALL) or src_job in (_JS_NUL, _JS_ALL):
        return False  # "NOT VALID FOR CORBLK"
    if into != _JS_SELF:
        raise MDLError("ITS .CALL CORBLK: into %s not bridged" % _js_name(into))
    disk = store = None
    if src_job >= 0:
        # A non-negative source is a CHANNEL number.  _calls.127's error 14
        # is BAD CHANNEL NUMBER for a source that is not one.
        disk = _its_channel(mach, src_job & W18)
        if disk is None:
            return False
        try:
            from .subrs.nlibdb import _db_words

            store = _db_words(disk)
        except Exception:
            return False  # error 34, WRONG TYPE
    elif src_job not in (_JS_SELF, _JS_NEW):
        raise MDLError("ITS .CALL CORBLK: from %s not bridged" % _js_name(src_job))
    c = args[2].value(mach)
    if len(args) > 4:
        e = args[4].value(mach) & W18
    elif disk is not None:
        # "If source is a disk file, the current access pointer rounded down
        # to a page boundary is the default" (_calls.127 arg 5).
        e = _chan_wordpos(disk) // ITS_PAGE
    else:
        e = c & W18
    last = None  # the last FILE page inserted
    while True:
        # The destination page must be in range, on BOTH paths: core.83
        # guards the insert (NCORL) and the delete (NCORD) with the same
        # TRNE C,-400 / JRST OPNL33, and _calls.127 lists it as error 33,
        # MEANINGLESS ARGS.
        #
        # The 55 answers <CORE-BLOCK <CHTYPE 0 WORD> -1 300 -1 300> with
        # 307200 -- a success -- and round 40 deleted this check on the
        # strength of that.  That measurement was an APSIM artifact: its
        # CORBLK does `if (p < 0 || p >= C10_NPAGES) break;`, quietly
        # dropping out of the page loop and reporting success where ITS
        # refuses the call.  The kernel is the authority; the oracle here
        # is MDL 55 on a SIMULATED ITS, and the simulation is what differed.
        dest, src = c & W18, e & W18
        if dest >= ITS_PAGES:
            return False
        if flags == 0:  # NCORB9's JUMPE A,NCORD
            _page_clear(mach, dest)
        elif disk is not None:
            if _map_file_page(mach, dest, store, src):
                last = src
            else:
                # NCORE8/NCORE6: past EOF, the page cannot be inserted.  The
                # request becomes a DELETE -- unless the caller INSISTED on
                # access, in which case it fails (OPNL32, "can't grant
                # access to page", _calls.127 error 32).
                if flags & (_CB_NDR | _CB_NDW | _CB_PUB | _CB_PRV | _CB_LOK | _CB_ULK):
                    return False
                _page_clear(mach, dest)
        elif src_job == _JS_NEW:
            # core.83's three way.  Every address on this core is readable
            # and writable, so a page "exists" always and is read-only never;
            # what is left of the three arms is the one distinction this
            # machine can make.  Shared -> NCORB5's "JUST REPLACE WITH FRESH
            # PAGE"; unshared -> NCORF0, which documents the kernel's own bug
            # that a fresh page is RE-USED IN PLACE, contents and all.
            if dest in mach.shared or dest in mach.pagemap:
                _page_clear(mach, dest)
        elif dest != src:
            mach.pagemap[dest] = mach.pagemap.get(src, src)
            mach.shared.add(dest)
            mach.shared.add(src)
        else:
            # MAPPUR's me->me CORBLK: the page does not move, it becomes
            # SHARED, which is what makes the next %JSNEW replace it.
            if flags & _CB_RED:
                mach.shared.add(dest)
        if not c & (1 << 35):  # NCORX's JUMPGE C: LH positive,
            return _corblk_done(disk, last)  # so not block mode -- done
        c = (c + 0o000001000001) & W36  # ADD C,[1,,1]: count and page
        e = (e + 1) & W36  # ADDI E,1
        args[2].store(mach, c)
        if len(args) > 4:  # "REWRITE 5TH ARG ONLY IF GIVEN"
            args[4].store(mach, e)
        if not c & (1 << 35):
            return _corblk_done(disk, last)


def _js_name(spec):
    return {
        _JS_SELF: "%JSELF",
        _JS_TVB: "%JSTVB",
        _JS_NUL: "%JSNUL",
        _JS_ALL: "%JSALL",
        _JS_NEW: "%JSNEW",
        _JS_ABS: "%JSABS",
    }.get(spec, "job/channel %d" % spec)


def _its_channel(mach, num):
    """The pymdl CHANNEL whose ITS channel number is `num`.

    A CHANNEL's slot 1 IS that number (ch11.2.1), and pymdl already hands out
    distinct ones -- OUTCHAN 1, INCHAN 2, opened files from 8 up -- so the
    lookup is the channel list itself rather than a second registry that
    could drift out of step with it."""
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return None
    chans = list(getattr(interp, "_channels", []))
    for nm in ("INCHAN", "OUTCHAN"):
        try:
            chans.append(interp.gval(nm))
        except Exception:
            pass
    for ch in chans:
        if getattr(ch, "type_name", None) != "CHANNEL":
            continue
        try:
            if int(getattr(ch.nth(1), "value", -1)) == num:
                return ch
        except Exception:
            continue
    return None


def _deliver(mach, args, values):
    """Fill the CRET slots, in order, with the call's return values.

    ITS returns "val 1, val 2, ..." into whichever argument words the caller
    flagged CRET (name.559), so a caller wanting only the first writes only
    one -- which is exactly what MBPROG;HOSTS does with FILLEN, while
    COMBAT;PRIVAT writes three for RFNAME."""
    it = iter(values)
    for a in args:
        if a.kind != _ITS_CRET:
            continue
        try:
            a.store(mach, next(it) & W36)
        except StopIteration:
            return


def _its_fillen(mach, args):
    """FILLEN -- get file length (its/doc/sysdoc/_calls.127):

        arg 1   disk channel number
        val 1   file length in bytes of the size the channel is open in
        val 2   the size of those bytes
        val 3   length in the size it was WRITTEN in
        val 4   the size of those bytes

    pymdl's own FILE-LENGTH already draws val 1's distinction -- WORDS on a
    binary channel, characters rounded up to a multiple of five on a text one
    (11.7.5) -- so this reads it rather than measuring the file a second and
    differently-wrong way.  Vals 3 and 4 repeat 1 and 2, which is what the
    kernel's NFILL2 does when the written size is the current size.
    """
    ch = _its_channel(mach, args[0].signed(mach) & W18)
    if ch is None:
        return False  # NFILLEN's OPNL34: "NOT A FILE"
    from .subrs.builtins2 import s_file_length

    interp = getattr(mach, "_interp", None)
    try:
        n = int(getattr(s_file_length(interp, [ch]), "value", 0))
    except Exception:
        return False
    mode = ch.nth(2)
    binary = isinstance(mode, T.String) and mode.value.endswith("B")
    bits = 36 if binary else 7
    _deliver(mach, args, [n, bits, n, bits])
    return True


def _date_word(lt):
    """The DSK-format date word, timrts.42's field table: year-1900 at
    177000,,0, month at 740,,0, day at 37,,0, and seconds-since-midnight
    DOUBLED in the right half at 777776, low bit the Daylight Savings bit.

    RQDATE and RFDATE share it -- _calls.127 describes RFDATE's fields
    separately (4.7-4.1 year, 3.9-3.6 month, 3.5-3.1 day, 2.9-1.1 the time in
    half-seconds) and they are the same bits.  Its "year (mod 100.)" wording
    and the kernel's year-1900 cannot be told apart from any date the era
    could produce, and the field is 7 bits, which reaches 2027; the kernel is
    the better authority, so year-1900 it is, for both."""
    lh = (((lt.tm_year - 1900) & 0o177) << 9) | ((lt.tm_mon & 0o17) << 5) | (lt.tm_mday & 0o37)
    secs = lt.tm_hour * 3600 + lt.tm_min * 60 + lt.tm_sec
    return ((lh & W18) << 18) | ((secs << 1) & 0o777776)


def _its_iot(mach, args):
    """IOT -- input/output transfer (_calls.127).

        cbits   per-IOT mode bits, device dependent (a CTL/CTLI argument)
        arg 1   channel number; its LEFT half is XOR'd with the control bits
        arg 2   location for the transfer.  "May not be immediate."  "For
                unit mode, this is the word to output from or read into."
        arg 3   (optional) device-independent bits, "not currently used"

    Unit mode moves ONE BYTE of the channel's byte size, right-justified in
    that word: a character on a text channel, a word on a binary one -- the
    distinction FILLEN already draws from the same channel.  (Block mode,
    where arg 2 is an AOBJN pointer to a buffer, is pymdl's MYIOT.)

    Of the terminal control bits only %TJSIO has a referent here: "super-image
    output.  No padding or cursor control is performed", which selects the raw
    emit over the one that renders control characters as ^X (ch11.8).  %TIPEK
    maps onto NEXTCHR.  The rest -- echo mode, line continuation, **MORE**
    processing, activation characters -- describe a real terminal's behaviour
    and are accepted and ignored rather than refused, since ITS applies them
    to the channel and hands back the same transfer either way.
    """
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return False
    ctl, plain = 0, []
    for a in args:
        if a.kind == _ITS_CTLI:
            ctl ^= a.word & W18
        elif a.kind == _ITS_CTL:
            ctl ^= a.value(mach) & W18
        elif a.kind != _ITS_CRET:
            plain.append(a)
    if len(plain) < 2:
        return False
    cw = plain[0].value(mach)
    ctl ^= (cw >> 18) & W18  # "LH XOR'd with control bits"
    loc = plain[1]
    if loc.addr is None:
        return False  # error 33: "The second argument was immediate."
    ch = _its_channel(mach, cw & W18)
    if ch is None:
        return False  # error 14, BAD CHANNEL NUMBER
    mode = ch.nth(2)
    mode = mode.value if isinstance(mode, T.String) else ""
    out = mode.startswith("PRINT")
    if mode.endswith("B"):  # 36-bit bytes: one WORD
        try:
            from .subrs.nlibdb import _db_words, _sfix

            store = _db_words(ch)
        except Exception:
            return False
        pos = _chan_wordpos(ch)
        if out:
            while len(store) <= pos:
                store.append(T.Fix(0))
            store[pos] = _sfix(mach.rd(loc.addr))
        else:
            if pos >= len(store):
                return False  # end of file
            mach.wr(loc.addr, getattr(store[pos], "value", 0) & W36)
        _set_chan_wordpos(ch, pos + 1)
        return True
    if out:  # 7-bit bytes: one CHARACTER
        from .subrs.io import _emit

        _emit(interp, chr(mach.rd(loc.addr) & 0o177), ch, display=bool(ctl & _TJSIO))
        return True
    c = _console_read(interp, ch, peek=bool(ctl & _TIPEK))
    if c is None:
        return False  # end of file
    mach.wr(loc.addr, c)
    return True


def _console_read(interp, ch, peek=False):
    """One byte of channel input for IOT/SIOT, AS AN ITS CONSOLE DELIVERS IT.

    For a file (or INT, or NET) channel this is _read_char, untranslated: the
    compiler gates read their sources through IOT and a translation there
    would corrupt them.  For a CONSOLE it is the terminal boundary, and two
    things change:

    * TYPED TEXT ACTUALLY ARRIVES.  _read_char's fallthrough for a bare TTY
      channel is an endless "\n" stub, so a program reading its console
      through IOT got newlines forever and the scripted input never came.
      This serves interp._tyi_chars, refilled a line at a time from the same
      scripted-input machinery TYI uses.

    * RETURN IS CR.  A real ITS terminal sends 015 for the Return key and
      nothing on ITS watches for LF, so the host's "\n" is translated to
      015 AT THIS BOUNDARY ONLY.  apsim does the same in tty_in_raw, added
      for a measured failure, not as a precaution: MIDAS's line reader tests
      for ^M, so a host pipe's bare LF entered the line as an ordinary
      character and it waited forever -- read `ts hello_hello` and stopped.
      The same hang reproduces here (tests/test_its_call.py, the MIDAS-style
      line reader), which is what makes this a witnessed fix rather than a
      speculative one.  MDL's OWN reader is Python and never passes this way,
      so "MDL reads host text natively" stands untouched.

    A console with nothing left to type answers an endless empty line -- CR
    forever -- rather than EOF, because a real console BLOCKS rather than
    ending; the pre-fix stub had the same never-EOF shape, in LF.
    """
    from .subrs.io import _read_char

    if not _is_tty(interp, ch):
        c = _read_char(interp, [ch, T.False_()], peek=peek)
        return ord(c.ch) if isinstance(c, T.Character) else None
    if not getattr(interp, "_tyi_chars", ""):
        try:
            interp._tyi_chars = interp._read_line() + "\n"
        except SystemExit:
            return 0o15  # nothing left to type: an endless empty line
        except Exception:
            return 0o15
    c = interp._tyi_chars[0]
    if not peek:
        interp._tyi_chars = interp._tyi_chars[1:]
    return 0o15 if c == "\n" else ord(c) & 0o177


def _iot_setup(mach, args):
    """The (control bits, positional arguments) an IOT-family call starts
    from: cbits arrive as CTL/CTLI words and the channel's own LEFT half is
    XOR'd in on top ("both before and after the IOT")."""
    ctl, plain = 0, []
    for a in args:
        if a.kind == _ITS_CTLI:
            ctl ^= a.word & W18
        elif a.kind == _ITS_CTL:
            ctl ^= a.value(mach) & W18
        elif a.kind != _ITS_CRET:
            plain.append(a)
    return ctl, plain


def _its_siot(mach, args):
    """SIOT -- byte-string in/out transfer (_calls.127).

        cbits   same as for IOT
        arg 1   I/O channel number
        arg 2   byte pointer to the string ("must not be indexed or indirect")
        arg 3   count of bytes to be transferred
        arg 4   (optional) device-independent special mode bits

    "The second and third arguments are updated as the transfer proceeds.
    If an end of file condition occurs … they may not be fully counted out."
    That write-back is the substance of the call, not a formality: it is how
    the caller learns how much moved.

    The byte SIZE comes from the pointer itself rather than from the channel,
    which is what makes SIOT "notably efficient for … TTY superimage output".
    """
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return False
    ctl, plain = _iot_setup(mach, args)
    if len(plain) < 3:
        return False
    cw = plain[0].value(mach)
    ctl ^= (cw >> 18) & W18
    ch = _its_channel(mach, cw & W18)
    if ch is None:
        return False  # error 14, BAD CHANNEL NUMBER
    bp_arg, n_arg = plain[1], plain[2]
    if bp_arg.addr is None or n_arg.addr is None:
        return False  # both are UPDATED: both need one
    bp = mach.rd(bp_arg.addr)
    if (bp >> 22) & 1 or (bp >> 18) & 0o17:
        return False  # "must not be indexed or indirect"
    n = mach.rd(n_arg.addr) & W36
    mode = ch.nth(2)
    mode = mode.value if isinstance(mode, T.String) else ""
    out = mode.startswith("PRINT")
    # _emit1, NOT _emit: SIOT is an OS-level transfer, UNDER MDL's output
    # plumbing, so the ch11.7.8 transcript-channel echo must not see it.
    # July 1977's TELL is the proof: its SIOT writes the console and its
    # <MCALL 2 PRINTSTRING> writes the script channel itself -- the manual
    # copy exists BECAUSE superimage output bypasses the echo.  Routing SIOT
    # through _emit doubled every TELL line in the script file where the era
    # tape (9005143, dsk/apsim staged) writes one copy -- zork-mdl's oracle
    # run, 2026-08-29.
    from .subrs.io import _emit1

    moved = 0
    while moved < n:
        if out:
            bp = mach._bp_incr(bp)  # ILDB order: step, then load
            _emit1(interp, chr(mach._bp_load(bp) & 0o177), ch, display=bool(ctl & _TJSIO))
        else:
            # read BEFORE stepping, so end of file leaves the pointer at the
            # last byte actually deposited rather than one past it
            c = _console_read(interp, ch)
            if c is None:
                break
            bp = mach._bp_incr(bp)
            mach._bp_deposit(bp, c)
        moved += 1
    mach.wr(bp_arg.addr, bp)
    mach.wr(n_arg.addr, (n - moved) & W36)
    return True


def _its_open(mach, args):
    """OPEN -- open a file (_calls.127).

        cbits   1.1 0=read 1=write, 1.2 0=unit 1=block, 1.3 0=ascii 1=image,
                2.7 %DOWOV write-over mode
        arg 1   channel number; its LEFT half is XOR'd with the control bits
        arg 2   left-justified device name
        arg 3   file name 1        arg 4   file name 2
        arg 5   sname; "if not present, defaults to executing job's current
                sname"

    The bits become pymdl's mode STRING: 1.3 is READ vs READB, 1.1 is READ vs
    PRINT, and 2.7 selects the write mode that keeps the existing file rather
    than replacing it.  Unit versus block (1.2) does not change what the file
    IS, only how IOT moves through it, so it does not appear in the string.

    ITS opens on the channel number the CALLER names, where pymdl's own OPEN
    hands out the next free one.  The opened channel's slot 1 is therefore set
    to the requested number -- that is what every later IOT, CLOSE, FILLEN and
    CORBLK looks it up by -- and whatever was on that number is closed first,
    as opening over a live channel would otherwise leave two claiming it.
    """
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return False
    ctl, plain = _iot_setup(mach, args)
    if len(plain) < 4:
        return False
    cw = plain[0].value(mach)
    ctl ^= (cw >> 18) & W18
    num = cw & W18
    dev = _sixbit(plain[1].value(mach))
    fn1 = _sixbit(plain[2].value(mach))
    fn2 = _sixbit(plain[3].value(mach))
    if len(plain) > 4:
        sname = _sixbit(plain[4].value(mach))
    else:
        from .subrs.builtins2 import s_sname

        sname = getattr(s_sname(interp, []), "value", "")
    if ctl & _OP_WRITE:
        mode = "PRINTO" if ctl & _OP_WOV else "PRINT"  # %DOWOV keeps the file
    else:
        mode = "READ"
    if ctl & _OP_IMAGE:
        mode += "B"
    old = _its_channel(mach, num)
    if old is not None:
        from .subrs.channels import s_close

        try:
            s_close(interp, [old])
        except MDLError:
            return False  # the TTY is not ours to reopen
    from .subrs.channels import s_open

    try:
        ch = s_open(
            interp, [T.String(mode), T.String(fn1), T.String(fn2), T.String(dev), T.String(sname)]
        )
    except MDLError:
        return False
    if getattr(ch, "type_name", None) != "CHANNEL":
        return False  # #FALSE: the file did not open
    ch.set(1, T.Fix(num))  # the channel number ITS was given
    return True


def _its_close(mach, args):
    """CLOSE -- close an input/output channel (_calls.127, arg 1 the channel
    number)."""
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if not plain:
        return False
    ch = _its_channel(mach, plain[0].signed(mach) & W18)
    if ch is None:
        return False  # error 14, BAD CHANNEL NUMBER
    from .subrs.channels import s_close

    try:
        s_close(getattr(mach, "_interp", None), [ch])
    except MDLError:
        return False  # closing the TTY is an error here
    return True


def _its_demsig(mach, args):
    """DEMSIG -- demon signal (_calls.127).

        arg 1   SIXBIT name of the demon to signal
        arg 2   optional: zero => signal once only; positive => signal
                repeatedly every 2*n minutes; negative => load the demon but
                do not signal

    pymdl has no system job to create a demon out of SYS:ATSIGN <name>, but it
    has the registry <DEMSIG> itself answers from, so the two agree by
    construction.  A negative arg 2 asks to LOAD without signalling, which
    here is exactly the "does it exist" question and no signal.
    """
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if not plain:
        return False
    name = _sixbit(plain[0].value(mach))
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return False
    if len(plain) > 1 and plain[1].signed(mach) < 0:
        return name in (getattr(interp, "daemons", None) or {})
    from .subrs.system import s_demsig

    return not T.is_false(s_demsig(interp, [T.String(name)]))


def _its_rcpos(mach, args):
    """RCPOS -- read cursor position (ITS TTY, _calls.127).

        arg 1   <TTY> or <JOBDEV>
        val 1   main program area cursor position
        val 2   echo area cursor position

    "the vertical position in the left half and the horizontal position in
    the right half" -- pymdl keeps both on the channel, slot 16 the line on
    the page and slot 14 the column.

    There is no echo area here (it is SCML that sets one up), so a caller
    asking for val 2 gets the failure arm rather than an invented zero, which
    would read as "the echo-area cursor is at home".
    """
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if not plain:
        return False
    ch = _its_channel(mach, plain[0].signed(mach) & W18)
    if ch is None:
        return False
    if sum(1 for a in args if a.kind == _ITS_CRET) > 1:
        return False  # val 2: no echo area exists
    try:
        vert = int(getattr(ch.nth(16), "value", 0))
        horiz = int(getattr(ch.nth(14), "value", 0))
    except Exception:
        return False
    _deliver(mach, args, [((vert & W18) << 18) | (horiz & W18)])
    return True


# TTYSTS bits TTYSET "may not alter", _calls.127: %TSFRE 4.9, %TSHDX 4.7,
# %TSLCZ 3.3, %TSCNS 3.1, "nor may the RH" (the controlling job's user index)
_TS_FRE, _TS_HDX, _TS_LCZ, _TS_CNS = 1 << 35, 1 << 33, 1 << 20, 1 << 18


_TS_PROTECTED = _TS_FRE | _TS_HDX | _TS_LCZ | _TS_CNS | W18


def _is_tty(interp, ch):
    """True for the console channels.  TTYGET and friends are documented to
    answer error 34, WRONG TYPE DEVICE, for anything else."""
    for nm in ("INCHAN", "OUTCHAN"):
        try:
            if interp.gval(nm) is ch:
                return True
        except Exception:
            pass
    return False


def _tty_vars(ch):
    """The ITS terminal variables this machine keeps for a console.

    None of the echo, activation and interrupt bits DO anything here -- there
    is no per-character-class terminal behind them.  What the corpus actually
    does with them is MPROG;TTY's TTY-GET / TTY-SET pair, which reads the
    three words into a <UVECTOR [3 <PRIMTYPE WORD>]>, changes some bits and
    writes them back; keeping the words makes that round trip exact, which is
    the observable the era code depends on.

    Screen size is NOT kept here -- that is real, and lives where MDL already
    keeps it, in the channel's own slots 15 and 13.

    THE CASE BITS ARE THE INTERESTING ONES AND ARE STILL INERT.  TCTYP 0 is
    %TNPRT, a printing terminal, and the TTYOPT bits %TOCLC (4.7, "convert
    lower case input to upper case") and %TOLWR (3.5, "this tty has a lower
    case keyboard") are zero -- so these words DECLARE a 1977 hardcopy teletype
    with no lower-case keyboard, which is also exactly what apsim answers
    TTYGET with.  That turned out to explain the only difference in a
    260-command comparison between pymdl and the era's own compiler output on
    identical source: June's Echo Room repeats what you type, and the era side
    echoed ECHO where pymdl echoes echo (zork-player, with the apsim session).
    Neither is wrong -- the two transcripts assumed different terminals -- and
    the MDL manual's "MDL accepts and distinguishes between upper and lower
    case" (1.2) stands untouched, because whatever upcases is BELOW the
    language.

    AND THE DECLARED DEFAULTS DO NOT EXPLAIN THE DIFFERENCE, which is the step
    worth being careful about: pymdl declares TCTYP 0 / ST1 0 exactly as apsim
    answers TTYGET, and <PRINC "AbCdEf"> still prints AbCdEf here and ABCDEF
    there.  Identical declarations cannot produce different behaviour, so what
    differs is not the bits but WHO READS THEM -- something above them on the
    apsim side acts, and here nothing does.  Matching apsim's defaults was
    therefore never going to be sufficient, and saying "both declare the same
    terminal and neither acts on it" was wrong about the half that matters.

    MDL IS NOT PASSIVE ABOUT THESE WORDS -- IT SETS THEM.  Its own teletype
    handler, mudsys/readch.mcr187:786 on tape 9006255, does

        DOTCAL  TTYGET,[[1000,,TTYOUT],[2000,,0],[2000,,A],[2000,,B]]
        DOTCAL  TTYSET,[[1000,,TTYOUT],MODE1,MODE2,B]

    with MODE1/MODE2 defined at fopen.mcr453:4346 as 232020,,202020 and
    232023,,330320.  So MDL reads the current modes (asking for FOUR words and
    discarding the first, which settles that a write to a fifth output word
    cannot reach it) and then TELLS ITS what it wants, passing the third word
    back unchanged.  Found by the zork-player session; the calls go through a
    DOTCAL macro rather than a literal .CALL, which is why grepping the
    interpreter for .CALL suggests it never asks.

    THIS REFRAMES THE QUESTION.  It is not "MDL inherits whatever terminal it
    is given"; it is "MDL requests a configuration".  apsim treats TTYSET as a
    no-op, so on that emulator the request is discarded -- which is a candidate
    explanation for the upcasing being visible there and not here.

    pymdl's own TTYSET (below) does NOT discard it: it stores ST1/ST2 and
    carries the protected STS bits.  So era code running on this machine's
    PDP-10 gets its request honoured.  What is still missing is that PYMDL'S
    OWN reader -- the Python interpreter, which is what plays Zork -- never
    consults these words, so a mode MDL would have set has no effect on host
    input.  That is the gap, and it is a real one now that MODE1/MODE2 are
    known literals rather than a guess.

    THE UPCASING IS THE ITS TERMINAL DRIVER'S, AND IT IS NOT ON BY DEFAULT.
    Read out of apsim's own source rather than inferred: tty_in_raw does

        if (ItsTtyClc && c >= 0141 && c <= 0172) c ^= 040;

    -- an XOR, which is why grepping that emulator for `toupper` finds only
    filename and RADIX-50 handling.  Its comment carries the era citation: the
    TERMINAL folds case, ts3tty.402 doing it in TTYI11 as the character
    arrives (`XORI A,40`) when %TOCLC is set in that line's TTYOPT.

    %TOCLC IS NOT A DEFAULT, and the sentence here previously said it was --
    that %TOCLC is "one of the four bits in %TOUSR that a user's terminal
    starts with (bits.117)".  Wrong reading of %TOUSR: it is the mask of bits a
    user may CHANGE, not a starting set.  The fold is a property of the LINE,
    turned on with ^_U, so the default is unfolded.  Corrected by the apsim
    session, whose emulator defaults it off for this reason -- and it reached
    this file FROM that emulator's comment while that comment was still wrong,
    which is the strongest argument there is for a corrected comment that says
    what it used to say: a bare fix here would have left the same claim live in
    whatever else copied it.  (Traced by them to bits.117, which heads
    `;DEFINE BITS WHICH ARE USER-OPTIONS` and whose one use CLEARS them.)
    Worth keeping visible too because it is the same shape as the %TOLWR decode
    below -- a
    bit's NUMBER read correctly out of a word whose MEANING was not checked --
    and because it was load-bearing: it is why the fold looked like something
    an era terminal would do to MDL unasked.  With it gone, %TGSPC clear in all
    twelve groups and an unfolded line agree, and lower case survives to MDL.

    So MDL never receives lower case from a FOLDED terminal, and
    the manual's "MDL accepts and distinguishes between upper and lower case"
    (1.2) is untouched -- the language is case-sensitive and simply is not
    being handed lower case.

    THE FOLDING IS NOW A FLAG, `ItsTtyClc`, default 0 and set by
    APSIM_TTY_FOLD.  It was NOT a flag when the ECHO comparison was made: the
    fold was unconditional then, and the stale-looking comment above it
    ("Nothing here clears %TOCLC yet, so this is on") was simply true when
    written.  The flag and its off-by-default came afterwards, in response to
    this diagnosis.  I first recorded here that the ECHO transcript must have
    had the option enabled -- reading today's source to infer yesterday's run,
    which is wrong and is the same error this file documents elsewhere: a
    conclusion one layer past its evidence.  Corrected on zork-player's
    timeline.

    With apsim's current default and lower-case input the two now agree
    exactly -- 546 lines, 0 differing blocks, at 285/285 with nothing seeded on
    either side -- so pymdl needed no change for this, and the Echo Room
    answers `echo` on both.

    WHAT THOSE TWO WORDS SAY, DECODED -- and the framing was the answer.
    THEY ARE NOT TTYOPT.  _CALLS.127:4594 has TTYGET/TTYSET reading and
    setting TTYST1/TTYST2/TTYSTS, while TTYOPT is a different per-TTY variable,
    reached only by CNSGET/CNSSET/TTYVAR (ttyvar.105:196).  %TOCLC (4.7) and
    %TOLWR (3.5) are TTYOPT bits, so TTYSET CANNOT REACH THEM and neither
    appears in these words.  The plausible-looking decode implying %TOLWR set
    was therefore a category error rather than a wrong bit convention -- 3.5 IS
    set in MODE1, but in TTYST1 that position falls inside the DIGITS group and
    is that group's %TGPIE.  Distrusting it was right.

    AND THEY ARE NOT FLAG WORDS AT ALL.  Each is SIX GROUPS OF SIX BITS, one
    group per character class, the same six properties in every group
    (_CALLS.127:4598) -- six bits is two octal digits, so the twelve digits of
    the word ARE the six groups, left to right.  That is the footnote the
    convention looked like it had:

        1.6 %TGMPE  echo at main program level (when IOT'ed)
        1.5 %TGPIE  echo at interrupt level (when typed)
        1.4 %TGIMG  echo in image mode
        1.3 %TGSPC  special hack: convert lower case to upper
        1.2 %TGACT  activation character
        1.1 %TGINT  interrupt character

      MODE1 = 232020,,202020            MODE2 = 232023,,330320
        23  control characters            23  ^G ^S           PIE ACT INT
        20  LETTERS, both cases           20  tab, linefeed   PIE
        20  digits                        23  ALTMODE (33)    PIE ACT INT
        20  punctuation                   33  ^M (return)     PIE IMG ACT INT
        20  operators                     03  RUBOUT (177)    ACT INT
        20  brackets                      20  space, ^H       PIE

    WHAT MDL ASKS FOR IS COHERENT AND WORTH HAVING: altmode and carriage
    return are activation AND interrupt characters -- they complete a read and
    they interrupt -- rubout is activation+interrupt but deliberately NOT
    echoed, because MDL draws deletion itself, and everything else echoes at
    interrupt level, i.e. the system echoes as you type.  Altmode terminating
    a form falls straight out of this.

    NONE OF WHICH IS REALISED ANYWHERE, AND BOTH HALVES ARE MEASURED RATHER
    THAN ARGUED FROM MISSING CODE.  Echo: apsim has no echo at all -- typing
    `<+ 2 2>` ESC produces `4` and the typed text never appears -- so the
    %TGPIE bits MDL sets in all twelve groups are unrealised, and nobody
    notices because a transcript holds only MDL's own output.  Activation: on
    the cold interpreted MDL 54 world, `look` ESC is answered and `look` CR
    waits forever, yet MODE2 sets %TGACT on carriage return in the SAME WORD
    that sets it on altmode.  One table, two outcomes, so nothing is consulting
    the table -- MDL's own reader decides.  That is a proof rather than an
    absence-of-code argument, and it is why zeros cost nothing.  (apsim
    session, which also retracted an earlier "apsim echoes input" reading:
    doubled output was <PRIN1 X> printing X and returning it for the listener
    to print again.  Nothing here ever rested on that claim -- the Echo Room
    finding above is about CASE, and its cause is the input fold in tty_in_raw,
    which is real code -- but the retraction is recorded so no future reader
    reconstructs the inference.)

    AND IT SETTLES THE CASE QUESTION.  The only folding bit TTYSET can reach is
    %TGSPC, and MDL leaves it CLEAR in all twelve groups, letters included.
    MDL never calls CNSSET either -- its library exposes CNSGET/CNSSET as
    SUBRs, but readch.mcr187 uses TTYGET/TTYSET only -- so it does not ask for
    %TOCLC by the other route.  MDL DOES NOT REQUEST FOLDING, BY EITHER ROUTE.
    The paragraphs above stand as written and the fold stays the terminal's
    accident, which is the outcome that needed checking rather than assuming.
    (Decoded by the apsim session out of SYSDOC;_CALLS.127, outside this repo.)

    NOTHING CONSULTS THESE BITS, BUT THE READER ALREADY AGREES WITH THEM, which
    is a better position than "nothing acts on them" and worth stating exactly.
    Checked against the decode rather than assumed: MODE2 makes ALTMODE an
    activation character, and subrs/io.py's READ terminates a form on \x1b
    alongside whitespace and closing brackets; it makes RUBOUT activation and
    interrupt but NOT echoed, and repl.py's live-terminal path edits with
    rubout while honouring TTYECHO.  So pymdl implements what MDL requests
    NATIVELY rather than by reading the words MDL wrote -- the modes are
    unread, not unhonoured, and no observable currently depends on the
    difference.

    The shape if one ever does is a per-channel terminal property (pymdl has
    the precedent: TTYECHO already lives on the input CHANNEL as _ttyecho).
    What the decode rules out entirely is an unconditional upcase in the
    reader: MDL never asked for one.

    THE ZEROS BELOW ARE THE AUTHENTIC POWER-ON STATE, not a placeholder, which
    is the one thing here that came from reading ITS rather than reasoning
    about it: ts3tty.402:1543, TTYINI, is `SETZM TTYST1(I)` / `SETZM
    TTYST2(I)`.  So a fresh terminal has no activation characters and no echo
    at all, and real programs INHERIT the words from their superior
    (ts3tty.402:590-611), DDT saving and restoring them per ddtord.1462:3234 --
    and a machine with no DDT has to choose what was inherited.  Choosing
    wrong stops every program that never calls TTYSET from reading at all,
    which is the trap.  Any future activation implementation therefore has to
    answer "what would DDT have left here" BEFORE it decides what to honour;
    inheriting zeros and honouring them literally would be faithful to the
    hardware and useless to a caller.  (apsim session, via zork-player.)

    AND THE ACTIVATION HALF IS A DEAD MECHANISM, tested rather than argued.
    "MDL requests CR and ALTMODE as activation characters" is a true statement
    about what MDL ASKS and nothing more: pdp10-xdev built the TTYSET round
    trip specifically to see whether honouring it fixed a cold interpreted
    world hanging on `look` + CR, and it did not -- apsim consults no
    activation state from any source, so the request is consumed by nothing
    there.  Whatever makes cold-vs-restored CR differ lives in MDL's own data,
    its channel object or read tables, not in these words.  Recorded because
    the decode reads like an explanation of CR-terminated input and is not one.

    THE SLOT-13/15-VERSUS-TCTYP DISAGREEMENT IS RESOLVED, AND IT WAS ONE
    CALLER, NOT TWO.  CNSGET answers geometry AND TCTYP AND TTYOPT from a
    SINGLE call, and MDL's own screen package reads exactly those slots off one
    uvector (env/mprog/scr.uta001): THEIGHT <1 .CUV>, TWIDTH <2 .CUV>, and
    TERM-MOVE? <ANDB <5 ...> ,TOERS>.  So "24x80 with TCTYP %TNPRT and TTYOPT
    0" was never two callers wanting two terminals; it was one caller being
    told about an impossible one -- an 80-column printing terminal that cannot
    erase.  Decided in favour of the printing terminal, because that is what
    pymdl's output actually IS: a plain stream, frequently a StringIO, that
    cannot erase or move a cursor.  TCTYP stays 0, TTYOPT is 0 and is now
    ANSWERED -- it was missing from CNSGET altogether, which is precisely the
    slot SCR reads -- and 24x80 is an 80-column, 24-line PAGE rather than a
    screen.  %TNTV with %TOERS/%TOMVB/%TOMVU is what SCR is written to find and
    would be right for a real terminal; here it would invite era screen code to
    emit cursor control into a stream with nowhere to put it.
    """
    v = getattr(ch, "_its_tty", None)
    if v is None:
        v = ch._its_tty = {
            "ST1": 0,
            "ST2": 0,
            "STS": _TS_CNS,  # it is a console, not a device
            "TCTYP": 0,  # %TNPRT, a printing terminal
            "TTYCOM": 0,
            # %TOERS/%TOMVB/%TOMVU all clear: a stream cannot erase or move a
            # cursor, which is what TCTYP 0 already says.  MPROG;SCR reads
            # this as CNSGET value 5 and correctly finds no screen.
            "TTYOPT": 0,
        }
    return v


def _tty_call(mach, args, want):
    """(interp, channel, positional args) for a TTY call, or None when the
    channel is not a console."""
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return None
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if len(plain) < 1:
        return None
    ch = _its_channel(mach, plain[0].signed(mach) & W18)
    if ch is None or not _is_tty(interp, ch):
        return None  # error 34, WRONG TYPE DEVICE
    if sum(1 for a in args if a.kind == _ITS_CRET) > want:
        return None
    return interp, ch, plain


def _its_ttyget(mach, args):
    """TTYGET -- read TTYST1, TTYST2, TTYSTS (ITS TTY, _calls.127).

    Vals 4 and 5 are TTYTYP and TCTYP, of which the document itself says they
    "probably should not be depended upon"; a caller asking for them gets the
    failure arm rather than an answer this machine would be making up."""
    got = _tty_call(mach, args, 3)
    if got is None:
        return False
    _interp, ch, _plain = got
    v = _tty_vars(ch)
    _deliver(mach, args, [v["ST1"], v["ST2"], v["STS"]])
    return True


def _its_ttyset(mach, args):
    """TTYSET -- set TTYST1, TTYST2, TTYSTS (ITS TTY, _calls.127).

    "%TSFRE, %TSHDX, %TSLCZ, and %TSCNS may not be altered, nor may the RH" --
    so those bits of TTYSTS are carried over from the current value rather
    than taken from the caller.  The third word is optional."""
    got = _tty_call(mach, args, 0)
    if got is None:
        return False
    _interp, ch, plain = got
    if len(plain) < 3:
        return False
    v = _tty_vars(ch)
    v["ST1"] = plain[1].value(mach) & W36
    v["ST2"] = plain[2].value(mach) & W36
    if len(plain) > 3:
        sts = plain[3].value(mach) & W36
        v["STS"] = (sts & ~_TS_PROTECTED & W36) | (v["STS"] & _TS_PROTECTED)
    return True


def _its_cnsget(mach, args):
    """CNSGET -- get console parameters (ITS TTY, _calls.127).

        val 1   vertical screen size      val 2   horizontal screen size
        val 3   TCTYP                     val 4   TTYCOM
        val 5   TTYOPT

    The screen sizes are real: MDL keeps them on the channel itself, slot 15
    lines-per-page and slot 13 line-length, and PAGLNT/LINLNT are the same
    numbers.  TCTYP, TTYCOM and TTYOPT are kept for the round trip.

    VAL 5 IS THE ONE WITH A LIVE ERA CALLER, and it was missing here until the
    apsim session pointed out who reads it: MDL's own screen package takes all
    of this off ONE uvector (env/mprog/scr.uta001), THEIGHT from val 1, TWIDTH
    from val 2, and TERM-MOVE? from <ANDB <5 ...> ,TOERS> -- val 5.  Answering
    four values left SCR reading an unwritten word to decide whether this
    terminal can erase.  It cannot: see _tty_vars for why the whole set is
    answered as a printing terminal rather than a glass tty."""
    got = _tty_call(mach, args, 5)
    if got is None:
        return False
    _interp, ch, _plain = got
    v = _tty_vars(ch)
    try:
        vert = int(getattr(ch.nth(15), "value", 0))
        horiz = int(getattr(ch.nth(13), "value", 0))
    except Exception:
        return False
    _deliver(mach, args, [vert, horiz, v["TCTYP"], v["TTYCOM"], v["TTYOPT"]])
    return True


def _its_cnsset(mach, args):
    """CNSSET -- set console parameters (ITS TTY, _calls.127).

    arg 2   vertical screen size (negative => no change)
    arg 3   horizontal screen size (negative => no change)
    arg 4   TCTYP (negative => no change)      arg 5   TTYCOM

    TTYOPT is READ here as val 5 (see CNSGET) but not written: the document to
    hand numbers the read side, and rather than guess that arg 6 is the setter
    this leaves the one route it definitely has -- TTYVAR -- as the way in.  No
    era caller in the corpus sets it, and %TOERS could not become true of a
    stream anyway.
    """
    got = _tty_call(mach, args, 0)
    if got is None:
        return False
    _interp, ch, plain = got
    v = _tty_vars(ch)
    if len(plain) > 1 and plain[1].signed(mach) >= 0:
        ch.set(15, T.Fix(plain[1].signed(mach)))
    if len(plain) > 2 and plain[2].signed(mach) >= 0:
        ch.set(13, T.Fix(plain[2].signed(mach)))
    if len(plain) > 3 and plain[3].signed(mach) >= 0:
        v["TCTYP"] = plain[3].value(mach) & W36
    if len(plain) > 4:
        v["TTYCOM"] = plain[4].value(mach) & W36
    return True


def _its_scml(mach, args):
    """SCML -- set the number of TTY command lines (ITS TTY, _calls.127).

        arg 2   number of command lines; "if zero, no echo area"

    An echo area is a region of a DISPLAY screen.  This terminal is a stream,
    and reports itself as %TNPRT, a printing terminal, so zero -- no echo
    area -- is the truth and succeeds, while a request to set one up takes
    the failure arm.  That is the same answer RCPOS gives when asked for the
    echo-area cursor, and the two would be inconsistent if this one pretended.
    """
    got = _tty_call(mach, args, 0)
    if got is None:
        return False
    _interp, _ch, plain = got
    if len(plain) < 2:
        return False
    return plain[1].signed(mach) == 0


def _its_pgwrit(mach, args):
    """PGWRIT -- cause a page to be written to disk (_calls.127).

        arg 1   (optional) a <JOB>; "if there is only one argument, it is
                arg 2", and the job defaults to the caller
        arg 2   virtual page number, "a number from 0 to 377"
        cbits   1.1 don't wait; 1.2 unlock the page

    "The disk copy of the specified page is brought up to date."  This core
    has no disk behind it -- there is no swapping and no second copy -- so the
    postcondition holds the moment it is asked for, and the honest answer is
    success without doing anything.  That is not the same as pretending: a
    caller's reason for issuing PGWRIT is to know the page is safe, and here
    it always was.  The page number is still range-checked, since 0-377 is
    documented and out of range means the caller is confused.
    """
    ctl, plain = _iot_setup(mach, args)
    if not plain:
        return False
    page = plain[-1].signed(mach)  # the LAST is always arg 2
    if len(plain) > 1 and plain[0].signed(mach) not in (_JS_SELF,):
        raise MDLError("ITS .CALL PGWRIT: %s not bridged" % _js_name(plain[0].signed(mach)))
    return 0 <= page < ITS_PAGES


def _dump_bit(ch, value=None):
    """A file's DUMP CHECK bit, which the magtape backup system used to track
    what had been written to tape.  Nothing here writes tapes, so the bit is
    per-channel state that reads back what was set; a file this engine just
    made has not been backed up, so it starts 0 -- which is the state the era
    directory listing shows as a "!" before the date."""
    if value is not None:
        ch._its_dumpbit = value & 1
    return getattr(ch, "_its_dumpbit", 0)


def _its_rdmpbt(mach, args):
    """RDMPBT -- read dump bit (_calls.127): "a word, all zero, except with
    the dump check bit for the file in bit 1.1"."""
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if not plain:
        return False
    ch = _its_channel(mach, plain[0].signed(mach) & W18)
    if ch is None or getattr(ch, "_rpath", None) is None:
        return False  # not a disk file
    _deliver(mach, args, [_dump_bit(ch)])
    return True


def _its_sdmpbt(mach, args):
    """SDMPBT -- set dump bit (_calls.127): arg 2 is "a word with the new
    value for the dump check bit in bit 1.1"."""
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if len(plain) < 2:
        return False
    ch = _its_channel(mach, plain[0].signed(mach) & W18)
    if ch is None or getattr(ch, "_rpath", None) is None:
        return False
    _dump_bit(ch, plain[1].value(mach))
    return True


def _its_login(mach, args):
    """LOGIN -- log in a job tree (_calls.127).

        arg 1   sixbit name to log in under; " " (0) and "___xxx" (-1 in the
                left half) are illegal
        arg 2   sixbit name of the "terminal" -- "not required for hard-wired
                terminals", which is what this one is
        arg 3   sixbit XUNAME, "normally the same as arg 1", used for
                accounting

    This one has a real referent: the uname and xuname are MDL's own <UNAME>
    and <XUNAME>, so logging in changes what those answer, exactly as it did
    on ITS where LOGIN replaced the initial "___nnn".
    """
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if not plain:
        return False
    w = plain[0].value(mach) & W36
    if w == 0 or (w >> 18) == W18:  # " " and "___xxx" are illegal
        return False
    uname = _sixbit(w)
    if not uname:
        return False
    xuname = _sixbit(plain[2].value(mach)) if len(plain) > 2 else uname
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return False
    interp._uname = uname  # what <UNAME> reads; SETGing the
    interp._xuname = xuname or uname  # atom would clobber the SUBR
    return True


def _demon_status(interp, name):
    st = interp.__dict__.setdefault("_its_demst", {})
    return st.setdefault(name, {"interval": 0, "pending": 0, "next": 0})


def _demon_index(interp, name):
    """A user index for a demon.  ITS numbers jobs; this engine has one job
    and a registry, so the index is the daemon's position in it -- a handle,
    the same kind of thing a channel number is, and stable while it lives."""
    names = sorted(getattr(interp, "daemons", None) or {})
    return names.index(name) + 1 if name in names else None


def _its_rddmst(mach, args):
    """RDDMST -- read demon status (_calls.127).

    arg 1   either the sixbit NAME or the USER INDEX of a demon job
    val 1   if arg 1 was the name, the user index; if the index, the name
    val 2   4.9-3.1 the interval in two-minute ticks, 2.9-1.1 the number
            of requests pending
    val 3   time until the next automatic signal
    """
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if not plain:
        return False
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return False
    w = plain[0].value(mach) & W36
    names = sorted(getattr(interp, "daemons", None) or {})
    if w >> 18:  # a SIXBIT name has a left half
        name = _sixbit(w)
        if name not in names:
            return False
        first = _demon_index(interp, name)
    else:
        idx = w & W18
        if not 1 <= idx <= len(names):
            return False
        name = names[idx - 1]
        first = _sixbit_of(name) or 0
    st = _demon_status(interp, name)
    _deliver(
        mach, args, [first, ((st["interval"] & W18) << 18) | (st["pending"] & W18), st["next"]]
    )
    return True


def _its_stdmst(mach, args):
    """STDMST -- set demon status (_calls.127).

    arg 2   if NEGATIVE, flush all requests for the demon; otherwise
            4.9-3.1 the interval in two-minute ticks between automatic
            signals, 2.9-1.1 the number of requests pending
    arg 3   time until the next automatic signal (meaningful only when
            the interval is non-zero)
    """
    plain = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if len(plain) < 2:
        return False
    interp = getattr(mach, "_interp", None)
    if interp is None:
        return False
    w = plain[0].value(mach) & W36
    names = sorted(getattr(interp, "daemons", None) or {})
    if w >> 18:
        name = _sixbit(w)
    else:
        idx = w & W18
        if not 1 <= idx <= len(names):
            return False
        name = names[idx - 1]
    if name not in names:
        return False
    st = _demon_status(interp, name)
    v = plain[1].signed(mach)
    if v < 0:  # "flush all requests"
        st["interval"] = st["pending"] = st["next"] = 0
        return True
    st["interval"] = (plain[1].value(mach) >> 18) & W18
    st["pending"] = plain[1].value(mach) & W18
    if len(plain) > 2:
        st["next"] = plain[2].value(mach) & W36
    return True


def _its_sstatu(mach, args):
    """SSTATU -- get system status variables (_calls.127).

        val 1   time until the system goes down, "-1 if the system does not
                intend to go down"                          -> -1, true here
        val 2   non-zero if the system is being debugged     -> 0, true here
        val 3   number of logged-in console-controlled job trees   -> 1
        val 4   sum of parity and nxm memory errors          -> 0, true here
        val 5   time the system has been up, in thirtieths of a second

    The first four are not placeholders: they are what this engine's answers
    genuinely are.  Val 5 is measured from when this engine started, the
    closest true reading of "the system has been up".

    Vals 6-8 are the machine's SIXBIT name (one of AI, ML, MC, MD, MX …), the
    system version number and the number of free job slots.  This is not one
    of those machines and has no job slots, so a caller asking for them gets
    the failure arm rather than an answer picked from a list.
    """
    if sum(1 for a in args if a.kind == _ITS_CRET) > 5:
        return False
    import time as _time

    up = int((_time.monotonic() - _ENGINE_UP) * 30)
    _deliver(mach, args, [(1 << 36) - 1, 0, 1, 0, up])
    return True


def _its_rqdate(mach, args):
    """RQDATE -- the current date and time as the DSK-format word.

    The dskdate PIN (pin_dskdate / PYMDL_DSKDATE) freezes this clock exactly
    as it does the DSKDATE SUBR -- same field layout (year<<27 month<<23
    day<<18 doubled-seconds), so the pinned word serves directly.  July
    1977's TELL carries its own era DSKDATE RSUBR reading the clock HERE,
    and START seeds RANDOM from it: with only the SUBR honoring the pin,
    every "pinned" run diverged while the harness reported itself pinned
    (zork-player, 2026-08-29)."""
    import time as _time

    from .subrs.builtins2 import pinned_dskdate

    interp = getattr(mach, "_interp", None)
    w = pinned_dskdate(interp) if interp is not None else None
    _deliver(mach, args, [_date_word(_time.localtime()) if w is None else w & W36])
    return True


def _its_rfdate(mach, args):
    """RFDATE -- read file creation date (_calls.127):

        arg 1   disk channel number
        val 1   the creation date of the file, packed as _date_word

    ITS has one date per file; a host filesystem has three, and the closest
    to "creation" that is portable is st_mtime -- st_ctime is inode change on
    Linux, which a mere chmod moves."""
    ch = _its_channel(mach, args[0].signed(mach) & W18)
    path = getattr(ch, "_rpath", None) if ch is not None else None
    if not path:
        return False  # not a file -> the caller's arm
    import os as _os
    import time as _time

    try:
        st = _os.stat(path)
    except OSError:
        return False
    _deliver(mach, args, [_date_word(_time.localtime(st.st_mtime))])
    return True


def _its_rfname(mach, args):
    """RFNAME -- read the name of the file a channel is open to (_calls.127):

        arg 1   <JOB> whose channel should be read (OPTIONAL; self if omitted)
        arg 2   channel number
        arg 3   optional byte pointer to store an ASCIZ filename through
        arg 4   optional maximum number of characters to store
        val 1   fullword SIXBIT name of the DEVICE open on the channel
        val 2   the first file name          val 3   the second
        val 4   the directory name           val 5   the mode it is open in

    pymdl's channel slots 3-6 hold exactly vals 2, 3, 1 and 4 -- an ITS-style
    <OPEN "READ" "FOO" "BAR" "DSK" "MYDIR"> gives them back verbatim.

    Two shapes are refused rather than approximated: the byte-pointer form
    (args 3-4), and any caller wanting val 5, which is an ITS open-mode word
    this machine has no faithful value for.  Both take the failure arm, so
    the caller finds out."""
    inputs = [a for a in args if a.kind not in (_ITS_CRET, _ITS_CERR)]
    if not inputs:
        return False
    # The job argument is optional and comes FIRST, so tell them apart by
    # shape: a job spec is negative (%JSELF) or carries %JSNUM's 400000,
    # where a channel number is a small non-negative integer.
    first = inputs[0].signed(mach)
    if first < 0 or (first & 0o400000):
        if first != _JS_SELF:
            raise MDLError("ITS .CALL RFNAME: %s not bridged" % _js_name(first))
        inputs = inputs[1:]
    if len(inputs) != 1:
        return False  # the ASCIZ byte-pointer form
    ch = _its_channel(mach, inputs[0].signed(mach) & W18)
    if ch is None:
        return False
    if sum(1 for a in args if a.kind == _ITS_CRET) > 4:
        return False  # val 5 is the open mode
    vals = []
    for slot in (5, 3, 4, 6):  # device, name1, name2, directory
        try:
            s = ch.nth(slot)
        except Exception:
            return False
        w = _sixbit_of(s.value if isinstance(s, T.String) else "")
        if w is None:
            return False
        vals.append(w)
    _deliver(mach, args, vals)
    return True


def _its_access(mach, args):
    """ACCESS -- set the file access pointer (_calls.127):

        arg 1   channel number
        arg 2   new access pointer, the number of BYTES from the beginning of
                the file of the next byte to be processed.  "Note that in
                block mode, even ASCII block mode, a byte is always a full
                word" -- which is the distinction pymdl's own ACCESS SUBR
                already draws for an era binary channel.

    Its documented error 14 is BAD CHANNEL NUMBER, so an unknown channel
    fails rather than silently doing nothing."""
    if len(args) < 2:
        return False
    ch = _its_channel(mach, args[0].signed(mach) & W18)
    if ch is None:
        return False
    from .subrs.builtins2 import s_access

    s_access(getattr(mach, "_interp", None), [ch, T.Fix(args[1].signed(mach))])
    return True


_ITS_CALLS = {
    "RQDATE": _its_rqdate,
    "CORBLK": _its_corblk,
    "FILLEN": _its_fillen,
    "RFDATE": _its_rfdate,
    "ACCESS": _its_access,
    "RFNAME": _its_rfname,
    "IOT": _its_iot,
    "SIOT": _its_siot,
    "CLOSE": _its_close,
    "DEMSIG": _its_demsig,
    "RCPOS": _its_rcpos,
    "OPEN": _its_open,
    "TTYGET": _its_ttyget,
    "TTYSET": _its_ttyset,
    "CNSGET": _its_cnsget,
    "CNSSET": _its_cnsset,
    "SCML": _its_scml,
    "PGWRIT": _its_pgwrit,
    "RDMPBT": _its_rdmpbt,
    "SDMPBT": _its_sdmpbt,
    "LOGIN": _its_login,
    "RDDMST": _its_rddmst,
    "STDMST": _its_stdmst,
    "SSTATU": _its_sstatu,
}


def _its_call(mach, block):
    """The ITS .CALL (the OP package's *CALL, opcode 043).

    Block layout: word 0 the header, word 1 the SIXBIT function name, then
    argument words -- see _CallArg for how one resolves.  ITS SKIPS the
    following instruction on success, which is why every call site has its
    failure path immediately after (timrts.42's SYSCAL RQDATE,[CRET A] / JSR
    SYSLOS, and MPROG;CORBLK's *CALL CORE / JRST FAIL).

    Two calls are bridged, RQDATE and CORBLK.  `tools/callscan.py`
    reads the other 23 names the corpus uses out of the binaries themselves;
    each of those still stops with the call NAMED, which is the point -- an
    invented answer would be worse than a stop that says what is missing."""
    name = _sixbit(mach.rd(block + 1))
    fn = _ITS_CALLS.get(name)
    if fn is None:
        raise MDLError("ITS .CALL %s: no OS bridge for this call yet" % name)
    if fn(mach, _call_args(mach, block)):
        mach.pc = (mach.pc + 1) & W18  # ITS skips on success
    return
