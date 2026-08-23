"""Which ITS .CALL names the corpus binaries use, and which are reachable.

The corpus sweep LOADED all 749
unique binaries and none stopped on an unbridged .CALL -- but a load never
runs the code, so that said nothing about the call sites themselves.  They
are readable statically: an ITS .CALL site is

    .CALL [ SETZ ? SIXBIT /NAME/ ? args... ]

so the block's word 0 is SETZ (400000,,0) and word 1 is the SIXBIT name.
That turns "an untried binary might need an unbridged call" from an
open-ended worry into a finite list.

    python3 tools/probes/callscan.py               # the names, by frequency
    python3 tools/probes/callscan.py --blocks F    # dump F's blocks, decoded

Argument words decode per its/src/sysen2/name.559: bit 400000 in the left
half is LAST, and the field at 7000 holds CIMM (1000: the right half IS the
value), CRET (2000: deliver the result here), CERR (3000: the error code).
Anything else is an ordinary effective-address spec -- index field, indirect
bit, address -- which is the shape `pymdl.pdp10._CallArg` has to resolve.
"""
import collections
import os
import sys

sys.path.insert(0, os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "..", "..", "src"))
from pymdl import its36                                    # noqa: E402

ROOT = os.path.expanduser("~/mdl-1971-1987/mdl")
# The sweep's data, beside its consumer.  (It used to sit in docs/reports and
# be reached by an absolute ~/pymdl path -- which is not a path a checkout can
# rely on.)  It records the status of all 749 unique .nbin/.fbin in the
# archive, deduplicated by content from 1619 files: 470 load clean, ~264 want
# companion packages absent from their own tree, 2 QUIT at load as the era
# does, 10 stop at machine level without their libraries, 1 names a diagnostic
# -- and ZERO stop on an unbridged interpreter service or .CALL.
TSV = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                   "corpus-binary-sweep.tsv")
SETZ = 0o400000000000
W18 = (1 << 18) - 1


def sixbit(w):
    return "".join(chr(((w >> (30 - 6 * k)) & 0o77) + 0o40) for k in range(6))


def plausible(s):
    """A SIXBIT system-call name: alphanumeric, then trailing blanks only."""
    t = s.rstrip()
    return (2 <= len(t) <= 6 and t == s[:len(t)] and t[0].isalpha()
            and all(c.isalnum() or c == "." for c in t))


def blocks(words):
    """Every (index, name, argument words) the file holds."""
    for i, w in enumerate(words):
        if w != SETZ or i + 1 >= len(words):
            continue
        s = sixbit(words[i + 1])
        if not plausible(s):
            continue
        args = []
        for k in range(i + 2, min(i + 20, len(words))):
            args.append(words[k])
            if (words[k] >> 18) & 0o400000:
                break
        yield i, s.rstrip(), args


def flags(w):
    lh, out = w >> 18, []
    if lh & 0o400000:
        out.append("LAST")
    out.append({0o1000: "CIMM", 0o2000: "CRET", 0o3000: "CERR",
                0o4000: "CTL", 0o5000: "CTLI"}.get(lh & 0o7000, "addr"))
    if lh & 0o17:
        out.append("X=%o" % (lh & 0o17))
    if lh & 0o20:
        out.append("@")
    return ",".join(out)


def corpus():
    if not os.path.exists(TSV):
        return []
    rows = []
    for line in open(TSV):
        p = line.rstrip("\n").split("\t")
        if p and p[0] and os.path.exists(os.path.join(ROOT, p[0])):
            rows.append((p[0], p[1] if len(p) > 1 else ""))
    return rows


def main(argv):
    if len(argv) > 1 and argv[0] == "--blocks":
        w = its36.decode(open(os.path.join(ROOT, argv[1]), "rb").read())
        for at, name, args in blocks(w):
            print("block @%d  %s" % (at, name))
            for a in args:
                print("    %06o,,%06o   %s" % (a >> 18, a & W18, flags(a)))
        return
    holders = collections.defaultdict(set)     # name -> binaries holding it
    reachable = collections.defaultdict(set)   # name -> LOAD-OK ones of those
    sites, withsites = 0, set()
    for rel, status in corpus():
        w = its36.decode(open(os.path.join(ROOT, rel), "rb").read())
        n = sum(1 for x in w if (x >> 27) == 0o043)
        if not n:
            continue
        sites += n
        withsites.add(rel)
        for _, name, _a in blocks(w):
            holders[name].add(rel)
            if status == "LOAD-OK":
                reachable[name].add(rel)
    named = {r for s in holders.values() for r in s}
    print("%d .CALL sites in %d binaries; %d distinct names, named in %d of "
          "them" % (sites, len(withsites), len(holders), len(named)))
    print("%d binaries hold a site whose block this scan did not decode"
          % len(withsites - named))
    print("\n%-10s %8s %8s   %s"
          % ("name", "binaries", "LOAD-OK", "example"))
    for name, who in sorted(holders.items(),
                            key=lambda kv: (-len(kv[1]), kv[0])):
        print("%-10s %8d %8d   %s"
              % (name, len(who), len(reachable[name]), sorted(who)[0]))


if __name__ == "__main__":
    main(sys.argv[1:])
