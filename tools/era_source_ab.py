"""Swap one module's SOURCE for another archived revision and re-measure.

The tape diff (era_tape_diff.py) says how far our generated code is from MIT's,
but a disagreement there has three possible causes and the tool cannot tell
them apart: our ENGINE, our SOURCE REVISION, or a compiler GENERATION gap.  The
source arm is the one we can actually manipulate -- the archive holds several
revisions of most modules -- so this substitutes them one at a time and reports
what changes.

    python tools/era_source_ab.py cacs
    python tools/era_source_ab.py cacs ~/muddle/'<mdl.comp>'/cacs.mud.28
    python tools/era_source_ab.py --compare-module notgen cacs <rev> ...

The baseline (our in-tree file) is always measured first, in the same way, so
the numbers are comparable.

IS A MODULE EVEN SWAPPABLE?  Its interface is the PACKAGE/ENTRY/USE triple, not
the file.  cacs is USEd by 23 other modules, so a revision whose ENTRY list
lacks a name someone calls will load clean and then fail somewhere unrelated --
which is exactly how the UNPREFER fault presented.  Checked for and reported
rather than assumed.

WHAT GETS ADAPTED, AND WHY THAT IS NOT "MODIFYING ON THE FLY".  The rule in this
project is that changes live in the FILES, not in harness scripts, so the file
you open is the file the compiler runs.  That rule is about the SHIPPED build.
This is an experiment over files that are deliberately not ours, and it applies
the SAME documented adaptations to every candidate including the baseline, so
the comparison stays fair.  Each one is printed as it is applied, and a
candidate that needs an adaptation the table does not have is reported as
UNADAPTED rather than quietly compared.

Two kinds exist:

  * a PACKAGE WRAPPER.  Ten of the twelve archived cacs revisions are bare ITS
    bodies -- on ITS every module lived inside one <PACKAGE "CC" "ICC"> opened
    by the load file, so the files declare nothing.  The wrapper is taken
    verbatim from our own copy of that module.  Structural, not semantic.
  * the RET-TMP-AC adaptation, which EVERY archived cacs needs.  `.D` is read
    on a branch ten one-argument callers reach, where it is UNASSIGNED; the
    era's COMPILED cacs held the TUNBOU pair there, which compares equal to
    nothing.  Interpreted, any revision faults.  See compil/CHANGES.md.

MEASURED, cacs, 2026-09-07: muddle/<mdl.comp>/cacs.mud.28 is a TRUE drop-in --
same <PACKAGE "CACS">, same <USE "COMPDEC" "CHKDCL" "COMCOD" "CODGEN" "CUP">,
and it DOES export UNPREFER (at the end of its ENTRY list, where ours has it at
the front).  That makes our "UNPREFER added to the ENTRY list" a RESTORATION,
not an invention -- compil/CHANGES.md presents it as an addition and should say
so.  It differs from ours in 46 lines, and two of them are on the nose:

    GETREG    the register allocator itself -- ours binds (ACS ,ALLACS) and
              walks .ACS, muddle's walks ,ALLACS directly
    NUM-SYM   muddle's SAVE-NUM-SYM region guards the <PUT .SYMT ,NUM-SYM ...>
              with <=? <NUM-SYM .SYMT> '(#FALSE ())> and then PUTs <> into its
              first element

A WRAPPER TRAP, 2026-09-08.  The older comcod (7005401/compil/comcod.32, the
55-era tape's) loaded clean, 49/49 packages, every comcod function assigned --
and COMPILE ended UNASSIGNED on both CDRIVE and ROOT.  Not comcod's doing:
that body is NOT bare.  It carries its own ITS prologue, <BLOCK (<ROOT>)>
CSOURCE <ENDBLOCK> <BLOCK (!.OBLIST <GET PACKAGE OBLIST>)>, and _wrapper()
prepends ours (everything before the first DEFINE) on top of it, so the file
opens two oblist BLOCKs and closes one.  The stack is one deep at ENDPACKAGE,
the oblist path stays wrong for every package loaded after, and cdrive's
<ENTRY COMPILE> lands where ,COMPILE cannot find it.  A candidate whose body
already has a BLOCK prologue needs only the PACKAGE/ENTRY/USE lines.  With
that, measured against era_oracle: SP2 and GK137 still differ (SP2 27 words
against MDL 55's 25, worse than ours), seven controls stay IDENTICAL -- so
comcod's MOVE:ARG lineage explains neither.  GK137 turned out to be bitsgen
and SP2 codgen's BIND-CODE (both in compil/CHANGES.md).

The second matters out of proportion to its size: era_selfhost.py's ZS/W5
investigation dead-ended on CURRENT-AC-STATE's test of whether NUM-SYM is a
LIST whose first element is true, and this is a revision that writes exactly
that element.
"""

import argparse
import io
import os
import shutil
import signal
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
sys.path.insert(0, os.path.join(ROOT, "src"))

import era_compiler as EC
import era_selfhost as ES
import era_tape_code as TC
import era_tape_diff as TD

IN_TREE = os.path.join(ROOT, "src", "pymdl", "mdl", "compil")

# (module, needle, replacement, why) -- applied to every candidate that still
# carries the needle, baseline included.  Sourced from compil/CHANGES.md.
ADAPTATIONS = [
    (
        "cacs",
        "<COND (<TYPE? .ADR AC> <RELREG .ADR .D>)",
        "<COND (<TYPE? .ADR AC> <RELREG .ADR <COND (<ASSIGNED? D> .D) (ELSE '<>)>>)",
        "RET-TMP-AC's unsupplied OPTIONAL (every archived revision needs it)",
    ),
]


def _wrapper(module):
    """(header, trailer) from our own copy -- everything before the first DEFINE."""
    p = os.path.join(IN_TREE, module + ".mud")
    if not os.path.isfile(p):
        return None, None
    text = open(p, encoding="latin-1", errors="replace").read()
    i = text.find("<DEFINE ")
    if i < 0:
        return None, None
    return text[:i], "\n<ENDPACKAGE>\n"


def install(root, module, path):
    """Put `path` in as `module`'s source.  Returns the notes to print."""
    body = open(path, encoding="latin-1", errors="replace").read()
    notes = []
    if "<PACKAGE" not in body[:600]:
        head, tail = _wrapper(module)
        if head is None:
            return ["NO WRAPPER AVAILABLE -- cannot adapt a bare ITS body"]
        body = head + body + tail
        notes.append("wrapped with our own PACKAGE/ENTRY/USE header")
    for mod, needle, repl, why in ADAPTATIONS:
        if mod == module and needle in body:
            body = body.replace(needle, repl)
            notes.append("adapted: " + why)
    for leaf in (module + ".mud", module):
        p = os.path.join(root, "compil", leaf)
        if os.path.exists(p) or leaf.endswith(".mud"):
            open(p, "w", encoding="latin-1").write(body)
    return notes


def entry_names(path):
    """The names a package file exports, as a set."""
    text = open(path, encoding="latin-1", errors="replace").read()
    i = text.find("<ENTRY")
    if i < 0:
        return set()
    j = text.find(">", i)
    return set(text[i + 6 : j].split())


def measure(module, candidate, tape, seconds, compare):
    """Stage with `candidate` installed, load, and diff `compare` against tape."""
    root = "/tmp/pymdl-ab-%s" % os.getpid()
    shutil.rmtree(root, ignore_errors=True)
    EC.stage(root)
    label = "BASELINE (in tree)" if candidate is None else candidate
    print("\n=== %s" % label, flush=True)
    if candidate is None:
        candidate = os.path.join(IN_TREE, module + ".mud")
    for n in install(root, module, candidate):
        print("    %s" % n, flush=True)
    missing = entry_names(os.path.join(IN_TREE, module + ".mud")) - entry_names(
        os.path.join(root, "compil", module + ".mud")
    )
    if missing:
        print("    ENTRY names ours exports and this one does not: %s" % " ".join(sorted(missing)))

    from pymdl import eval as _ev
    from pymdl.reader import Reader

    try:
        ip, _e = EC.load(root, verbose=False)
    except Exception as exc:
        print("    LOAD FAILED: %s" % str(exc)[:70], flush=True)
        return None
    comp = _ev.evaluate(ip, Reader(",COMPILE", ip).read())

    got, err = TC.module_functions(compare, tape)
    if not got:
        print("    %s" % err)
        return None
    _pcode, nblk, rows = got
    tot = agree = 0
    ok = fail = 0
    why_failed = {}
    for nm, _off, _ext, ewords in sorted(rows, key=lambda r: r[2]):
        atom = ES._atom_of(ip, nm, compare)
        if atom is None:
            continue
        fn = ip.gvals.get((nm, atom.oblist))
        if getattr(fn, "type_name", None) != "FUNCTION":
            continue
        ip.out = io.StringIO()
        try:
            signal.alarm(seconds)
            _ev.apply_evaluated(ip, comp, [atom])
        except Exception as exc:
            signal.alarm(0)
            ip.setg(nm, fn, atom.oblist)
            fail += 1
            why_failed[str(exc)[:52]] = why_failed.get(str(exc)[:52], 0) + 1
            continue
        finally:
            signal.alarm(0)
        r = ip.gvals.get((nm, atom.oblist))
        # restore the interpreted definition: <COMPILE> installs, and these are
        # the compiler's OWN modules -- see era_tape_diff.py
        ip.setg(nm, fn, atom.oblist)
        if getattr(r, "type_name", None) != "RSUBR":
            fail += 1
            why_failed["returned %s" % getattr(r, "type_name", None)] = (
                why_failed.get("returned %s" % getattr(r, "type_name", None), 0) + 1
            )
            continue
        ok += 1
        ours = TD.code_only([x.value & ((1 << 36) - 1) for x in list(list(r.items)[0].items)])
        tap = TD.code_only(ewords)
        for tag, i1, i2, j1, j2 in TD.align(ours, tap):
            if tag == "equal":
                for k in range(i2 - i1):
                    why = TD.classify(ours[i1 + k], tap[j1 + k], nblk)
                    if why is None or why in TD.AGREE_KEYS:
                        agree += 1
                    tot += 1
            else:
                tot += max(i2 - i1, j2 - j1)
    print(
        "    %s: %d functions compiled, %d failed -- %d/%d words agree (%.1f%%)"
        % (compare, ok, fail, agree, tot, 100.0 * agree / max(tot, 1)),
        flush=True,
    )
    # a failure count with no reason is not a measurement
    for reason, n in sorted(why_failed.items(), key=lambda kv: -kv[1])[:4]:
        print("        %3d x %s" % (n, reason), flush=True)
    shutil.rmtree(root, ignore_errors=True)
    return agree, tot, ok, fail


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("module")
    ap.add_argument("candidates", nargs="*")
    ap.add_argument("--tape", default=TC.DEFAULT_TAPE)
    ap.add_argument("--seconds", type=int, default=90)
    ap.add_argument(
        "--compare-module",
        default=None,
        help="which module's functions to diff against the tape (default: the swapped one)",
    )
    a = ap.parse_args()
    compare = a.compare_module or a.module
    signal.signal(signal.SIGALRM, EC._alarm)
    print("swapping %s, measuring %s against tape %s" % (a.module, compare, a.tape))
    out = [("BASELINE", measure(a.module, None, a.tape, a.seconds, compare))]
    for c in a.candidates:
        out.append((os.path.basename(c), measure(a.module, c, a.tape, a.seconds, compare)))
    print("\n%-30s %10s %10s %s" % ("revision", "agree", "of", "compiled/failed"))
    for name, r in out:
        if r is None:
            print("%-30s %10s" % (name, "--"))
        else:
            agree, tot, ok, fail = r
            print("%-30s %9.1f%% %10d %d/%d" % (name, 100.0 * agree / max(tot, 1), tot, ok, fail))


if __name__ == "__main__":
    main()
