"""Native-compiler coverage over MDLLIB -- a corpus written TO BE COMPILED.

`pycomp_coverage.py` measures 1977 Zork, which is a program the era ran
INTERPRETED (its speed came from hand-assembled prims).  Zork therefore
declares almost nothing SPECIAL -- one local in 355 FUNCTIONs -- and round 55
concluded that the ~109 refusals blamed on UNSPECIAL locals were FUNCTIONs the
era compiler could not have compiled either.

That conclusion is only as good as the corpus.  The MDL library is the
counter-sample: it shipped as compiled RSUBRs, so its sources were written with
the compiler's rules in mind, and `SPECIAL` appears 176 times across them.  If
the SPECIAL case is ever worth building, this is the corpus that shows it.

Parses top-level <DEFINE>s straight from the source rather than LOADING the
packages: loading runs package machinery and would need the whole library
present, while the compiler only needs the FUNCTION.  A consequence worth
knowing when reading the output: names this file's package would define are not
bound here, so the FSUBR test (which consults the GVAL) sees fewer FSUBRs than
a real compile would, and the FSUBR count below is a LOWER bound.

  PYTHONPATH=src python3 tests/test_pycomp_mdllib.py [--special]
"""

import collections
import os
import re
import sys

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_ROOT, "src"))

import pymdl
from pymdl import pycomp
from pymdl import types as T
from pymdl.reader import Reader

LIB = os.path.join(_ROOT, "src", "pymdl", "mdl", "mdllib")


def _forms(text, interp):
    """Top-level forms, skipping any that will not parse (assembler bodies,
    read-time macros needing a loaded package)."""
    r = Reader(text, interp)
    n = len(text)
    while True:
        try:
            r._skip_ws()
        except Exception:
            pass
        if r.i >= n:
            return
        start = r.i
        try:
            yield r.read()
        except Exception:
            nxt = text.find("\n<", start + 1)
            if nxt < 0:
                return
            r.i = nxt + 1


def _defines(interp):
    """(file, name, FUNCTION) for every top-level <DEFINE> in the library."""
    from pymdl.subrs.control import _make_function

    out = []
    for fn in sorted(os.listdir(LIB)):
        if not fn.endswith(".mud"):
            continue
        path = os.path.join(LIB, fn)
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        for form in _forms(text, interp):
            if not (
                isinstance(form, T.Form)
                and len(form.items) >= 3
                and isinstance(form.items[0], T.Atom)
                and form.items[0].name in ("DEFINE", "DEFINE20")
                and isinstance(form.items[1], T.Atom)
            ):
                continue
            try:
                f = _make_function(list(form.items[2:]))
            except Exception:
                continue
            out.append((fn, form.items[1].name, f))
    return out


def _has_special(f):
    """True if any of this FUNCTION's #DECLs wraps a name in <SPECIAL ...>."""
    from pymdl.decl import parse_decl

    for b in f.body:
        if getattr(b, "type_name", None) != "DECL":
            continue
        try:
            decls = parse_decl(b) or {}
        except Exception:
            continue
        for pat in decls.values():
            if (
                isinstance(pat, T.Form)
                and pat.items
                and isinstance(pat.items[0], T.Atom)
                and pat.items[0].name == "SPECIAL"
            ):
                return True
    return False


def _reason(msg):
    for pat, key in (
        (r"^call to the FSUBR .*", "call to an FSUBR"),
        (
            r"^a (FUNCTION literal|QUOTEd form) that transfers .*",
            "RETURN/AGAIN to our activation, from a literal",
        ),
        (r"^a FUNCTION literal .*", "a FUNCTION literal reading our locals"),
        (r"^a QUOTEd form .*", "a QUOTEd form reading our locals"),
        # These two said "a local not bound here", which named nothing pycomp
        # ever raises and hid two real features: the message is "of a
        # non-ATOM", and the library's cases are <LVAL ATOM env> (reading a
        # variable in another PROCESS or ACTIVATION -- MEND, MAIN-LOOP) and
        # <SET <computed atom> v> (QUOTER, MCREATE, ABUNCH).  A bucket label
        # is read far more often than the message it stands for, so a wrong
        # one is a wrong finding.
        (r"^LVAL of a non-ATOM", "<LVAL ATOM env>, or a computed name"),
        (r"^SET of a non-ATOM", "<SET <computed atom> value>"),
        (r"^argument-list marker .*", "an argument-list marker"),
        (r"^.* of a local this function binds", "a binding SUBR on our local"),
        (r"^retyped .*", "a retyped structure literal"),
        (r"^head is a .*", "a computed head"),
    ):
        if re.match(pat, msg, re.I):
            return key
    return re.sub(r"\s+[A-Z0-9?\-!*.]+$", "", msg) or msg


def main():
    interp = pymdl.new_interpreter()
    defs = _defines(interp)
    ok = broke = 0
    refused = collections.Counter()
    sp_total = sp_ok = 0
    sp_blocked = []
    for _file, name, f in defs:
        special = _has_special(f)
        sp_total += special
        try:
            pycomp.compile_function(interp, f, name)
            ok += 1
            sp_ok += special
        except pycomp.Unsupported as e:
            refused[_reason(str(e))] += 1
            if special:
                sp_blocked.append((name, str(e)[:52]))
        except Exception as e:
            broke += 1
            if "--verbose" in sys.argv:
                print("  BROKE %s: %s: %s" % (name, type(e).__name__, e))

    n = len(defs)
    print("\n%d top-level DEFINEs parsed from %s" % (n, os.path.relpath(LIB, _ROOT)))
    if n:
        print("  compiled : %4d  (%.1f%%)" % (ok, 100.0 * ok / n))
        print(
            "  refused  : %4d  (%.1f%%)"
            % (sum(refused.values()), 100.0 * sum(refused.values()) / n)
        )
        print("  BROKE    : %4d   <- neither compiled nor cleanly refused" % broke)
    print("\nrefusals, most common first:")
    for reason, c in refused.most_common():
        print("  %4d  %s" % (c, reason))

    print("\nSPECIAL-declaring FUNCTIONs: %d of %d (%d compile anyway)" % (sp_total, n, sp_ok))
    if sp_blocked:
        print("  refused DESPITE declaring SPECIAL -- these are what a SPECIAL")
        print("  implementation would have to win back:")
        for nm, why in sp_blocked[:15]:
            print("    %-22s %s" % (nm, why))
    return 0


if __name__ == "__main__":
    sys.exit(main())


def test_pycomp_over_mdllib_without_breaking():
    """The second corpus: MDLLIB shipped as compiled RSUBRs, so unlike Zork its
    sources were written to the compiler's rules.  Same invariant -- a refusal
    is the contract, an exception is a bug.

    The library is a BUILD output (tools/build_mdllib.py), so this needs it
    built; the session fixture in conftest does that when it is missing."""
    import io

    import pymdl
    from pymdl import pycomp

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    fns = _defines(ip)
    if not fns:
        import pytest

        pytest.skip("no mdllib sources found to read")
    broke = ok = 0
    for _file, name, fn in fns:  # (file, name, FUNCTION)
        try:
            pycomp.compile_function(ip, fn, name)
            ok += 1
        except pycomp.Unsupported:
            pass
        except Exception as e:
            broke += 1
            print("BROKE %s: %s" % (name, e))
    assert broke == 0, "%d neither compiled nor cleanly refused" % broke
    assert ok >= 150, "coverage collapsed: %d compiled of %d" % (ok, len(fns))
