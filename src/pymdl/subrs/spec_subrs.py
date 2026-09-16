"""General-purpose SUBRs from the MDL manual (Appendix 2) that the games
don't use but that round out the language: predicates (STRUCTURED?/BOUND?/GBOUND?/
LEGAL?/MANIFEST?), structure ops (CONS/SORT/SUBSTRUC kin), word ops (ROT),
string compare (STRCOMP), type/offset helpers (TYPEPRIM/OFFSET), and the
binding mutators (UNASSIGN/MANIFEST/UNMANIFEST).

Semantics follow docs/mdl/appendix-2-predefined-subroutines.md.
"""

from __future__ import annotations

import functools

from .. import eval as _ev
from .. import types as T
from ..env import MDLError, _lkey
from ..printer import unparse
from .registry import subr

TRUE = T.Atom("T")


def _bool(b):
    return TRUE if b else T.False_()


def _atom(args, who):
    a = args[0]
    if not isinstance(a, T.Atom):
        raise MDLError(f"{who} needs an ATOM", a)
    return a


# --- predicates ------------------------------------------------------------


@subr("STRUCTURED?")
def s_structuredp(interp, args):
    return _bool(isinstance(args[0], (T._Seq, T.String)))


def _frame_act(obj):
    """The Activation a FRAME/ACTIVATION argument refers to, else None."""
    return getattr(obj, "_frame", None) or getattr(obj, "_activation", None)


def _binding_index_at(interp, name, frame_act):
    """Index in lvals[name] of the binding visible AT ``frame_act`` (ch16): the
    most recent binding made by that frame or one of its callers (its _below
    chain); a frame-less binding (None, e.g. a global SET) is always visible.
    Returns None if the atom has no binding visible there."""
    stk = interp.lvals.get(name)
    if not stk:
        return None
    if frame_act is None:
        return len(stk) - 1
    visible = set()
    a = frame_act
    while a is not None:
        visible.add(id(a))
        a = getattr(a, "_below", None)
    fr = interp.lval_frames.get(name, [])
    for i in range(len(stk) - 1, -1, -1):
        f = fr[i] if i < len(fr) else None
        if f is None or id(f) in visible:
            return i
    return None


@subr("BOUND?")
def s_boundp(interp, args):
    a = _atom(args, "BOUND?")
    # 9.7.1: <BOUND? atom env> -- bound as of that ENVIRONMENT
    if len(args) > 1 and getattr(args[1], "_env_threshold", None) is not None:
        return _bool(
            interp.bound_in_env(
                a.name, args[1]._env_threshold, owner=getattr(args[1], "_env_process", None)
            )
        )
    # <BOUND? atom frame>: is the atom bound as seen from that FRAME (ch16/FRLVAL)
    if len(args) > 1 and _frame_act(args[1]) is not None:
        return _bool(_binding_index_at(interp, a.name, _frame_act(args[1])) is not None)
    if len(args) > 1:
        # as with ASSIGNED?: an ENVIRONMENT (or something standing for one) or
        # nothing.  MDL 55 (2026-08-17): <BOUND? X 0> is SECOND-ARG-WRONG-TYPE
        # BOUND?, where pymdl ignored the argument and answered.
        t, _ow = _ev._env_ref(interp, args[1])
        if t is None:
            raise _named_err("SECOND-ARG-WRONG-TYPE", "BOUND?")
        return _bool(interp.bound_in_env(a.name, t))
    # 9.1: BOUND? is T if the atom has a binding frame (via an argument LIST or a
    # top-level SET) -- even if that binding is unassigned.  This is weaker than
    # ASSIGNED?, which also requires a value.
    if getattr(interp, "_rmon_lval", False):  # ch21.8.9: BOUND? is a read reference
        from .interrupts import monitor_lval

        monitor_lval(interp, a.name, "BOUND?")
    return _bool(bool(interp.lvals.get(_lkey(a))))


@subr("GBOUND?")
def s_gboundp(interp, args):
    # ch9.1's global counterpart: BOUND asks whether the value CELL exists,
    # which <GDECL> makes without assigning it -- so this is not gassigned.
    a = _atom(args, "GBOUND?")
    return _bool(interp.gbound(a.name, a.oblist))


@subr("LEGAL?")
def s_legalp(interp, args):
    # stack objects go "illegal" when their frame dies: a TAG (or an ACTIVATION)
    # into a PROG/REPEAT/FUNCTION that has returned (ch10.4).  Other pymdl values
    # never do (Python keeps them alive), so they are always legal.
    o = args[0] if args else None
    if isinstance(o, T.Locative):  # LOCD/LOCx: dead frame or gone slot
        return T.False_() if o.illegal() else TRUE
    act = getattr(o, "activation", None) or getattr(o, "_activation", None)
    if act is not None and getattr(act, "dead", False):
        return T.False_()
    return TRUE


# --- binding mutators ------------------------------------------------------


@subr("UNASSIGN")
def s_unassign(interp, args):
    a = _atom(args, "UNASSIGN")
    if len(args) > 1:
        # as with SET/LVAL/VALUE/LLOC: an ENVIRONMENT or nothing.  MDL 55
        # (2026-08-17): <PROG ((ZD 1)) <UNASSIGN ZD 0>> is
        # SECOND-ARG-WRONG-TYPE UNASSIGN, where pymdl ignored it.
        from .control import _env_ok

        if not _env_ok(args[1]):
            raise _named_err("SECOND-ARG-WRONG-TYPE", "UNASSIGN")
    if len(args) > 1 and getattr(args[1], "_env_threshold", None) is not None:
        interp.unbind_in_env(
            a.name,
            args[1]._env_threshold,  # 9.7.1: in that env
            owner=getattr(args[1], "_env_process", None),
        )
        return a
    stk = interp.lvals.get(_lkey(a))
    if stk:
        # era UNASSIGN (eval.mcr111:2356 UNASIT: MOVSI A,TUNBOU / MOVEM
        # A,(B)) writes the UNBOUND sentinel INTO the binding cell -- the
        # binding survives, back in the bound-but-unassigned state a bare
        # parameter starts in (BOUND? stays true; a later SET refills the
        # same cell).  Popping the binding was pymdl-only behaviour.
        from ..env import UNASSIGNED

        stk[-1] = UNASSIGNED
    return a


@subr("MANIFEST")
def s_manifest(interp, args):
    """Declare globals constant; we record the set so MANIFEST? can answer.
    Variadic over ATOMs, and anything else is rejected rather than skipped --
    MDL 55 (2026-08-17): <MANIFEST X 0> is ARG-WRONG-TYPE MANIFEST, where
    pymdl silently ignored the 0 and answered T."""
    m = interp.__dict__.setdefault("_manifest", set())
    for a in args:
        if not isinstance(a, T.Atom):
            raise _named_err("ARG-WRONG-TYPE", "MANIFEST")
        m.add((a.name, a.oblist))
    return TRUE


@subr("UNMANIFEST")
def s_unmanifest(interp, args):
    m = interp.__dict__.setdefault("_manifest", set())
    for a in args:
        if not isinstance(a, T.Atom):
            raise _named_err("ARG-WRONG-TYPE", "UNMANIFEST")
        m.discard((a.name, a.oblist))
    return TRUE


@subr("MANIFEST?")
def s_manifestp(interp, args):
    a = _atom(args, "MANIFEST?")
    m = getattr(interp, "_manifest", ())
    return _bool((a.name, a.oblist) in m)


# --- structure ops ---------------------------------------------------------


@subr("CONS")
def s_cons(interp, args):
    new, lst = args[0], args[1]
    if not (isinstance(lst, T._Seq) and lst.primtype == "LIST"):
        raise MDLError("CONS needs a LIST as its second argument", lst)
    # a real cons: one new cell whose cdr IS the old list -- the result
    # SHARES its rest with the argument (era list structure; O(1))
    node = T.List([new])
    node.putrest(lst)
    return node


# Canonical SORTX error names (muddle/sort.3), interned in the ERRORS oblist.
_E_SORT_WRONGTYPE = "UNIFORM-VECTORS-TYPE-DIFFERS"  # arg not a sortable structure
_E_SORT_LENDIFFER = "VECTOR-LENGTHS-DIFFER"
_E_SORT_KEYWRONG = "KEYS-WRONG-TYPE"
_E_SORT_KEYTYPES = "KEY-TYPES-DIFFER"
_E_SORT_KEYOFF = "KEY-OFFSET-OUTSIDE-RECORD"
_E_SORT_NONINT = "NON-INTEGER-NO.-OF-RECORDS"


def _sort_key(o):
    """Default ordering for SORT/STRCOMP-free comparison: numbers, then
    characters, then strings, then atoms by print-name."""
    if isinstance(o, (T.Fix, T.Float)):
        return (0, o.value)
    if isinstance(o, T.Character):
        return (0, ord(o.ch))
    if isinstance(o, T.String):
        return (1, o.value)
    if isinstance(o, T.Atom):
        return (2, o.name)
    return (3, id(o))


@subr("SORTX")  # the SUBR SORT calls the RSUBR SORTX (7.6.3.2); same behavior here
@subr("SORT")
def s_sort(interp, args):
    """<SORT PRED KEY-STRUC [REC-LEN [KEY-OFFSET [OTHER-STRUC OTHER-LEN ...]]]>

    Sorts KEY-STRUC ascending in place and returns it.  Records are REC-LEN
    elements wide, compared at KEY-OFFSET.  PRED FALSE = default ordering; else
    PRED is a "greater-than" predicate applied to two keys.  Extra
    (struc, rec-len) pairs are rearranged by the same permutation.
    """
    # Argument layout follows the authentic SORTX (muddle/sort.3): each numeric
    # field is read by NXFIX -- consumed only if the next arg is actually a FIX,
    # else its default is used.  So REC-LEN (default 1), KEY-OFFSET (default 0),
    # and every additional structure's REC-LEN (default 1) are independently
    # optional and interleaved with the structures -- a trailing structure may
    # omit its length (manual 7.6.3.2 example: <SORT <> ![..!] 1 0 .V>).
    pred = args[0]
    i = 1
    key = args[i]
    i += 1
    reclen = 1
    if i < len(args) and isinstance(args[i], T.Fix):
        reclen = args[i].value
        i += 1
    keyoff = 0
    if i < len(args) and isinstance(args[i], T.Fix):
        keyoff = args[i].value
        i += 1
    others = []
    while i < len(args):
        struc = args[i]
        i += 1
        rl = 1
        if i < len(args) and isinstance(args[i], T.Fix):
            rl = args[i].value
            i += 1
        others.append((struc, rl))
    # --- validation, faithful to the SLOSE* checks of authentic SORTX ---------
    # PRED must be TYPE FALSE (default radix sort) or applicable (shell sort).
    pred_false = isinstance(pred, T.False_)
    if not pred_false and not T.is_applicable(pred):
        # MDL 55 answers "*ERROR* ARG-WRONG-TYPE SORTX" here -- the name is
        # ARG-WRONG-TYPE, not FIRST-ARG-WRONG-TYPE, and the blame falls on
        # SORTX (the authentic routine SORT is a front for) rather than on
        # SORT (mdl55_errors, 2026-08-29).
        _e = MDLError("ARG-WRONG-TYPE", T.Atom("SORTX"))
        _e._era_args = [T.Atom("ARG-WRONG-TYPE", "ERRORS"), T.Atom("SORTX")]
        raise _e
    if reclen < 1:
        raise MDLError(_E_SORT_NONINT, T.Fix(reclen))
    # KEY-OFFSET must lie within a record (0 <= off < REC-LEN).
    if keyoff < 0 or keyoff >= reclen:
        raise MDLError(_E_SORT_KEYOFF, T.Fix(keyoff))

    # Every structure must be PRIMTYPE VECTOR/UVECTOR/TUPLE (TUPLE is a VECTOR);
    # LISTs and non-structures are rejected, as in the WTYP path.
    def _check_struc(s):
        if not (isinstance(s, T._Seq) and s.primtype in ("VECTOR", "UVECTOR")):
            raise MDLError(_E_SORT_WRONGTYPE, s)

    _check_struc(key)
    for struc, _rl in others:
        _check_struc(struc)

    items = list(key.items)
    if len(items) % reclen:  # length not a whole # of records
        raise MDLError(_E_SORT_NONINT, key)
    nrec = len(items) // reclen
    # All structures must hold the same number of records (rearranged in parallel).
    for struc, rl in others:
        if rl < 1:
            raise MDLError(_E_SORT_NONINT, T.Fix(rl))
        if len(struc.items) % rl:
            raise MDLError(_E_SORT_NONINT, struc)
        if len(struc.items) // rl != nrec:
            raise MDLError(_E_SORT_LENDIFFER, struc)
    recs = list(range(nrec))

    def keyval(r):
        return items[r * reclen + keyoff]

    # With a FALSE pred, the radix sort needs keys all of one TYPE, of PRIMTYPE
    # WORD, ATOM or STRING (a user pred may compare any keys, so skip the check).
    if pred_false and nrec:
        t0 = keyval(0).type_name
        for r in range(nrec):
            k = keyval(r)
            if k.primtype not in ("WORD", "ATOM", "STRING"):
                raise MDLError(_E_SORT_KEYWRONG, k)
            if k.type_name != t0:
                raise MDLError(_E_SORT_KEYTYPES, k)

    use_pred = not pred_false

    def greater(a, b):
        if use_pred:
            res = _ev.apply_evaluated(interp, pred, [a, b])
            return not isinstance(res, T.False_)
        return _sort_key(a) > _sort_key(b)

    def cmp(ra, rb):
        a, b = keyval(ra), keyval(rb)
        if greater(a, b):
            return 1
        if greater(b, a):
            return -1
        return 0

    recs.sort(key=functools.cmp_to_key(cmp))

    def reorder(struc, rl):
        src = list(struc.items)
        out = []
        for r in recs:
            out.extend(src[r * rl : (r + 1) * rl])
        # tail (elements beyond whole records) stays put
        out.extend(src[nrec * rl :])
        for idx, v in enumerate(out, start=1):
            struc.set(idx, v)

    reorder(key, reclen)
    for struc, rl in others:  # all validated as sortable structures above
        reorder(struc, rl)
    return key


# --- word ops --------------------------------------------------------------

_W = 36
_WMASK = (1 << _W) - 1


@subr("ROT")
def s_rot(interp, args):
    """<ROT from amount> (ch18.6): rotate the 36 bits of FROM left by AMOUNT
    (negative = right); returns a new WORD.  FROM is any PRIMTYPE WORD.  The
    rotation count is the low 8 bits of the amount, signed -- "(mod 256, says
    the hardware)"."""
    from .builtins2 import make_word, word_val

    if getattr(args[0], "primtype", None) != "WORD":
        # the 55: FIRST-ARG-WRONG-TYPE ROT (2026-08-16), as for LSH
        e = MDLError("FIRST-ARG-WRONG-TYPE", T.Atom("ROT"))
        e._era_args = [T.Atom("FIRST-ARG-WRONG-TYPE", "ERRORS"), T.Atom("ROT")]
        raise e
    word = word_val(args[0])
    amt = (((args[1].value & 0o377) ^ 0o200) - 0o200) % _W
    rotated = ((word << amt) | (word >> (_W - amt))) & _WMASK if amt else word
    return make_word(rotated)


# --- strings ---------------------------------------------------------------


def _text(o):
    if isinstance(o, T.String):
        return o.value
    if isinstance(o, T.Atom):
        return o.name
    raise MDLError("STRCOMP needs STRING or ATOM arguments", o)


@subr("STRCOMP")
def s_strcomp(interp, args):
    a, b = _text(args[0]), _text(args[1])
    return T.Fix(0 if a == b else (1 if a > b else -1))


# --- type / offset helpers -------------------------------------------------

# TYPE -> PRIMTYPE for every predefined TYPE (appendix-3), matching the PRIMTYPE
# of an actual pymdl object of that TYPE, so TYPEPRIM(T) == <PRIMTYPE obj>.  OFFSET,
# TUPLE and the locatives are their own PRIMTYPEs per appendix-3; TUPLE shares
# VECTOR storage internally, so PRIMTYPE/TYPEPRIM/DECL key off its TYPE name
# (see s_primtype and decl._obj_pt) to report TUPLE.
_BUILTIN_PRIMTYPE = {
    "FIX": "WORD",
    "FLOAT": "WORD",
    "CHARACTER": "WORD",
    "OFFSET": "OFFSET",
    "SUBR": "WORD",
    "FSUBR": "WORD",
    "WORD": "WORD",
    "BITS": "WORD",
    "TIME": "WORD",
    "TYPE-C": "WORD",
    "TYPE-W": "WORD",
    "PCODE": "WORD",
    "PRIMTYPE-C": "WORD",
    "ILLEGAL": "WORD",
    "LOSE": "WORD",
    "PYCODE": "WORD",  # a pycomp code slot -- the third code flavour
    "UNBOUND": "WORD",
    "LIST": "LIST",
    "FORM": "LIST",
    "FUNCTION": "LIST",
    "MACRO": "LIST",
    "SEGMENT": "LIST",
    "FALSE": "LIST",
    "CLOSURE": "LIST",
    "DECL": "LIST",
    "SPLICE": "LIST",
    "VECTOR": "VECTOR",
    "TUPLE": "TUPLE",
    "CHANNEL": "VECTOR",
    "IHEADER": "VECTOR",
    "HANDLER": "VECTOR",
    "RSUBR": "VECTOR",
    "RSUBR-ENTRY": "VECTOR",
    "TAG": "VECTOR",
    "QUICK-RSUBR": "VECTOR",
    "QUICK-ENTRY": "VECTOR",
    "UVECTOR": "UVECTOR",
    "OBLIST": "UVECTOR",
    "CODE": "UVECTOR",
    "STRING": "STRING",
    "BYTES": "BYTES",
    "ATOM": "ATOM",
    "LINK": "ATOM",
    "DISMISS": "ATOM",
    "FRAME": "FRAME",
    "ACTIVATION": "FRAME",
    "ENVIRONMENT": "FRAME",
    "READA": "FRAME",
    "ASOC": "ASOC",
    "PROCESS": "PROCESS",
    "STORAGE": "STORAGE",
    "TEMPLATE": "TEMPLATE",
    # PICTURE is a release-55 built-in neither manual documents, but <ALLTYPES>
    # lists it and the 55 answers <TYPEPRIM PICTURE> = STORAGE (2026-08-16)
    "PICTURE": "STORAGE",
    "INTERNAL": "INTERNAL-TYPE",
    "LOCD": "LOCD",
    "LOCL": "LOCL",
    "LOCV": "LOCV",
    "LOCU": "LOCU",
    "LOCS": "LOCS",
    "LOCA": "LOCA",
    "LOCB": "LOCB",
    "LOCAS": "LOCAS",
    "LOCT": "LOCT",
    "LOCR": "LOCR",
}


def builtin_primtype(interp, name):
    """The PRIMTYPE of a builtin TYPE name, or None.

    A later dialect may re-primtype the builtins wholesale -- MIM gives FIX and
    friends PRIMTYPE FIX rather than WORD, and TUPLE PRIMTYPE VECTOR rather
    than its own (mim.txt:49, :58) -- so the table is consulted through here.
    mim/dialect.py sets the override on the interpreters it is installed on;
    every other interpreter has no such attribute and reads the table plain.
    """
    over = getattr(interp, "_mim_primtypes", None)
    if over is not None and name in over:
        return over[name]
    return _BUILTIN_PRIMTYPE.get(name)


@subr("TYPEPRIM")
def s_typeprim(interp, args):
    a = args[0]
    if not isinstance(a, T.Atom):
        # the 55: NON-ATOMIC-ARGUMENT, and it names the OBJECT as well as the
        # SUBR -- <TYPEPRIM 5> banners "NON-ATOMIC-ARGUMENT / 5 / TYPEPRIM"
        e = MDLError("NON-ATOMIC-ARGUMENT", a)
        e._era_args = [T.Atom("NON-ATOMIC-ARGUMENT", "ERRORS"), a, T.Atom("TYPEPRIM")]
        raise e
    name = a.name
    if name in _BUILTIN_PRIMTYPE:
        return T.Atom(builtin_primtype(interp, name))
    if name in interp.newtypes:
        pt = interp.newtypes[name]
        # newtype primtype may itself be a user type; resolve one level
        return T.Atom(_BUILTIN_PRIMTYPE.get(pt, pt))
    raise MDLError("TYPEPRIM: unknown type", a)


# --- transcendental math (ch3; all return FLOAT) ---------------------------


# --- ch19 compiled-subroutine analogs --------------------------------------
# pymdl has no PDP-10 machine code, so an RSUBR's "code vector" slot holds an
# applicable host/interpreted routine instead.  These constructors complete the
# TYPE family (so TYPE?/APPLICABLE?/introspection and the manual examples work);
# the pure/impure, CODE/PCODE, linking, and BINARY/NBIN/FBIN/fixup machinery has
# no analog -- our host SUBRs already ARE the compiled form.


@subr("GC-MON")
def s_gc_mon(interp, args):
    """<GC-MON pred> (ch22.8) -- toggle printing monitor lines when a garbage
    collection starts/finishes; returns the previous state (release 55's own
    SUBR name and return; the manual's GC-MOND spelling is aliased).

    Two collectors, both real: an AUTOMATIC collection (the runtime's own
    collector, reached through its callbacks) IS a mark-sweep -- nothing is
    ever copied -- so it prints the era mark-sweep lines (amsgc.mbtb98):
    ``MSGIN FREE STORAGE- `` / ``MSGOUT``, the pressure cause from the
    era's own table (the caller field is omitted: the allocating SUBR is
    not identifiable here).  An explicit <GC> is the manual's "copying"
    collection and prints GIN/GOUT from s_gc itself -- the callback stands
    down while one runs."""
    import gc as _pygc
    import time as _time

    prev = getattr(interp, "_gc_mon", T.False_())
    if not args:
        return prev
    interp._gc_mon = args[0]
    cb = interp._gc_mon_cb
    if not T.is_false(args[0]) and cb is None:

        def _cb(phase, info):
            out = getattr(interp, "out", None)
            if out is None or interp._gc_explicit:
                return
            if phase == "start":
                interp._gc_t0 = _time.monotonic()
                out.write("MSGIN FREE STORAGE- \n")
            else:
                # no start phase recorded -> nothing elapsed
                dt = 0.0 if interp._gc_t0 is None else _time.monotonic() - interp._gc_t0
                out.write("MSGOUT %.3f\n" % dt)

        interp._gc_mon_cb = _cb
        _pygc.callbacks.append(_cb)
    elif T.is_false(args[0]) and cb is not None:
        try:
            _pygc.callbacks.remove(cb)
        except ValueError:
            pass
        interp._gc_mon_cb = None
    return prev


from .registry import REGISTRY as _REG  # GC-MOND is the manual's (ch22.8) spelling

_REG["GC-MOND"] = _REG["GC-MON"]


@subr("FLOAD")
def s_fload(interp, args):
    """<FLOAD name1 name2 dev snm> — READ and EVAL every object in the named file,
    like LOAD on a freshly OPENed read channel (ch11.7.2); returns "DONE".

    When no file root is configured (interp._file_root unset), or the file isn't
    found, this is a no-op that reports success -- the per-version loaders
    (versions.py / py/load.py) drive file loading themselves and override FLOAD,
    so in-source <FLOAD "PRIM NBIN"> etc. don't need it."""
    if getattr(interp, "_file_root", None) is None:
        return T.String("DONE")
    import os

    from ..reader import _SKIP, Reader
    from .channels import _candidate_paths

    paths = _candidate_paths(interp, args)
    path = next((p for p in paths if os.path.isfile(p)), None)
    if path is None:
        # ch11.7.2: "If the OPEN fails, an error occurs" -- and tool loaders
        # rely on the failure to supply their FLOAD shims.
        #
        # The era names it FILE-SYSTEM-ERROR and hands on the OPEN's own
        # failure value, then the SUBR (MDL 55, measured 2026-08-30):
        #   *ERROR* FILE-SYSTEM-ERROR
        #   #FALSE ("UNKNOWN PROBLEM IN I/O" "DSK:MUDSYS;NOSUCHFILEHERE >" 1048576)
        #   FLOAD
        # pymdl said FILE-NOT-FOUND, which is a real era name but belongs to
        # RESTORE (<RESTORE "NOSUCH"> is `FILE-NOT-FOUND RESTORE` on the 55),
        # so the two file errors were reported under each other's names.
        # KNOWN: our FALSE carries OPEN's reason string, "FILE NOT FOUND",
        # where the era says "UNKNOWN PROBLEM IN I/O" -- the same divergence
        # <OPEN "READ" "NOSUCH"> has, tracked with OPEN rather than forked here.
        from .channels import _open_fail

        e = MDLError("FILE-SYSTEM-ERROR", _open_fail(list(args), interp=interp), T.Atom("FLOAD"))
        e._era_args = [
            T.Atom("FILE-SYSTEM-ERROR", "ERRORS"),
            _open_fail(list(args), interp=interp),
            T.Atom("FLOAD"),
        ]
        raise e
    raw = open(path, "rb").read()
    data = raw.decode("latin-1")
    nbin_words = None
    # era binary: the .nbin extension, or ANY file leading with an
    # itstar-evacuated word marker (0o360-0o377) -- the era's binaries
    # under other names (MUDBUG;DFL CRUFT) are the same NBIN mechanism
    if path.lower().endswith(".nbin") or (raw and raw[0] >= 0o360):
        from .. import its36

        try:
            nbin_words = its36.decode(raw)
            data = "".join(its36.ascii_word(w) for w in nbin_words)
        except Exception:
            nbin_words = None
    r = Reader(data, interp)
    r._nbin_words = nbin_words
    # 11.7.2: FLOAD reads through a CHANNEL open on the file, bound as
    # .INCHAN while it loads -- so the file's own <PUT .INCHAN 18 8> makes
    # its later FIXes octal (the 55), and .INCHAN answers a CHANNEL there
    from .channels import _channel, _set_channel_names
    from .io import chan_radix

    ch = _channel()
    ch.set(1, T.Fix(1))
    ch.set(2, T.String("READ"))
    ch._filedata = data
    ch._filepos = 0
    ch._rpath = path
    try:
        _set_channel_names(interp, ch, list(args), path)
    except Exception:
        pass
    # INCHAN is the file WHILE A FORM IS READ and the caller's channel WHILE
    # IT IS EVALUATED.  MDL 55, measured 2026-09-10: a loaded file's <SETG CH
    # .INCHAN> answers the TERMINAL channel (mode "READ", name INPUT, ==? the
    # top-level .INCHAN), and its <NEXTCHR> hands back the ESC that activated
    # the FLOAD command -- DOCTOR relies on both: its start-up line runs
    # inside the FLOAD, its first <READCHR> is "FLUSH ALTMODE", and its
    # conversation reads the terminal.  Yet the era's OP file switches its
    # own radix with <PUT!- %.INCHAN!- 18 8> (muddle/op.ubd046:494): the %
    # evaluates .INCHAN at READ time, when the reader's channel IS the file.
    # So the binding lives around r.read() alone.  Bound around the
    # evaluation too, DOCTOR's READCHR read the file and died END-OF-FILE.
    while True:
        try:
            r._skip_ws()
        except Exception:
            break
        if r.i >= len(data):
            break
        r.radix = chan_radix(ch)
        inbid = interp.bind("INCHAN", ch)
        try:
            obj = r.read()
        except Exception as exc:
            # a file may end in control junk (^C^L tails); real content
            # after a read error means the load would silently TRUNCATE --
            # comcod's MAKE:TAG, cargen's 1?-GEN and timfcn's DAYS were all
            # lost this way, each costing a debugging round.  Fail loudly.
            rest = data[r.i :]
            if rest.strip("\x00\x01\x02\x03\x0c\r\n\t \x7f\x1a"):
                raise MDLError(
                    "READ-ERROR-IN-FLOAD %s at %d: %s"
                    % (os.path.basename(path), r.i, str(exc)[:80])
                )
            break
        finally:
            interp.unbind("INCHAN", inbid)
        ch._filepos = r.i
        if obj is _SKIP:
            # a top-level %%form was evaluated by READ and contributes
            # nothing (ch17.1.1); 1972's editor.8 opens with
            # %%<BLOCK (<ROOT>)> and eval'ing the sentinel was an
            # AttributeError, not an MDL answer
            continue
        _ev.evaluate(interp, obj)
    from .embed import load_sidecar  # autodetect a <path>.py sidecar

    load_sidecar(interp, path)
    return T.String("DONE")


@subr("PRINTTYPE")
def s_printtype(interp, args):
    """<PRINTTYPE type [how]> (ch6.4.4): declare how a TYPE PRINTs -- as
    another TYPE of the same TYPEPRIM (``<PRINTTYPE TIME FIX>``: 5000, the
    built-in printer for FIX, not FIX's own PRINTTYPE), or by an applicable
    that PRINCs the object.  The SUBR PRINT means "no special treatment".
    With only ``type``: the registration; a built-in TYPE, or a NEWTYPE of
    PRIMTYPE WORD, answers itself (the 55: FIX -> FIX, TIME -> TIME, a
    fresh GRITCH -> #FALSE)."""
    from .builtins2 import _register_how
    from .type_ops import _typeprim_of

    r = _register_how(interp, args, "_printtypes", ("PRINT",), "PRINTTYPE")
    if len(args) < 2 and T.is_false(r):
        tn = args[0].name
        if tn in _BUILTIN_PRIMTYPE or _typeprim_of(interp, tn) == "WORD":
            return args[0]
    return r


@subr("VALID-TYPE?")
def s_valid_typep(interp, args):
    a = args[0]
    if not isinstance(a, T.Atom):
        # the 55: FIRST-ARG-WRONG-TYPE VALID-TYPE? (2026-08-16)
        e = MDLError("FIRST-ARG-WRONG-TYPE", T.Atom("VALID-TYPE?"))
        e._era_args = [T.Atom("FIRST-ARG-WRONG-TYPE", "ERRORS"), T.Atom("VALID-TYPE?")]
        raise e
    known = (
        a.name in _BUILTIN_PRIMTYPE
        or a.name in interp.newtypes
        or a.name
        in (
            "SEGMENT",
            "TUPLE",
            "ASOC",
            "CHANNEL",
            "OBLIST",
            "ACTIVATION",
            "ENVIRONMENT",
            "FRAME",
            "PROCESS",
        )
    )
    # 6.4.2: #FALSE if not a type, else the same object <TYPE-C atom> returns.
    return (
        _make_type_c(interp, a.name, "TYPE-C", _type_code(interp, a.name)) if known else T.False_()
    )


# --- TYPE-C / TYPE-W / PRIMTYPE-C (ch6.4.2 / ch19.5) -----------------------
# Internal type codes for pure-program use.  All PRIMTYPE WORD; codes are
# assigned per interpreter "run" (a fresh registry), which is the whole point --
# NEWTYPE codes must be free to differ between runs.


def _type_name_of(o):
    return o.name if isinstance(o, T.Atom) else getattr(o, "type_name", None)


def _primtype_of(interp, name):
    """The PRIMTYPE of a TYPE name (mirrors TYPEPRIM)."""
    if name in _BUILTIN_PRIMTYPE:
        return _BUILTIN_PRIMTYPE[name]
    if name in interp.newtypes:
        pt = interp.newtypes[name]
        return _BUILTIN_PRIMTYPE.get(pt, pt)
    return name


# muddle.mcr324's TYPMAK census, position = code, mapped onto MDL TYPE names.
# These are the SAME codes pdp10.py's marshaller writes into a value's type
# word (TFIX 1, TCHSTR 38, TATOM 39, TWORD 56 ... ), and they have to be: a
# compiled <TYPE? .X STRING> compares the type word it was handed against the
# <TYPE-C STRING> the compiler assembled into the instruction.  With TYPE-C
# handing out arbitrary codes instead, every type test in compiled code is
# quietly false.  test_type_c_codes_match_the_marshaller pins the agreement.
_TYPMAK_CODE = {
    "LOSE": 0,
    "FIX": 1,
    "FLOAT": 2,
    "CHARACTER": 3,
    "SUBR": 5,
    "FSUBR": 6,
    # TUNBOU -- "TYPE GIVEN TO UNBOUND OR UNASSIGNED ATOM" (the census), and
    # what MDL 55 answers for <CHTYPE <TYPE-C UNBOUND> FIX> (apsim, 2026-09-08).
    # Missing here it was allocated 83, past NUMPRI, and coding.mud's
    # TYPE-WORD then treated it as a NEWTYPE: PQUOTEd into the reference
    # vector (PUSH TP,7(R)) where the era emits the absolute $TLOSE+7
    # (PUSH TP,-77771).  Every "OPTIONAL" without a default reaches it.
    "UNBOUND": 7,
    "TIME": 10,
    "LIST": 11,
    "FORM": 12,
    "SEGMENT": 13,
    "FUNCTION": 14,
    "FALSE": 17,
    "DEFER": 18,
    "UVECTOR": 19,
    "OBLIST": 20,
    "VECTOR": 21,
    "CHANNEL": 22,
    "TUPLE": 34,
    "FRAME": 37,
    "STRING": 38,
    "ATOM": 39,
    "BYTES": 41,
    "ENVIRONMENT": 42,
    "ACTIVATION": 43,
    "ASOC": 44,
    "TEMPLATE": 49,  # MDL 55 (apsim, 2026-09-08); ours was allocating 84
    "WORD": 56,
    "RSUBR": 57,
    "CODE": 58,
    "BITS": 60,
    "DECL": 68,
    # TENTER/TSPLIC/TPCODE were one too high here: mdlsave's census -- the one
    # that reads real era SAV images, and which agrees with every anchor above
    # (DEFER 18, VEC 21, ARGS 34, CHSTR 38, ATOM 39, WORD 56, CODE 58, DECL 68)
    # -- puts ENTER at 71.  The machine agrees: cup.fbin's compiled
    # ALLOCATE:SLOTS ends <CHTYPE .SPL SPLICE> and returned the empty splice as
    # (72,,0), which this table used to read back as an RSUBR-ENTRY *vector*.
    # EXP-MAC's <TYPE? .ELE SPLICE> then missed, CUP PUTRESTed through the
    # non-list, and the code list went circular.
    "RSUBR-ENTRY": 71,
    "SPLICE": 72,
    "PCODE": 73,  # TENTER/TSPLIC/TPCODE
    # THE REST OF THE BUILT-IN CENSUS, measured in one shot on ecomp.55save
    # (apsim, 2026-09-08) as <MAPF ,LIST <FUNCTION (T) (.T <CHTYPE <TYPE-C .T>
    # FIX>)> <ALLTYPES>>.  Every one of these was missing and so drew a fresh
    # code past NUMPRI, and coding.mud's TYPE-WORD then routed its type word
    # through the reference vector instead of the absolute $TLOSE+code.  Ten
    # process/interrupt SUBRs -- returning PROCESS, IHEADER or HANDLER --
    # compiled one word off because of it (era_oracle GK7 GK29 GK37 GK41
    # GK49 GK73 GK101 GK105 GK124 GK135).  Codes above 82 in that image are
    # environment NEWTYPEs (DATA-BASE!-LIB 83, BREAK 86, CURSOR!-IEDIT 87)
    # whose numbers depend on load order, and are deliberately NOT here.
    "ILLEGAL": 9,
    "CLOSURE": 15,
    "TAG": 26,
    "MACRO": 32,
    "QUICK-RSUBR": 53,
    "QUICK-ENTRY": 54,
    "PRIMTYPE-C": 59,
    "PICTURE": 62,
    "LINK": 64,
    "IHEADER": 65,
    "HANDLER": 66,
    "DISMISS": 69,
    "TYPE-W": 74,
    "TYPE-C": 75,
    "READA": 77,
    "INTERNAL": 81,
    "LOCL": 16,
    "LOCV": 23,
    "PROCESS": 27,
    "LOCD": 40,
    "LOCU": 45,
    "LOCS": 46,
    "LOCA": 47,
    "LOCT": 50,
    "LOCR": 51,
    "STORAGE": 61,
    "LOCAS": 67,
    "LOCB": 80,
    "OFFSET": 82,
}

# The SAT (storage-allocation type) of each PRIMTYPE -- a DIFFERENT number
# from the type code above, and the one PRIMTYPE-C/PRIM-CODE hand out.  MDL
# keeps it in a byte of the type vector's entry (primhk.1's IPTYPE-C:
# LDB B,[<(*1100*) (A)>]), so it is a property of the PRIMTYPE, not the TYPE:
# every TYPE with PRIMTYPE LIST reports 2, every one with PRIMTYPE VECTOR
# reports 5.  Measured on MDL 55 (apsim, 2026-09-06) by asking
# <CHTYPE <PRIM-CODE <TYPE-C x>> FIX> for all 64 built-in TYPEs and checking
# that TYPEs sharing a PRIMTYPE agreed; codes 3, 6, 7, 9, 10, 18, 21, 27 and
# 30 belong to no PRIMTYPE this machine has.
#
# These must stay SMALL.  CACS deposits <+ <CHTYPE <PRIM-CODE ...> FIX> 8>
# into one of ,DATABITS' six 6-bit fields (cacs.mud:751,774), so a SAT past 55
# silently truncates and corrupts CALL-INTERRUPT's live-AC descriptor -- which
# is exactly what synthesized codes (all >= 83) used to do.
_PRIMTYPE_SAT = {
    "WORD": 1,
    "LIST": 2,
    "UVECTOR": 4,
    "VECTOR": 5,
    "TUPLE": 8,
    "FRAME": 11,
    "BYTES": 12,
    "ATOM": 13,
    "LOCD": 14,
    "PROCESS": 15,
    "STRING": 16,
    "ASOC": 17,
    "STORAGE": 19,
    "LOCA": 20,
    "LOCS": 22,
    "LOCU": 23,
    "LOCV": 24,
    "LOCL": 25,
    "LOCAS": 26,
    "LOCR": 28,
    "LOCT": 29,
    "LOCB": 31,
    "INTERNAL-TYPE": 32,  # the era calls the TYPE itself INTERNAL
    "OFFSET": 33,
    "TEMPLATE": 34,
}

# CONVERT-SAT's answer, the inverse.  ICONV walks the type vector in order and
# takes the FIRST TYPE with the wanted SAT, skipping TEMPLATE and answering
# FALSE if it runs off the end -- so this is not simply "the PRIMTYPE".  SAT 1
# answers LOSE, which the census puts at 0, ahead of WORD at 56; SAT 19 answers
# STORAGE rather than PICTURE; SAT 32 answers INTERNAL, the TYPE whose PRIMTYPE
# this machine names INTERNAL-TYPE; and SAT 34 (TEMPLATE) is absent on purpose.
# Every row measured on MDL 55 (apsim, 2026-09-06) as
# <CONVERT-SAT <PRIM-CODE <TYPE-C x>>> over all 25 PRIMTYPEs.
_SAT_TYPE = {
    1: "LOSE",
    2: "LIST",
    4: "UVECTOR",
    5: "VECTOR",
    8: "TUPLE",
    11: "FRAME",
    12: "BYTES",
    13: "ATOM",
    14: "LOCD",
    15: "PROCESS",
    16: "STRING",
    17: "ASOC",
    19: "STORAGE",
    20: "LOCA",
    22: "LOCS",
    23: "LOCU",
    24: "LOCV",
    25: "LOCL",
    26: "LOCAS",
    28: "LOCR",
    29: "LOCT",
    31: "LOCB",
    32: "INTERNAL",
    33: "OFFSET",
}


def _sat_of(interp, name):
    """The SAT of a TYPE name, or None if this machine has no such PRIMTYPE.

    A NEWTYPE takes its PRIMTYPE's SAT.  _primtype_of resolves one level, so
    chase it: <NEWTYPE FOO BAR> over a BAR that is itself a NEWTYPE is legal
    (ch6.4.4), and every such chain ends at a built-in PRIMTYPE."""
    seen = set()
    while name is not None and name not in seen:
        seen.add(name)
        prim = _primtype_of(interp, name)
        if prim in _PRIMTYPE_SAT:
            return _PRIMTYPE_SAT[prim]
        if prim == name:
            return None
        name = prim
    return None


def _type_code(interp, key):
    """The internal code for a TYPE name.

    A built-in TYPE gets its era code; anything else -- a NEWTYPE -- is
    allocated above NUMPRI (82), where it cannot collide with the census."""
    reg = interp.__dict__.setdefault("_type_codes", {})
    if key not in reg:
        code = _TYPMAK_CODE.get(key)
        if code is None:
            # sequential, just past the census -- the era's own behavior
            # (muddle.mcr324's TYPMAK ends at 79; pcomp.55save shows user
            # NEWTYPEs at 88, 101, 103, 104...).  Codes stay inside GETYP's
            # 13-bit field, and a compiled TYPE-W built from a vector item
            # equals the type word the marshaller writes on objects.
            code = max([82] + [c for c in reg.values()]) + 1
        reg[key] = code
    return reg[key]


def _make_type_c(interp, name, type_name, value, right=0):
    """Build a TYPE-C/TYPE-W WORD carrying the *type* name and its PRIMTYPE, so the
    printer can emit the round-trippable %<TYPE-C type primtype> form (ch19.5).

    A TYPE-W's right half rides along and PRINTs when it is nonzero: the 55
    (2026-08-17) answers <TYPE-W FIX WORD 5> with %<TYPE-W FIX WORD 5>, where
    pymdl dropped the 5 and printed a form that read back as a different
    word."""
    w = T.Fix(value).chtype(type_name)
    w._type_c_name = name
    w._type_c_prim = _primtype_of(interp, name)
    if right:
        w._type_c_right = right
    return w


def _named_err(atom, who):
    """An error banner naming the ATOM and the SUBR that raised it."""
    e = MDLError(atom, T.Atom(who))
    e._era_args = [T.Atom(atom, "ERRORS"), T.Atom(who)]
    return e


def _maybe_newtype(interp, name, args, who="TYPE-C"):
    """ch19.5: the optional primtype arg auto-NEWTYPE's an unknown TYPE, and for a
    known TYPE is a check against its PRIMTYPE (a mismatch is an error).

    Round 28 measured what the 55 answers, and it is a THREE-way -- pymdl said
    the one atom BAD-PRIMTYPEC to the last two, and accepted the first
    (2026-08-17, TYPE-C and TYPE-W alike):

        <TYPE-C FIX "WORD">        SECOND-ARG-WRONG-TYPE   (not an ATOM)
        <TYPE-C FIX NOSUCHPRIM>    BAD-TYPE-NAME           (names no type)
        <TYPE-C FIX LIST>          STORAGE-TYPES-DIFFER    (primtype mismatch)
    """
    if len(args) <= 1:
        return
    if not isinstance(args[1], T.Atom):
        raise _named_err("SECOND-ARG-WRONG-TYPE", who)
    pt = args[1].name
    if name in _BUILTIN_PRIMTYPE or name in interp.newtypes:
        actual = _primtype_of(interp, name)
        # ANY is the compiled compiler's "primtype unknown" wildcard --
        # codgen emits <TYPE-C LIST ANY> from computed structure types --
        # and ch19.5 scopes the check to "the call to NEWTYPE", not to
        # existing types
        if pt != actual and pt != "ANY":
            # a name that is not a TYPE at all is BAD-TYPE-NAME; a real TYPE
            # whose storage differs is STORAGE-TYPES-DIFFER
            if pt not in _BUILTIN_PRIMTYPE and pt not in interp.newtypes:
                raise _named_err("BAD-TYPE-NAME", who)
            raise _named_err("STORAGE-TYPES-DIFFER", who)
    else:
        interp.newtypes[name] = pt


@subr("TYPE-C")
def s_type_c(interp, args):
    """<TYPE-C type [primtype]> — an internal TYPE code (a TYPE-C, PRIMTYPE
    WORD).  The optional primtype is a check / auto-NEWTYPEs an unknown type."""
    name = _type_name_of(args[0])
    _maybe_newtype(interp, name, args, "TYPE-C")
    if len(args) < 2 and not (name in _BUILTIN_PRIMTYPE or name in interp.newtypes):
        # the 55: one-arg TYPE-C of an unknown TYPE is TYPE-UNDEFINED (the
        # manual's auto-NEWTYPE is a later release's)
        raise MDLError("TYPE-UNDEFINED", args[0])
    return _make_type_c(interp, name, "TYPE-C", _type_code(interp, name))


@subr("TYPE-W")
def s_type_w(interp, args):
    """<TYPE-W type [primtype] [right-half]> — a prototype TYPE word (a TYPE-W,
    PRIMTYPE WORD): the type code in the left half, an optional WORD's right half
    in the right half."""
    name = _type_name_of(args[0])
    _maybe_newtype(interp, name, args, "TYPE-W")
    rh = args[2].value if len(args) > 2 and hasattr(args[2], "value") else 0
    return _make_type_c(
        interp,
        name,
        "TYPE-W",
        (_type_code(interp, name) << 18) | (rh & ((1 << 18) - 1)),
        right=rh & ((1 << 18) - 1),
    )


@subr("PRIMTYPE-C")
def s_primtype_c(interp, args):
    """<PRIMTYPE-C type> — a storage-allocation code (a PRIMTYPE-C, PRIMTYPE
    WORD); keyed by the type's PRIMTYPE, so it agrees with TYPEPRIM except for
    distinct TEMPLATE types (ch19.5).  The 55 answers this exactly as it
    answers PRIM-CODE (measured over nine types, 2026-09-06), so both read the
    one _PRIMTYPE_SAT table."""
    name = _type_name_of(args[0])
    prim = _primtype_of(interp, name)
    sat = _sat_of(interp, name)
    if sat is None:
        raise MDLError("PRIMTYPE-C: type has no storage-allocation type", args[0])
    o = T.Fix(sat).chtype("PRIMTYPE-C")
    # PRINTs as the read-eval form, like its TYPE-C/TYPE-W neighbours: the 55
    # (2026-08-16) answers <PRIMTYPE-C WORD> with %<PRIMTYPE-C WORD>, where
    # pymdl printed the raw code as #PRIMTYPE-C *000000000123*
    o._type_c_name = prim
    return o


@subr("OFFSET")
def s_offset(interp, args):
    n = args[0]
    if not isinstance(n, T.Fix):
        raise MDLError("OFFSET needs a FIX index", n)
    if len(args) < 2:  # 14.8: <OFFSET fix pattern> -- both (the 55)
        raise MDLError("TOO-FEW-ARGUMENTS-SUPPLIED", T.Atom("OFFSET"))
    return T.Offset(n.value, args[1])


# --- locatives (chapter 12) ------------------------------------------------

_AT_LOCTYPE = {
    "LIST": "LOCL",
    "VECTOR": "LOCV",
    "UVECTOR": "LOCU",
    "STRING": "LOCS",
    "BYTES": "LOCB",
    "TUPLE": "LOCA",
}


@subr("LLOC")
def s_lloc(interp, args):
    """<LLOC atom [frame]> -- locative (LOCD) to an ATOM's LVAL binding: the
    current one, or (with a FRAME) the binding visible at that frame (ch16)."""
    a = _atom(args, "LLOC")
    if len(args) > 1:
        # 9.7.1: an ENVIRONMENT (or something standing for one) or nothing.
        # The 55 checks it BEFORE the binding: <PROG ((ZE 1)) <LLOC ZE 0>> is
        # SECOND-ARG-WRONG-TYPE LLOC (2026-08-17).
        from .control import _env_ok

        if not _env_ok(args[1]):
            raise _named_err("SECOND-ARG-WRONG-TYPE", "LLOC")
    stk = interp.lvals.get(_lkey(a))
    if not stk:
        # the 55 names the ATOM: <LLOC ZZUNBOUND1> is
        # "UNBOUND-VARIABLE ZZUNBOUND1 LLOC" (2026-08-17), where pymdl left it
        # out and printed only the SUBR
        e = MDLError("UNBOUND-VARIABLE", a)
        e._era_args = [T.Atom("UNBOUND-VARIABLE", "ERRORS"), a, T.Atom("LLOC")]
        raise e
    if len(args) > 1 and getattr(args[1], "_env_threshold", None) is not None:
        # 9.7/12.1.1: an ENVIRONMENT argument resolves the binding as of that
        # environment -- the same rule <LVAL atom env> uses, so the two agree

        t, ow = _ev._env_ref(interp, args[1])
        idx = interp._env_index(a.name, t, owner=ow) if t is not None else -1
        if idx < 0:
            e = MDLError("UNBOUND-VARIABLE", a)
            e._era_args = [T.Atom("UNBOUND-VARIABLE", "ERRORS"), a, T.Atom("LLOC")]
            raise e
    elif len(args) > 1 and _frame_act(args[1]) is not None:
        idx = _binding_index_at(interp, a.name, _frame_act(args[1]))
        if idx is None:
            e = MDLError("UNBOUND-VARIABLE", a)
            e._era_args = [T.Atom("UNBOUND-VARIABLE", "ERRORS"), a, T.Atom("LLOC")]
            raise e
    else:
        idx = len(stk) - 1
    loc = T.Locative("list", stk, idx, "LOCD")
    # capture the frame that owns this binding, so the locative goes illegal when
    # that frame returns -- even if the ATOM is later re-bound (ch12.1.1)
    frames = interp.lval_frames.get(a.name)
    if frames and 0 <= idx < len(frames):
        loc._frame = frames[idx]
    return loc


@subr("GLOC")
def s_gloc(interp, args):
    """Locative (LOCD) to an ATOM's GVAL slot.  With a true 2nd arg, create the
    slot if absent."""
    a = _atom(args, "GLOC")
    key = (a.name, a.oblist)
    if key not in interp.gvals:
        if len(args) > 1 and not isinstance(args[1], T.False_):
            # KNOWN DIVERGENCE, deliberate, and it costs us real compiles.
            #
            # Creating the SLOT is not assigning a VALUE.  ch14.5.1: an atom
            # is GBOUND? once it "has ever been SETGed, MANIFEST, GDECLed, or
            # GLOCed (chapter 12) with a true second argument" -- GASSIGNED?
            # is a separate question, and `gunbound()` right here is what the
            # cell should hold (the era's all-ones word, measured off MDL 55).
            #
            # Writing a real #FALSE answers BOTH questions yes, and
            # compdec.mud's MESSAGE reads exactly that difference:
            #
            #     <AND <GASSIGNED? DEBUGSW> <ERROR .SEVERITY .STR>>
            #
            # so one <RGLOC DEBUGSW T> during a compile turns every later
            # WARNING and NOTE into a signalled ERROR.  Measured: symana's
            # RETURN-ANA, AGAIN-ANA, GO-ANA, TAG-ANA and SEGMENT-ANA all die
            # on "VARIABLE NEVER USED" -- a remark, not a verdict -- and
            # compile cleanly in an image where no RGLOC has fired.
            #
            # It is still #FALSE here because the correct cell breaks the
            # raw-fbin gate for an unrelated reason, and the reason is a hole
            # in the CORPUS, not in this SUBR: codgen's tail builds
            #
            #     <COND (<GASSIGNED? ARITH-GEN>
            #            <SETG GENERATORS <DISPATCH ... (,PROG-CODE
            #                                            ,PROG-REP-GEN) ...>>)>
            #
            # and when CODGEN is read, PROG-REP-GEN has no value yet.  Not
            # because it is missing -- newrep.mud defines it, inside
            # <PACKAGE "NEWREP">, and PROG-REP-GEN!-NEWREP is a FUNCTION in
            # the finished image -- but because era_compiler's BUILD list is
            # ALPHABETICAL and codgen sorts before newrep.  codgen's tail is
            # the last thing that should load: it dispatches over every
            # generator, and its own <GASSIGNED? ARITH-GEN> guard says so.
            #
            # So the #FALSE quietly supplies a generator that simply has not
            # loaded yet, and the correct UNBOUND cell makes the read raise
            # (raw-fbin gate: 10/14 samples, CODGEN fails to load).  The way
            # out is the era's real load order -- which era_compiler already
            # names as unearned, "the order the TOPS-20 side gives us" -- not
            # a change here.
            # Creating the SLOT is not assigning a VALUE.  ch14.5.1 lists
            # GLOCing "with a true second argument" among the ways an atom
            # becomes GBOUND?, and says nothing about GASSIGNED? -- which
            # waits for a value.  compdec.mud's MESSAGE reads exactly that
            # difference:
            #
            #     <AND <GASSIGNED? DEBUGSW> <ERROR .SEVERITY .STR>>
            #
            # so one <RGLOC DEBUGSW T> used to turn every later WARNING and
            # NOTE into a signalled ERROR, and the era compiler died on
            # functions it had merely remarked about.
            #
            # The cell still holds a readable #FALSE rather than the UNBOUND
            # word, because compiled code reads the cell's VALUE and an
            # all-ones word there is not what it expects.  So the two
            # questions are separated by IDENTITY instead: remember which
            # object is the placeholder, and GASSIGNED? reports false while
            # that exact object is still in the cell.  Any SETG stores a
            # different object and the atom is assigned from then on, with
            # no bookkeeping to keep in step.
            placeholder = T.False_()
            interp.gvals[key] = placeholder
            interp.__dict__.setdefault("_gloc_placeholder", {})[key] = placeholder
        else:
            raise MDLError("GLOC: ATOM has no GVAL slot", a)
    return T.Locative("dict", interp.gvals, key, "LOCD")


@subr("AT")
def s_at(interp, args):
    """Locative to the Nth element of a structure (LOCL/LOCV/LOCU/LOCS/LOCA).
    N may be a FIX or an OFFSET (ch12.1); an OFFSET whose Pattern doesn't
    match the structure is an error."""
    struc = args[0]
    n = 1
    if len(args) > 1:
        if isinstance(args[1], T.Offset):
            from ..decl import matches

            if args[1].decl is not None and not matches(interp, struc, args[1].decl):
                raise MDLError("ARG-WRONG-TYPE", struc)
            n = args[1].index
        else:
            n = args[1].value
    if not isinstance(struc, (T._Seq, T.String)):
        raise MDLError("AT needs a structure", struc)
    if not (1 <= n <= struc.length()):
        # 12.1.3: out of range is the era's OUT-OF-BOUNDS, the same banner
        # NTH gives -- both live in mudsys/primit, which implements both
        raise MDLError("OUT-OF-BOUNDS", struc)
    loctype = _AT_LOCTYPE.get(struc.primtype, "LOCV")
    if getattr(struc, "type_name", None) == "TUPLE":
        loctype = "LOCA"  # 12.1.1: a TUPLE's is a LOCA (the 55)
    return T.Locative("struct", struc, n, loctype)


@subr("IN")
def s_in(interp, args):
    if not isinstance(args[0], T.Locative):
        raise MDLError("IN needs a locative", args[0])
    return args[0].read()


@subr("SETLOC")
def s_setloc(interp, args):
    if not isinstance(args[0], T.Locative):
        raise MDLError("SETLOC needs a locative", args[0])
    loc, val = args[0], args[1]
    # SETLOC and PUT share the era's store path, so SETLOC makes the same
    # checks and the era names SETLOC as the complainer (MDL 55 oracle,
    # 2026-08-12): a STRING slot wants a CHARACTER, a uniform vector its
    # UTYPE.
    if getattr(loc, "kind", None) not in ("asoc", "dict", "list"):
        cont = getattr(loc, "container", None)
        if isinstance(cont, T.String) and not isinstance(val, T.Character):
            raise MDLError("THIRD-ARG-WRONG-TYPE", val)
        from .struc import uniform_store_check

        uniform_store_check(cont, val)
    return loc.write(val)


@subr("LOCATIVE?")
def s_locativep(interp, args):
    return _bool(isinstance(args[0], T.Locative))


# --- printing measure ------------------------------------------------------


@subr("FLATSIZE")
def s_flatsize(interp, args):
    """<FLATSIZE object max [radix]> (11.1.2.5) -- the printed length, or
    #FALSE if it exceeds max.  A self-referencing structure never fits: the
    measure stops at max instead of printing forever (the manual's own
    reason for the max argument)."""
    obj = args[0]
    # both counts are CHECKED: MDL 55 (2026-08-16) answers
    # SECOND-ARG-WRONG-TYPE FLATSIZE to <FLATSIZE (1) "A"> and ARG-WRONG-TYPE
    # FLATSIZE to a non-FIX radix -- pymdl ignored either and measured anyway
    for i, err in ((1, "SECOND-ARG-WRONG-TYPE"), (2, "ARG-WRONG-TYPE")):
        if len(args) > i and not isinstance(args[i], T.Fix):
            e = MDLError(err, T.Atom("FLATSIZE"))
            e._era_args = [T.Atom(err, "ERRORS"), T.Atom("FLATSIZE")]
            raise e
    mx = args[1].value if len(args) > 1 else None
    radix = args[2].value if len(args) > 2 else 10
    if mx is not None:
        from ..printer import measure

        n = measure(obj, radix, mx)  # never renders past mx
        return T.False_() if n is None else T.Fix(n)
    return T.Fix(len(unparse(obj, radix)))


# --- manual-fidelity additions (ch7/12/14) ---------------------------------


@subr("MONAD?")
def s_monadp(interp, args):
    """True if OBJECT is unstructured or an empty structure (ch7, appendix-2)."""
    o = args[0]
    if isinstance(o, T.String):
        return T.False_() if len(o.value) > 0 else T.Atom("T")
    if isinstance(o, T._Seq):
        return T.False_() if o.length() > 0 else T.Atom("T")
    return T.Atom("T")  # FIX/FLOAT/ATOM/CHARACTER/... -> monad


@subr("UTYPE")
def s_utype(interp, args):
    """The data type (an ATOM) of a uniform vector's elements (ch7)."""
    uv = args[0]
    if isinstance(uv, T.Uvector):
        if uv.length() > 0:
            return T.Atom(uv.nth(1).type_name)
        ut = getattr(uv, "_utype", None)  # IUVECTOR-set type, if any
        if ut:
            return T.Atom(ut)
    if getattr(uv, "type_name", None) == "OBLIST":
        return T.Atom("LIST")  # 15.1: a UVECTOR of LISTs (the 55)
    # MDL 55 answers FIRST-ARG-WRONG-TYPE UTYPE (mdl55_errors, 2026-08-29)
    _e = MDLError("FIRST-ARG-WRONG-TYPE", T.Atom("UTYPE"))
    _e._era_args = [T.Atom("FIRST-ARG-WRONG-TYPE", "ERRORS"), T.Atom("UTYPE")]
    raise _e


@subr("INDEX")
def s_index(interp, args):
    """The integral part (index) of an OFFSET (ch12)."""
    o = args[0]
    if isinstance(o, T.Offset):
        return T.Fix(o.index)
    # the 55 names the POSITION (2026-08-16: <INDEX <REST '(1 2 3) 1>> is
    # FIRST-ARG-WRONG-TYPE INDEX, where pymdl said ARG-WRONG-TYPE).  Only the
    # ATOM changes here -- which values are accepted is not yet measured.
    e = MDLError("FIRST-ARG-WRONG-TYPE", T.Atom("INDEX"))
    e._era_args = [T.Atom("FIRST-ARG-WRONG-TYPE", "ERRORS"), T.Atom("INDEX")]
    raise e


@subr("DECL?")
def s_declp(interp, args):
    """True if OBJECT matches the type-declaration PATTERN (ch14).  DECL? checks
    exhaustively (14.8): every element of a [REST ...] tail, not just the first --
    unlike the interpreter's runtime SET/arg enforcement, which stays shallow for
    speed (the 14.2 "excessive checking time" note)."""
    from ..decl import matches

    # 14.1: a PATTERN is an ATOM, a FORM, or the SEGMENT form of one
    # (<DECL? '[1 2.0] '!<VECTOR FIX FLOAT>> is T).  A malformed one is an
    # ERROR, not
    # a non-match -- MDL 55 (2026-08-16) answers <DECL? 1 (1 2)> with
    # BAD-TYPE-SPECIFICATION / DECL-ELEMENT-NOT-FORM-OR-ATOM / (1 2) / DECL?,
    # where pymdl said #FALSE and hid the mistake.
    pat = args[1] if len(args) > 1 else None
    if not (isinstance(pat, T.Atom) or getattr(pat, "type_name", None) in ("FORM", "SEGMENT")):
        # never put a Python None in a banner: PRINTing one is an
        # AttributeError inside the listener's error report, which killed the
        # session outright (2026-08-17).  argcheck answers the no-PATTERN case
        # first now, so this only guards the path.
        e = MDLError("BAD-TYPE-SPECIFICATION", pat if pat is not None else T.False_())
        e._era_args = (
            [
                T.Atom("BAD-TYPE-SPECIFICATION", "ERRORS"),
                T.Atom("DECL-ELEMENT-NOT-FORM-OR-ATOM", "ERRORS"),
            ]
            + ([pat] if pat is not None else [])
            + [T.Atom("DECL?")]
        )
        raise e
    saved = getattr(interp, "decl_deep", False)
    interp.decl_deep = True
    try:
        ok = matches(interp, args[0], args[1])
    finally:
        interp.decl_deep = saved
    return T.Atom("T") if ok else T.False_()


@subr("DECL-CHECK")
def s_decl_check(interp, args):
    """<DECL-CHECK boolean> — turn DECL enforcement on/off and return the previous
    setting (ch14).  When on, SETG is checked against an atom's GDECL and a
    FUNCTION's args against its #DECL; a mismatch is an error."""
    prev = interp.enforce_decl
    if args:
        interp.enforce_decl = not T.is_false(args[0])
    return T.Atom("T") if prev else T.False_()
