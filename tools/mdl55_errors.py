#!/usr/bin/env python3
"""Differential pymdl's ERROR NAMES against MDL 55 itself.

WHY 55 AND NOT 105: MDL 105's error reporter loads a saved package,
PS:<MDL>1NPCK.SAV105, that was never preserved -- so on that oracle every
error is session-fatal and no error name is observable (settled 2026-08-29,
see tools/mdl105_difftest.py's limits note).  MDL 55 is the world whose
files ARE complete, and it is pymdl's own default personality, so it is
both the reachable target and the one that matters most.

WHAT THIS COMPARES, and why it is not the existing 55 driver:
tests/test_mdl55_oracle.py scores any two errors as "both refuse" and never
looks at WHICH error -- agreement-in-kind, which cannot see a wrong name.
This compares the NAME: the first token of the era's
``*ERROR* NAME irritants... LISTENING-AT-LEVEL n PROCESS n`` banner against
the name pymdl's MDLError carries.  Irritants are reported but not asserted
-- pymdl's str(e) does not always carry them, and that is a separate
increment from getting the NAME right.

    PYTHONPATH=src python3 tools/mdl55_errors.py          # the whole corpus
    PYTHONPATH=src python3 tools/mdl55_errors.py -v       # show agreements

FIRST SWEEP (2026-08-29): 34 names agree, 9 differ, 3 do not error.  The
nine fall into three kinds:
  - pymdl raises PROSE where the era names an error: "arithmetic on
    non-number" for ARG-WRONG-TYPE (<+ 1 FOO>, <+ 1 (1)>, <- "A" 1>),
    "division by zero" for OVERFLOW (</ 1 0>), "CHTYPE: not a type" for
    BAD-TYPE-NAME, and UTYPE's prose for FIRST-ARG-WRONG-TYPE.
  - pymdl names the WRONG era error: BAD-ASCII-CHARACTER where the era
    says ARGUMENT-OUT-OF-RANGE (<ASCII -1>), and FIRST-ARG-WRONG-TYPE
    where it says ARG-WRONG-TYPE (<SORT 1 5>, blamed on SORTX).
  - <MOD 1 0> does NOT error on the era at all: it answers 242098, the
    PDP-10 divide-by-zero leaving the accumulator alone.  That is era
    UNDEFINED behaviour, like GROW's over-removal, and pymdl's error is a
    documented definedization rather than a divergence to fix.

AND HOW THIS TOOL LIED TWICE BEFORE IT TOLD THE TRUTH, which is the
cautionary half: reading str(e) reported 11 differences including <GVAL
unassigned-atom>, which in fact matches the era irritants and all --
pymdl carries that name STRUCTURALLY.  Reading the structured field but
printing era ATOMs with str() then reported 29, all repr noise.  An
instrument that finds MORE defects is not thereby a better instrument.
"""

import argparse
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
PYMDL = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(PYMDL, "src"))
sys.path.insert(0, os.path.join(PYMDL, "tests"))

# Forms chosen to reach DISTINCT error names across the SUBR families the
# manual documents (appendix 4), not to be exhaustive: arity, argument type
# by position, bounds, atoms and bindings, structure rules, and applying
# what cannot be applied.
CORPUS = [
    "<+ 1 FOO>",
    "<+ 1 (1)>",
    '<- "A" 1>',
    "</ 1 0>",
    "<MOD 1 0>",
    "<NTH (1 2) 9>",
    "<NTH (1 2) 0>",
    "<REST (1 2) 9>",
    "<1 2>",
    "<LENGTH 5>",
    "<EMPTY? 5>",
    "<PUTREST (1) 5>",
    "<CHTYPE 1 5>",
    "<CHTYPE 1 NOSUCHTYPE>",
    "<UTYPE (1)>",
    "<CHUTYPE (1) FIX>",
    '<SPNAME "A">',
    "<PNAME 1>",
    "<GVAL NOSUCHATOMHERE>",
    ".NOSUCHLOCALHERE",
    "<SET 1 2>",
    "<SETG 1 2>",
    "<LVAL 1>",
    "<NTH>",
    "<PUT (1)>",
    "<CHTYPE 1>",
    "<APPLY 1 2>",
    "<APPLY ,QUOTE 1>",
    "<5 (1 2)>",
    '<ASCII "AB">',
    "<ASCII -1>",
    "<STRING 1>",
    "<ILIST -1>",
    "<IVECTOR -1 0>",
    "<ISTRING -1>",
    "<SUBSTRUC (1 2) 0 9>",
    "<MEMBER 1 5>",
    "<SORT 1 5>",
    '<FIX "A">',
    '<FLOAT "A">',
    '<ABS "A">',
    "<PUTPROP>",
    "<BOUND? 1>",
    # 2026-08-30: three probes that errored on NEITHER side were removed --
    # <PUT 5 1 1> answers 5, <GET 5 1> answers #FALSE () and <+ > answers 0 on
    # BOTH, because PUT/GET on a non-structure and the zero-argument sum are
    # all legal in the era.  They were reported for a year as a tidy count of
    # "did not error", which is a blind spot wearing a number; the tool now
    # NAMES any such probe.  These replace them, and reach names the corpus
    # had never touched at all:
    "<PUT (1 2) 1 2 3>",  # TOO-MANY-ARGUMENTS-SUPPLIED
    "<DEFINE 1 () 1>",  # NON-ATOMIC-ARGUMENT DEFINE
    "<RETURN 1>",  # NOT-IN-PROG
    "<GO FOO>",  # NOT-IN-PROG -- and the regression guard for reading
    # pymdl's name through canonical_args: its message carries no era
    # name at all, and the first token alone reads "GO/TAG"
    "<MAPRET>",  # NOT-IN-MAP-FUNCTION
    "<ENDBLOCK>",  # UNMATCHED ENDBLOCK
    '<RESTORE "NOSUCHFILEHERE">',  # FILE-NOT-FOUND RESTORE -- the name FLOAD
    # used to raise (FLOAD's own is FILE-SYSTEM-ERROR).  FLOAD cannot be probed
    # here: with no file root configured it is a documented no-op answering
    # "DONE", because the per-version loaders override it.
]

_BANNER = re.compile(r"\*ERROR\*\s+(\S+)(.*?)\s*LISTENING-AT-LEVEL", re.S)


def pymdl_errors(exprs):
    """(value, error) per expression, where `error` is the STRUCTURED era
    tuple when the MDLError carries one (that is what the banner prints) and
    the message otherwise."""
    import io as _io

    import pymdl
    from pymdl.env import MDLError
    from pymdl.subrs.builtins2 import canonical_args

    out = []
    for src in exprs:
        ip = pymdl.new_interpreter()
        ip.out = _io.StringIO()
        try:
            out.append((pymdl.unparse(pymdl.evaluate_str(src, ip)), None))
        except MDLError as e:
            # Read it THROUGH canonical_args -- the very function errctl's
            # banner calls.  Reading _era_args alone (as this did until
            # 2026-08-30) misses every error whose era name comes from
            # builtins2's prose table instead: <GO FOO> carries the message
            # "GO/TAG outside a PROG or REPEAT" and no _era_args, so the first
            # token read as "GO/TAG" and was reported as a divergence, while
            # the session it claims to model prints NOT-IN-PROG and agrees.
            # An instrument that names MORE differences is not a better one.
            try:
                ea = list(canonical_args(ip, e))
            except Exception:
                ea = getattr(e, "_era_args", None) or getattr(e, "era", None) or []
            if ea:
                # the entries are era ATOMs (or plain strings, for .era):
                # their NAME is the banner text, not their repr
                out.append((None, tuple(getattr(x, "name", x) for x in ea if x is not None)))
            else:
                out.append((None, str(e)))
        except Exception as e:  # a bug, not a refusal
            out.append((None, "%s: %s" % (type(e).__name__, e)))
    return out


def era_name(banner):
    """(name, irritants) from the era's *ERROR* banner, or (None, raw)."""
    if not banner:
        return None, ""
    m = _BANNER.search(banner)
    if not m:
        return None, banner.replace("\n", " ").strip()[:70]
    return m.group(1), " ".join(m.group(2).split())


def pymdl_name(msg):
    """The NAME pymdl reports, read the way the BANNER reads it.

    An MDLError may carry its era name STRUCTURALLY -- `_era_args` (era
    ATOMs) or `.era` (a tuple) -- and errctl._level_banner prints those, not
    str(e).  Reading str(e) alone therefore invents divergences: <GVAL
    unassigned-atom> carries ('UNASSIGNED-VARIABLE', name, oblist, 'GVAL'),
    which matches MDL 55 irritants and all, while its str() is the prose
    "GVAL of unassigned atom: ...".  This checks the structured field first
    and falls back to the message's first token when it looks like an era
    name; anything else is prose, and THAT is the finding.
    """
    if isinstance(msg, tuple):  # (era-name, irritants...) from _era_args/.era
        return str(msg[0]), " ".join(str(x) for x in msg[1:])
    if not msg:
        return None, ""
    first = msg.split("\n")[0].strip()
    tok = first.split(" ")[0]
    if tok and tok == tok.upper() and re.fullmatch(r"[A-Z0-9?!*/+-]+", tok):
        return tok, " ".join(first.split(" ")[1:])
    return None, first[:70]


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args(argv)

    from test_mdl55_oracle import era_answers

    era = era_answers(CORPUS)
    mine = pymdl_errors(CORPUS)
    same = differ = 0
    noerr = []
    for src, e, (_mv, merr) in zip(CORPUS, era, mine):
        en, eirr = era_name(e.error)
        mn, mirr = pymdl_name(merr)
        if en is None and mn is None and not e.error and not merr:
            # NAME them: this corpus exists to reach a DISTINCT error name per
            # form, so a form that errors on NEITHER side is not agreement --
            # it is a probe that tests nothing, and an unnamed count of them is
            # a blind spot the tool was reporting as a tidy number.
            noerr.append((src, _mv))
            continue
        if en and mn and en == mn:
            same += 1
            if a.verbose:
                print("  same  %-26s %s   [era irritants: %s]" % (src, en, eirr))
            continue
        differ += 1
        print("DIFFER  %-26s" % src)
        print("   MDL 55  %s   %s" % (en or "(no banner)", eirr))
        print("   pymdl   %s   %s" % (mn or "(not an era name)", mirr))
    if noerr:
        print("\nERRORED ON NEITHER SIDE -- these probe nothing:")
        for src, val in noerr:
            print("  %-26s both answered %s" % (src, val if val is not None else "(no value)"))
    print(
        "\n%d forms: %d names agree, %d DIFFER, %d did not error"
        % (len(CORPUS), same, differ, len(noerr))
    )
    return 1 if differ else 0


if __name__ == "__main__":
    sys.exit(main())
