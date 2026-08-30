"""System / interrupt / scoping SUBRs.

The interrupt subsystem (HANDLER/EVENT/ON/OFF/DISMISS/INT-LEVEL) and lexical
blocking (BLOCK/ENDBLOCK) are stubbed enough to let the world files load and run;
faithful interrupt semantics and a real search-path are later work.
"""

from __future__ import annotations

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
from .. import types as T
from ..env import MDLError
from .oblist import Oblist, get_oblist
from .registry import subr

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
    if not (
        isinstance(path, Oblist) or any(isinstance(o, Oblist) for o in getattr(path, "items", []))
    ):
        e = MDLError("FIRST-ARG-WRONG-TYPE", T.Atom("BLOCK"))
        e._era_args = [T.Atom("FIRST-ARG-WRONG-TYPE", "ERRORS"), T.Atom("BLOCK")]
        raise e
    if isinstance(path, Oblist):
        # <BLOCK <ROOT>> -- .OBLIST may be a single OBLIST (15.5, "reasonable
        # but not standard"); npck.mud pre-interns its entry names this way
        val = path
    else:
        obs = [o for o in getattr(path, "items", []) if isinstance(o, Oblist)]
        val = path if obs else T.List([get_oblist(interp, "INITIAL"), get_oblist(interp, "ROOT")])
    interp.bind("OBLIST", val)  # rebind .OBLIST (pushed; ENDBLOCK pops)
    # ENDBLOCK must be able to tell "pop the BLOCK I pushed" from "there was no
    # BLOCK": the era answers UNMATCHED to the second, and .OBLIST alone cannot
    # distinguish them (it is bound at top level either way).
    interp._block_depth = getattr(interp, "_block_depth", 0) + 1
    return val


@subr("ENDBLOCK")
def s_endblock(interp, args):
    """<ENDBLOCK> -- restore the OBLIST path bound by the matching <BLOCK> and
    return the resultant (now-current) .OBLIST (15.6)."""
    if args:  # the 55 takes none
        e = MDLError("TOO-MANY-ARGUMENTS-SUPPLIED", T.Atom("ENDBLOCK"))
        e._era_args = [T.Atom("TOO-MANY-ARGUMENTS-SUPPLIED", "ERRORS"), T.Atom("ENDBLOCK")]
        raise e
    if getattr(interp, "_block_depth", 0) <= 0:
        # MDL 55: a bare <ENDBLOCK> is `UNMATCHED ENDBLOCK`.  pymdl unbound
        # .OBLIST anyway and answered #FALSE (), so a file with one ENDBLOCK
        # too many silently popped the caller's oblist path instead of stopping.
        e = MDLError("UNMATCHED", T.Atom("ENDBLOCK"))
        e._era_args = [T.Atom("UNMATCHED", "ERRORS"), T.Atom("ENDBLOCK")]
        raise e
    interp._block_depth -= 1
    interp.unbind("OBLIST")
    try:
        return interp.lval("OBLIST")
    except Exception:
        return T.False_()


# --- misc system -----------------------------------------------------------


@subr("XUNAME")
def s_xuname(interp, args):
    """<XUNAME> -> the job's ACCOUNTING name (ch23.2).  On ITS it is normally
    the same as the uname and is set alongside it by LOGIN, so it follows
    _xuname when a login set one, else the uname, else the default."""
    if getattr(interp, "os_name", "ITS") != "ITS":
        # ch23.2: "identical to <UNAME> in the Tenex and Tops-20 versions"
        return T.String(interp._uname)
    return T.String(getattr(interp, "_xuname", None) or interp._uname)


# ITS radix-40 ("squoze") character codes: space 0-9 A-Z . $ %  -- the order
# MUDSAV;SQUOZE TAB55 decodes with (its symbol words name FINIS/MPOPJ/$TLOSE/
# NUMPRI with this charset and no other)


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
    return T.String(interp._uname)


@subr("JNAME")
def s_jname(interp, args):
    """<JNAME> -> the process's job name (ch23.2); pymdl's IPC identity name2."""
    # 23.2: a job name is SIXBIT -- <ASCII *40*>..<ASCII *137*>, no lowercase
    return T.String(interp._jname.upper())


@subr("XJNAME")
def s_xjname(interp, args):
    """<XJNAME> -> intended job name; == <JNAME> off ITS (ch23.2)."""
    return T.String(interp._jname.upper())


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
        if getattr(interp, "demsig_strict", False):  # dev: catch un-wired daemons
            raise MDLError(
                "DEMSIG: no daemon registered (interp.daemons)", args[0] if args else T.False_()
            )
        return T.False_()
    if T.is_applicable(cb):  # an MDL applicable registered as a daemon
        from .. import eval as _ev

        _ev.apply_evaluated(interp, cb, [])
    elif callable(cb):  # a Python callback
        cb(interp, name)
    return T.Atom("T")


# --- ch22 storage management ------------------------------------------------
# pymdl's storage manager IS Python's collector, so these SUBRs act on it for
# real.  The storage unit is a Python heap object/block, not a PDP-10 word.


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
_RAND_DEFAULT = (0o267762113337, 0o155256071112)  # RHI, RLOW (arith.mbd092:848-849)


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
    if args and isinstance(args[0], T.Fix):  # seed1 -> RHI
        st[0] = args[0].value & _RAND_MASK
        if len(args) > 1 and isinstance(args[1], T.Fix):  # seed2 -> RLOW
            st[1] = args[1].value & _RAND_MASK
    a, b = st[0], st[1]
    st[1] = a  # RLOW := old RHI
    b_shifted = ((b >> 1) | ((a & 1) << 35)) & _RAND_MASK  # LSHC (RHI,RLOW) >> 1, low word
    out = (b_shifted ^ a) & _RAND_MASK  # XOR old RHI -> output = new RHI
    st[0] = out
    return T.Fix(out - (1 << 36) if out & (1 << 35) else out)  # sign-extend to a FIX


@subr("NETSTATE")
def s_netstate(interp, args):
    """<NETSTATE channel> -> [state close-code bits-available] (ch11.10.1).
    state: 1 connected, 2 listening, 0 closed; bits = available input * 8."""
    import select
    import socket as _s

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


@subr("TIME")
def s_time(interp, args):
    """<TIME ...> — elapsed execution (CPU) time in seconds, as a FLOAT (ch23).
    Arguments are evaluated by the caller but ignored."""
    import time

    return T.Float(time.process_time())
