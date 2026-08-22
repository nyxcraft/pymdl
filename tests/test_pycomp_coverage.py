"""How much of REAL MDL code does the native compiler accept?

The era-compiler sample corpus (14 FUNCTIONs) is a BAR, not a corpus: it says
the native compiler covers what the project's own compiler bar exercises, and
nothing about what a real program is made of.  This probe answers the second
question by booting 1977 Zork and offering the compiler every FUNCTION the game
defines -- some 600 of them, written by people who had never heard of pycomp.

Output is a REFUSAL HISTOGRAM.  The point is to let the widening list be
ordered by what real code actually contains instead of by my taste in language
features: one refusal appearing 200 times is worth more than five appearing
once.

Compiling here means the compiler ACCEPTED the FUNCTION and the generated
Python parsed and exec'd.  It does NOT mean the compiled code was run --
running Zork's FUNCTIONs needs the game state each one expects, and the
differential harness in tests/test_pycomp.py is where behaviour is checked.
Read this as a reach measurement, not a correctness one.

  PYTHONPATH=src python3 tests/test_pycomp_coverage.py [--verbose]
"""
import collections
import os
import re
import sys

_R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(_R, "src"))
sys.path.insert(0, os.path.join(_R, "tools"))

from pymdl import pycomp                        # noqa: E402
from pymdl import types as T                    # noqa: E402


def _reason(exc):
    """Bucket an Unsupported message, so that 'call to the FSUBR COND' and
    'call to the FSUBR AND' land together.  The tail of these messages is
    usually a NAME, which is what makes an unbucketed histogram useless."""
    msg = str(exc)
    for pat, key in (
        (r"^call to the FSUBR .*", "call to an FSUBR"),
        (r"^LVAL of .*", "LVAL of a local this FUNCTION did not bind"),
        (r"^.*\bGO\b.*", "GO / body labels"),
        (r"^.*named activation.*", "a named activation"),
        (r"^.*computed head.*", "a computed head"),
        (r'^argument-list marker "(AUX|EXTRA)"', 'an "AUX" argument list'),
        (r'^argument-list marker "(OPTIONAL|OPT)"', 'an "OPTIONAL" argument list'),
        (r"^argument-list marker .*", "another argument-list marker"),
        (r"^parameter of type .*", "a non-ATOM parameter"),
        (r"^SET of a local .*", "SET of a local this FUNCTION did not bind"),
        (r"^binding .*", "a PROG binding form"),
        (r"^retyped .*", "a retyped structure literal"),
    ):
        if re.match(pat, msg, re.I):
            return key
    # otherwise keep the message but drop a trailing quoted/bare name
    return re.sub(r"\s+[A-Z0-9?\-!*.]+$", "", msg) or msg


def main():
    verbose = "--verbose" in sys.argv
    import _zorkpath                                  # noqa: F401
    from zork.versions import zork_1977
    sys.stderr.write("booting 1977 Zork...\n")
    interp, _report = zork_1977().load_zork(verbose=False)

    fns = []
    for key, val in list(interp.gvals.items()):
        name = key[0] if isinstance(key, tuple) else key
        if isinstance(val, T.Function) or getattr(val, "typename", None) == "FUNCTION":
            fns.append((str(name), val))
    fns.sort()

    ok = 0
    refused = collections.Counter()
    examples = {}
    broken = []
    for name, fn in fns:
        try:
            pycomp.compile_function(interp, fn, name)
            ok += 1
        except pycomp.Unsupported as e:
            r = _reason(e)
            refused[r] += 1
            examples.setdefault(r, (name, str(e)))
        except Exception as e:                    # a BUG, not a refusal
            broken.append((name, "%s: %s" % (type(e).__name__, e)))

    total = len(fns)
    print("\n%d FUNCTIONs defined by 1977 Zork" % total)
    if total:
        print("  compiled : %4d  (%.1f%%)" % (ok, 100.0 * ok / total))
        print("  refused  : %4d  (%.1f%%)" % (sum(refused.values()),
                                              100.0 * sum(refused.values()) / total))
        print("  BROKE    : %4d   <- neither compiled nor cleanly refused" % len(broken))
    print("\nrefusals, most common first:")
    for reason, n in refused.most_common():
        nm, msg = examples[reason]
        print("  %4d  %-46s e.g. %s" % (n, reason[:46], nm))
        if verbose:
            print("        (%s)" % msg)
    if broken:
        print("\nNOT a refusal -- these are compiler bugs:")
        for nm, msg in broken[:20]:
            print("  %-24s %s" % (nm, msg))
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())


def test_pycomp_accepts_zork_without_breaking():
    """Offer every FUNCTION 1977 Zork defines to the native compiler.

    BROKE must be zero: a refusal is ch5.1.1's contract and leaves the
    FUNCTION interpreted, but an exception that is neither a compile nor a
    clean refusal is a compiler bug."""
    import pymdl
    from pymdl import pycomp
    from pymdl import types as T
    import _zorkpath                                     # noqa: F401
    from zork.versions import zork_1977
    interp, _ = zork_1977().load_zork(verbose=False)
    ok = broke = refused = 0
    for key, val in list(interp.gvals.items()):
        if not (isinstance(val, T.Function)
                or getattr(val, "typename", None) == "FUNCTION"):
            continue
        name = key[0] if isinstance(key, tuple) else key
        try:
            pycomp.compile_function(interp, val, str(name))
            ok += 1
        except pycomp.Unsupported:
            refused += 1
        except Exception as e:                            # a BUG, not a refusal
            broke += 1
            print("BROKE %s: %s" % (name, e))
    assert broke == 0, "%d FUNCTIONs neither compiled nor cleanly refused" % broke
    assert ok >= 200, "coverage collapsed: %d compiled, %d refused" % (ok, refused)
