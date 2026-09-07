"""Which variables does the compiler pass between functions WITHOUT declaring?

Three bootstrap blockers in a row were the same shape: a function binds a name
as an ordinary parameter or "AUX" variable, another function reads `.NAME`
FREE, and no #DECL calls it <SPECIAL>.  Interpreted that works -- the binding
is on the control stack where a callee finds it.  COMPILED it does not: ch5
makes a compiled FUNCTION's bindings LOCALs unless SPECIAL, so the free read
lands on an outer binding or on nothing.  14.7.2's SPECIAL-check exists to
catch exactly this, and it is off while the compiler runs.

Finding them one bisect at a time is the wrong instrument -- each costs a load,
a compile and a run.  This names them all at once, statically, from the LOADED
object graph rather than from regex over the text:

  * `.X` is a FORM whose head is LVAL, so reads are exact rather than guessed
  * a name's identity is its ATOM (name, oblist): SYM!-IVARANA and SYM!-ICACS
    are different variables that a text search cannot tell apart
  * BOUND means anywhere in the function -- arguments, "AUX", and any
    PROG/REPEAT binding list inside it.  Over-approximating what is bound
    UNDER-reports free reads, so the list errs toward missing rows rather than
    inventing them.

A ROW IS A LEAD, NOT A DEFECT.  Static reachability is not run-time
reachability: a reader may never be called while that binder is on the stack,
in which case compiling the binder breaks nothing.  What the row says is that
the two functions communicate through an undeclared binding, which is a thing
that cannot survive compilation if it ever happens.

    python tools/era_free_vars.py            every module
    python tools/era_free_vars.py varana     just this one's binders

MEASURED 2026-09-07: 37 variables, and the ranking is a sanity check on the
instrument -- FCN!-COMPDEC comes FIRST, with 15 readers, and FCN is the one
blocker of this shape that was already confirmed by compiling.  After it:
AC-HACK (13 readers), BSTB (11), PRE (11), ORF (10), VARTBL (10), DCL (8).

AND A KNOWN FALSE NEGATIVE, which is the more useful thing to write down.
varana's DOREG was the bootstrap's third blocker and this tool does NOT list
it.  The reason is not a parsing gap: SYM!-IVARANA is bound AND read by the
same five functions (ARG?, DOREG, DOUNREG, INITV?, NONARG), so "bound in A,
read free in B" simply does not describe it.  Reading the generated Python
settles what it is not -- DOREG's SYM is pushed with _pushb, and its reads and
writes BOTH go through the interpreter cell (_lvfree / _setfree), so the
binding is there and the cell is the one being used.  Whatever breaks DOREG
when compiled, it is not this pattern, and the earlier claim that it was "the
same class as FCN" is RETRACTED.

So this tool covers one shape of the hazard, not all of them, and a clean run
of it would not mean the bootstrap will work.
"""

import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import era_compiler as EC
import era_selfhost as ES

from pymdl import types as T

_MARKERS = ("OPTIONAL", "OPT", "AUX", "EXTRA", "ARGS", "TUPLE", "CALL", "BIND", "NAME", "ACT")


def _key(atom):
    return (atom.name, atom.oblist)


def _decl_specials(decl, out):
    """Names a #DECL calls <SPECIAL ...>, added to `out`."""
    items = list(getattr(decl, "items", []) or [])
    i = 0
    while i + 1 < len(items):
        names, pat = items[i], items[i + 1]
        if (
            isinstance(pat, T.Form)
            and pat.items
            and isinstance(pat.items[0], T.Atom)
            and pat.items[0].name == "SPECIAL"
        ):
            for n in getattr(names, "items", []) or []:
                if isinstance(n, T.Atom):
                    out.add(_key(n))
        i += 2


def _analyse(fn):
    """(bound, special, free_reads) for one FUNCTION, as ATOM keys."""
    bound, special, reads = set(), set(), set()
    items = list(getattr(fn, "items", []) or [])
    if not items:
        return bound, special, reads

    def bind_list(spec):
        for p in getattr(spec, "items", []) or []:
            if isinstance(p, T.String):
                continue
            if isinstance(p, T.Atom):
                bound.add(_key(p))
            elif isinstance(p, T._Seq) and getattr(p, "items", None):
                first = p.items[0]
                if isinstance(first, T.Atom):
                    bound.add(_key(first))

    bind_list(items[0])  # the argument list
    act = getattr(fn, "actatom", None)  # <FUNCTION ACT (...) ...>
    if isinstance(act, T.Atom):
        bound.add(_key(act))

    def walk(o):
        if isinstance(o, T.Form) and o.items and isinstance(o.items[0], T.Atom):
            head = o.items[0].name
            if head in ("LVAL", "SET") and len(o.items) > 1 and isinstance(o.items[1], T.Atom):
                reads.add(_key(o.items[1]))
            elif head in ("PROG", "REPEAT", "BIND") and len(o.items) > 1:
                rest = o.items[1:]
                if rest and isinstance(rest[0], T.Atom):  # a NAMED activation
                    bound.add(_key(rest[0]))
                    rest = rest[1:]
                if rest:
                    bind_list(rest[0])
            elif head == "FUNCTION" and len(o.items) > 1:
                bind_list(o.items[1])
        if getattr(o, "type_name", None) == "DECL":
            _decl_specials(o, special)
        for x in getattr(o, "items", []) or []:
            walk(x)

    for b in items[1:]:
        walk(b)
    return bound, special, reads


def main():
    want = [a.lower() for a in sys.argv[1:]]
    EC.stage("/tmp/pymdl-freevars")
    ip, _e = EC.load("/tmp/pymdl-freevars", verbose=False)
    binders, readers = {}, {}
    for mod in sorted(f[:-4] for f in os.listdir(ES.CDIR) if f.endswith(".mud")):
        p = os.path.join(ES.CDIR, mod + ".mud")
        if not os.path.isfile(p):
            continue
        for nm in ES._defined_names(open(p, encoding="latin-1", errors="replace").read()):
            a = ES._atom_of(ip, nm, mod)
            if a is None:
                continue
            fn = ip.gvals.get((nm, a.oblist))
            if getattr(fn, "type_name", None) != "FUNCTION":
                continue
            bound, special, reads = _analyse(fn)
            for k in bound - special:
                binders.setdefault(k, set()).add((mod, nm))
            for k in reads - bound:
                readers.setdefault(k, set()).add((mod, nm))

    rows = []
    for k, bs in binders.items():
        rs = readers.get(k, set()) - bs
        if rs:
            rows.append((len(rs), k, bs, rs))
    rows.sort(key=lambda r: (-r[0], r[1][0]))
    if want:
        rows = [r for r in rows if any(m in want for m, _f in r[2])]
    print("%-22s %-34s %s" % ("variable", "bound (undeclared) by", "read free by"))
    for n, k, bs, rs in rows:
        who = " ".join(sorted("%s/%s" % b for b in bs))[:33]
        rd = " ".join(sorted("%s/%s" % r for r in rs))
        print("%-22s %-34s %d: %s" % ("%s!-%s" % (k[0], k[1] or "?"), who, n, rd[:64]))
    print("\n%d variable(s) passed between functions with no <SPECIAL> declaration." % len(rows))
    print("A ROW IS A LEAD: static reachability is not run-time reachability, so a")
    print("reader may never run while that binder is on the stack.  What it does say")
    print("is that the two communicate through a binding compilation cannot preserve.")


if __name__ == "__main__":
    main()
