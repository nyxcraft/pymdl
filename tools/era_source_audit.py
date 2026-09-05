"""Is our compiler SOURCE the same program MIT compiled?

The era-compiler work has been checking single functions against single era
transcripts -- five hand-written W cases, one ZV3.  MIT's tape fbins are a far
bigger reference: `tests/data/era/mdl/9006255/ncompi` holds 38 compiled
modules, and every RSUBR and RSUBR-ENTRY in them carries the NAME and the
#DECL of a function MIT compiled.  That is ~780 signatures to check our
sources against, for free, with no compiler in the loop at all.

TWO THINGS THIS CHECKS, and it is worth being clear which is which.

  NAMES.  Does our tree define every function MIT's binaries do?  Compare the
  UNION, never per module: the two trees SPLIT the program into files
  differently.  MIT's newrep.fbin carries ACFIX, GET-NUM-SYM, KILL-LOOP-AC and
  SMASH-NUM-SYM; ours has all four in cacs.mud.  A per-module diff reports
  four "missing" functions that are right there.

  SIGNATURES.  An RSUBR's #DECL is ("VALUE" <value-decl> then one decl per
  ARGUMENT, with "OPTIONAL"/"TUPLE" markers in place).  AUX variables are not
  in it -- they are not part of the calling sequence -- so the comparable
  quantity is (required, optional, tuple?) read off our own DEFINE's argument
  list up to "AUX".  A mismatch means the two trees disagree about how a
  function is CALLED, which is exactly the kind of revision drift that makes
  "our compiler differs from the era's" ambiguous.

WHAT IT DOES NOT CHECK is the code.  The fbins hold %<PCODE "2BITTST" 0>
references, not inline code vectors -- the machine words live in the pure
database (mudsav/sav.file) and do not resolve in a bare image.  Comparing
generated code against MIT's needs that mapped, and even then MIT's flattened
per-module block shares one constant pool across every function in the file
while ours compiles each function standalone, so only the opcode stream would
be comparable, not the words.  That is a bigger instrument; this one is the
cheap half, and it runs in about a minute.

Four fbins do not load (cacs, case, codgen, pass1) -- their names are simply
absent from the reference, which makes the check WEAKER, never wrong: a
function of theirs cannot be reported missing from our source.
"""

import io
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import pymdl

ERA = os.path.join(ROOT, "tests", "data", "era", "mdl", "9006255")
FBDIR = os.path.join(ERA, "ncompi")
CDIR = os.path.join(ROOT, "src", "pymdl", "mdl", "compil")

# <DEFINE NAME ( ... )>, the era's define-and-export <DEFINE <ENTRY NAME> (...)>,
# and -- the one that cost five false "missing" reports -- <DEFINE NAME ACT (...)>,
# where an ACTIVATION atom sits between the name and the argument list.  cargen
# writes <DEFINE ARITH-GEN AG (NOD WHERE ...)>, symana <DEFINE FUNC-ANA ANA-ACT
# (...)>, varana <DEFINE VARS REVAR (...)>, strgen <DEFINE FLUSH-COMMONS FC (...)>.
_NAME = r"[A-Z0-9?!\-*=&:.+]+"
_DEFINE = re.compile(r"<DEFINE\s+(?:<ENTRY\s+)?(" + _NAME + r")>?\s*(?:" + _NAME + r"\s+)?\(")


def load_reference(verbose=False):
    """Every name MIT's fbins define, with its signature.

    The fbins depend on each other's globals, so load to a FIXPOINT -- retry
    the failures until a pass adds nothing -- rather than guessing an order."""
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = ERA
    mods = sorted(f[:-5] for f in os.listdir(FBDIR) if f.endswith(".fbin"))
    todo, failed = list(mods), {}
    for _pass in range(6):
        progress, still = False, []
        for m in todo:
            try:
                pymdl.evaluate_str('<FLOAD "NCOMPI;%s FBIN">' % m.upper(), ip)
                failed.pop(m, None)
                progress = True
            except Exception as exc:
                failed[m] = str(exc)[:44]
                still.append(m)
        todo = still
        if not progress:
            break
    ref = {}
    for (nm, _ob), v in list(ip.gvals.items()):
        if getattr(v, "type_name", None) not in ("RSUBR", "RSUBR-ENTRY"):
            continue
        decl = next((e for e in list(v.items) if getattr(e, "type_name", None) == "DECL"), None)
        ref[nm] = _sig_from_decl(ip, decl)
    return ref, len(mods) - len(todo), len(mods), failed


def _sig_from_decl(ip, decl):
    """(required, optional, tuple?) from an RSUBR #DECL, or None.

    The DECL opens with the string "VALUE" and the value's own decl; the rest
    is one entry per argument, with the same "OPTIONAL"/"TUPLE" strings a
    FUNCTION's argument list uses."""
    if decl is None:
        return None
    items = list(decl.items)
    i = 0
    if items and getattr(items[0], "value", None) == "VALUE":
        i = 2  # skip "VALUE" and the value decl itself
    req = opt = 0
    tup = False
    where = "required"
    while i < len(items):
        s = getattr(items[i], "value", None)
        if isinstance(s, str) and s in ("OPTIONAL", "TUPLE", "AUX", "EXTRA", "ARGS"):
            where = s
            i += 1
            if s in ("TUPLE", "ARGS"):
                tup = True
            continue
        if where == "required":
            req += 1
        elif where == "OPTIONAL":
            opt += 1
        i += 1
    return (req, opt, tup)


def _split_args(text):
    """The argument list of a DEFINE, given the text just past its '('."""
    depth, out = 1, []
    for ch in text:
        if ch in "(<[{":
            depth += 1
        elif ch in ")>]}":
            depth -= 1
            if depth == 0:
                return "".join(out)
        out.append(ch)
    return None


def _sig_from_source(argtext):
    """(required, optional, tuple?) from a DEFINE's argument list.

    AUX is excluded -- an RSUBR's DECL does not carry it -- and a default like
    (NOTF <>) is one argument, so count top-level items, not tokens."""
    req = opt = 0
    tup = False
    where = "required"
    i, n = 0, len(argtext)
    while i < n:
        c = argtext[i]
        if c.isspace():
            i += 1
            continue
        if c == '"':
            j = argtext.find('"', i + 1)
            if j < 0:
                break
            word = argtext[i + 1 : j]
            i = j + 1
            if word in (
                "OPTIONAL",
                "TUPLE",
                "AUX",
                "EXTRA",
                "ARGS",
                "BIND",
                "CALL",
                "NAME",
                "VALUE",
                "ACT",
            ):
                where = word
                if word in ("TUPLE", "ARGS"):
                    tup = True
            continue
        if c in "(<[{":  # a defaulted argument, or a nested form
            depth, j = 0, i
            while j < n:
                if argtext[j] in "(<[{":
                    depth += 1
                elif argtext[j] in ")>]}":
                    depth -= 1
                    if depth == 0:
                        break
                j += 1
            item, i = True, j + 1
        else:
            j = i
            # a '"' ENDS an atom: symana writes <DEFINE UNWIND-ANA (NOD RTYP"AUX"
            # ...)> with no space, and swallowing the marker counts every AUX
            # variable as a required argument.
            while j < n and not argtext[j].isspace() and argtext[j] not in '(<[{"':
                j += 1
            item, i = True, j
        if item:
            if where == "required":
                req += 1
            elif where == "OPTIONAL":
                opt += 1
            elif where in ("TUPLE", "ARGS"):
                tup = True
    return (req, opt, tup)


def our_sources():
    """{name: (signature, file)} over every DEFINE in the compiler tree."""
    out = {}
    for f in sorted(os.listdir(CDIR)):
        if not f.endswith(".mud"):
            continue
        txt = open(os.path.join(CDIR, f), encoding="latin-1", errors="replace").read()
        for m in _DEFINE.finditer(txt):
            name = m.group(1)
            args = _split_args(txt[m.end() :])
            if args is None:
                continue
            out.setdefault(name, (_sig_from_source(args), f[:-4]))
    return out


def main():
    ref, loaded, total, failed = load_reference()
    ours = our_sources()
    print("MIT reference: %d/%d fbins loaded, %d compiled names" % (loaded, total, len(ref)))
    for m in sorted(failed):
        print("    did not load: %-9s %s" % (m, failed[m]))
    print(
        "our sources  : %d DEFINEs over %d files\n"
        % (len(ours), len({v[1] for v in ours.values()}))
    )

    missing = sorted(set(ref) - set(ours))
    print("IN MIT'S BINARIES, DEFINED NOWHERE IN OUR SOURCE (%d):" % len(missing))
    for i in range(0, len(missing), 5):
        print("    " + "  ".join("%-19s" % n for n in missing[i : i + 5]))

    both = sorted(set(ref) & set(ours))
    bad = []
    for nm in both:
        want, (got, where) = ref[nm], ours[nm]
        if want is None or want == got:
            continue
        bad.append((nm, where, want, got))
    print("\nSIGNATURE MISMATCHES (%d of %d shared names):" % (len(bad), len(both)))
    print("    %-22s %-9s %-22s %s" % ("name", "our file", "MIT (req,opt,tuple)", "ours"))
    for nm, where, want, got in bad:
        print("    %-22s %-9s %-22s %s" % (nm, where, want, got))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
