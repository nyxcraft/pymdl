"""ch22 storage management: the collector, BLOAT, and purification.

GC/BLOAT/BLOAT-STAT and PURIFY/PURE?/PUREQ/UNPURIFY/SET-PUR/REPURE/NOPURE,
with HASHER, which purification uses.

Split out of `system.py` (1786 lines, and a docstring describing an interrupt
subsystem that moved to interrupts.py long ago).  The group closes over 13
functions with ZERO edges back -- ch22 is genuinely self-contained here, which
is not true of most of what remains in that file.

pymdl's storage manager IS Python's collector, so these act on it: <GC> calls
gc.collect(), BLOAT's parameters are recorded on the interpreter (env.py
declares them), and BLOAT-STAT reports live measurements rather than the era's
initial constants -- 0 immovable words, because there is no immovable region.
"""

from __future__ import annotations

from .. import types as T
from ..env import MDLError
from .registry import subr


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
    interp._gc_user_count = interp._gc_user_count + 1
    mon = not T.is_false(getattr(interp, "_gc_mon", T.False_()))
    out = getattr(interp, "out", None)
    interp._gc_explicit = True  # the monitor callback stands down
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
    params = (
        "_gc_min",
        "_gc_plcl",
        "_gc_pglb",
        "_gc_ptyp",
        "_gc_imp",
        "_gc_pur",
        "_gc_dpstk",
        "_gc_dstk",
    )
    for name, v in zip(params, vals[7:]):
        setattr(interp, name, v)
    # NOTE `_gc_dpstk` is RECORDED and not reported: the era's internal stack
    # is the PDP-10 pushdown stack, and pymdl's analog is Python's own, whose
    # capacity BLOAT-STAT reads live from the recursion limit.  `_gc_imp` IS
    # reported, because "immovable storage" has no pymdl referent at all and
    # a program's own request is the only meaningful number available.
    fre = vals[0] if vals else 0
    return T.Fix(max(fre, interp._gc_min))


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
            if isinstance(v, T._ConsList):  # follow PUTREST-linked spines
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
        if getattr(a, "_activation", None) is not None:  # a stack TUPLE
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
        c ^= d << 18  # TSC: complement under the swapped char
        r = (d & 0xFF) % 36  # ROT count from E, mod the word size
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
    if interp._gc_acct_cb is None:
        import gc as _pygc

        def _cb(phase, info):
            if phase == "stop":
                interp._gc_reclaimed_total = interp._gc_reclaimed_total + info.get("collected", 0)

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
    # no previous reading yet -> call the current one previous, so the
    # first delta is 0 rather than the whole heap
    prev_blocks = blocks if interp._stat_blocks is None else interp._stat_blocks
    interp._stat_blocks = blocks
    hi = blocks if interp._stat_hiwater is None else max(interp._stat_hiwater, blocks)
    interp._stat_hiwater = hi
    # cumulative allocation, observed: each BLOAT-STAT adds the growth plus
    # what the collector reclaimed since the last look (freed words were
    # allocated words) -- monotone by construction, era USEFRE semantics
    r = interp._gc_reclaimed_total
    cumulative = interp._stat_cum
    if cumulative is None:
        cumulative = blocks
    else:
        cumulative += max(0, (blocks - interp._stat_cum_blocks) + (r - interp._stat_cum_reclaimed))
    interp._stat_cum = cumulative
    interp._stat_cum_blocks = blocks
    interp._stat_cum_reclaimed = r
    # the control stack = the ch9 tuple stack, in real words
    ts = interp.__dict__.get("_tuple_stack")
    tsp = getattr(interp, "_tuple_sp", 0)
    tlen = len(ts) if ts is not None else interp._gc_dstk
    tphi = max(interp._stat_tp_hi, tsp)
    interp._stat_tp_hi = tphi
    from .spec_subrs import _BUILTIN_PRIMTYPE

    ntypes = len(_BUILTIN_PRIMTYPE) + len(getattr(interp, "newtypes", {}))
    nlcl = sum(1 for s in interp.lvals.values() if s)
    plcl = interp._gc_plcl
    pglb = interp._gc_pglb
    ptyp = interp._gc_ptyp
    # immovable + internal: the Machine's regions when it exists
    m = interp.__dict__.get("_pdp10_m")
    if m is not None:
        from .. import pdp10 as _P

        # The marshal heap grows DOWN from _GCTOP and the code region UP from
        # _CODE_BASE (pdp10._Marshal.alloc), sharing one span: used is what
        # each has taken from its own end, and FREE is the gap still between
        # them -- not the distance to a fixed boundary, which since the split
        # became flexible would have reported the wrong number for both.
        code_used = m._code_next - _P._CODE_BASE
        heap_used = _P._GCTOP - m._marshal.free
        sto_used = code_used + heap_used
        sto_free = max(0, m._marshal.free - m._code_next)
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
        sto_total = sto_free = interp._gc_imp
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
    interp._stat_p_hi = max(interp._stat_p_hi, pdepth)
    # pressure-cause GCs: the REAL collector's cycles minus explicit <GC>
    # calls (the era excludes USER CALLED from these counters)
    ncoll = sum(s["collections"] for s in _pygc.get_stats())
    user = interp._gc_user_count
    stat = [0] * 27
    stat[0] = max(0, ncoll - user)  # 1: movable-exhaustion collections
    #    2-8: stack/vector overflow causes -- cannot occur here; honestly 0
    stat[8] = blocks  # 9: NOWFRE  movable storage words
    stat[9] = max(0, blocks - prev_blocks)  # 10: CURFRE since last stat
    stat[10] = hi  # 11: MAXFRE max ever existing
    stat[11] = cumulative  # 12: USEFRE used since MDL began
    stat[12] = tlen  # 13: NOWTP  control-stack size
    stat[13] = tsp  # 14: CURTP  in use
    stat[14] = tphi  # 15: CTPMX  max ever reached
    stat[15] = nlcl + plcl  # 16: NOWLVL top-level LVAL slots
    stat[16] = nlcl  # 17: CURLVL existing
    stat[17] = len(interp.gvals) + pglb  # 18: NOWGVL global-vector slots
    stat[18] = len(interp.gvals)  # 19: CURGVL GVALs existing
    stat[19] = ntypes + ptyp  # 20: NOWTYP TYPE-vector slots
    stat[20] = ntypes  # 21: CURTYP TYPEs existing
    stat[21] = sto_total  # 22: NOWSTO immovable storage words
    stat[22] = sto_free  # 23: CURSTO unused
    stat[23] = sto_free  # 24: CURMAX largest contiguous block
    stat[24] = pstk  # 25: NOWP   internal-stack capacity
    stat[25] = pdepth  # 26: CURP   in use, right now
    stat[26] = interp._stat_p_hi  # 27: CPMX max ever
    vec = args[0] if args and isinstance(args[0], T._Seq) else None
    cells = [T.Fix(v) for v in stat]
    if vec is not None and vec.length() >= 27:
        for i, c in enumerate(cells):
            vec.set(i + 1, c)
        return vec
    return T.Uvector(cells)
