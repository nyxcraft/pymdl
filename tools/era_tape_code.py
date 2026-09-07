"""MIT's own compiled machine words, per function, straight off the tape.

For most of this project the only byte-level oracle has been ecomp on apsim:
hand it OUR source, diff its output against ours.  That holds the source fixed,
which is what makes it a clean ENGINE test -- but it can never say anything
about the tape binaries themselves, and those are the only artifact where MIT's
compiler compiled MIT's source in MIT's environment.

The record used to claim those binaries were unreadable -- "the machine words
live in the pure database and do not resolve in a bare image".  That is wrong.
They resolve, and this file is the proof:

  * an FBIN keeps NO code.  Its RSUBR's first slot is a read-time
    %<PCODE "2PEEPH" 0>, and every entry is a separate
    <SETG name %<RSUBR-ENTRY '[parent name #DECL ...] offset>>
    -- a name and an OFFSET into a pure-code block.
  * the block lives in MUDSAV;SAV FILE, and 9006255/mudsav/sav.file SURVIVED:
    1,949,690 words, 353 blocks, holding every block the 9006255 fbins name.
  * so (block, offset) per function is recoverable, and the words are real:
    2PEEPH+2332 opens PUSH TP,0(AB) / PUSH TP,1(AB) and reaches JRST 703120,
    the identical words our compiler emits for a two-argument entry.

WHAT THIS IS NOT.  A pure block is a whole GROUP-GLUEd package (ch6), not a
vector per function: 2PEEPH is 5120 words holding 71 entries, and M points at
the BLOCK base, where our per-function compile points it at the FUNCTION base.
So M-relative fields do not line up, and a word-for-word diff against a
per-function compile is not the comparison you want without accounting for it.
`era_tape_diff.py` is where that accounting lives; this file only recovers the
words and says honestly where each function starts and stops.

EXTENTS ARE INFERRED, and that limit is real.  An offset says where a function
BEGINS; nothing in the fbin says where it ends.  The extent here is "up to the
next entry by offset", which is an UPPER BOUND -- constants, padding and the
package's shared tail can sit inside it.  A length that matches ours exactly is
evidence; a length that does not is a lead, not a defect.

MEASURED 2026-09-07: on EITHER MDL 55 tape every one of the 48 compiler modules
has a recoverable block -- 1136 functions, 196,608 words of MIT machine code.

WHICH TAPE MATTERS, for eleven modules.  37 of the 48 fbins are byte-identical
between 7005458 and 9006255; these eleven are not, and neither are their pure
blocks:

    bittst  buildl  cacs  chkdcl  codgen  comsub
    mapgen  newrep  spcgen  strgen  varana

9006255 generally carries the later build -- the block name's leading digit is
a build counter, and it is higher there (3CACS vs 1CACS, 2CHKDCL vs CHKDCL,
3STRGEN vs STRGEN, 11MAPG vs 3MAPGEN).  codgen is the one to watch: 7005458's
fbin names 1CODGEN and 9006255's names CODGEN, and 9006255's SAV file holds
BOTH, so asking for the wrong one silently succeeds.

Our compil tree is 7005458/xcompi for 10 of those 11, which is why the default
here is 7005458.  peeph -- the module the first measurements used -- is in the
identical 37, so its numbers do not depend on the choice.

    python tools/era_tape_code.py peeph              one module
    python tools/era_tape_code.py --tape 9006255 cacs
    python tools/era_tape_code.py --list             every module with a block
"""

import argparse
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

CORPUS = os.path.expanduser("~/mdl-1971-1987/mdl")

# 7005458, not 9006255, and the choice is load-bearing.  Both MDL 55 tapes
# carry all 48 fbins and a SAV file that resolves every one of them, and 37 of
# the 48 fbins are byte-identical between them -- but ELEVEN differ, and for
# every one of those the pure block differs too, 9006255 generally carrying the
# LATER build (3CACS vs 1CACS, 2CHKDCL vs CHKDCL, 3STRGEN vs STRGEN,
# 11MAPG vs 3MAPGEN, 2BITTST vs BITTST, 3COMSUB vs 1COMSUB, 2BUILDL vs
# 1BUILDL).  Our compil tree is 7005458/xcompi for 10 of those 11, so pairing
# it with 9006255's binaries compares our source against a build it cannot have
# produced.  Same-tape is not proof that xcompi built ncompi -- nothing here is
# -- but it is the only pairing that is not knowingly wrong.
DEFAULT_TAPE = "7005458"


def _sav_words(path):
    from pymdl import its36

    with open(path, "rb") as fh:
        return its36.decode(fh.read())


def _sixbit(name):
    t = 0
    for c in name.upper().ljust(6)[:6]:
        t = (t << 6) | ((ord(c) - 0o40) & 0o77)
    return t


def _unsixbit(w):
    return "".join(chr(((w >> (6 * i)) & 0o77) + 0o40) for i in range(5, -1, -1)).rstrip()


def sav_directory(words):
    """[(name, nwords, start-word)] for every block in a SAV file.

    Layout is DBMAIN's own (newlf.mud LOAD-DIRECTORY/SRCH-DIR): word 0 is the
    count of directory pages, words 1..n their page numbers; each directory
    page is a count word then (sixbit-name, info) pairs, info packing
    length(7 bits at 28) | version(10 at 18) | start-block(18), both in
    1024-word blocks.
    """
    out = []
    for d in range(1, (words[0] & 0o777777) + 1):
        base = (words[d] & 0o777777) * 1024
        if base >= len(words):
            continue
        cnt = words[base] & 0o777777
        for i in range(base + 1, min(base + 1 + cnt, len(words) - 1), 2):
            if words[i]:
                info = words[i + 1]
                out.append(
                    (_unsixbit(words[i]), ((info >> 28) & 0x7F) * 1024, (info & 0o777777) * 1024)
                )
    return out


def sav_block(words, name):
    """The pure-code block `name`, as a list of 36-bit words, or None.

    Last entry wins, exactly as s_sav_block does -- that is the highest
    release of a name that appears more than once.
    """
    target, hit = _sixbit(name), None
    for nm, n, start in sav_directory(words):
        if _sixbit(nm) == target:
            hit = (n, start)
    if hit is None:
        return None
    n, start = hit
    return words[start : start + min(n, len(words) - start)]


def _balanced(text, i, open_ch, close_ch):
    """End index (exclusive) of the bracketed run starting at text[i]."""
    depth = 0
    while i < len(text):
        if text[i] == open_ch:
            depth += 1
        elif text[i] == close_ch:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return -1


_PCODE = re.compile(r'<PCODE!?-?\s+"([^"]*)"')
_RS = re.compile(r"%<RSUBR!?-?\s+'\[")
_RSE = re.compile(r"%<RSUBR-ENTRY!?-?\s+'\[")


def fbin_entries(text):
    """(pcode-name, [(function, offset)]) parsed out of an FBIN's text.

    The parent RSUBR's own offset is the one inside its %<PCODE ...>; every
    other function is an RSUBR-ENTRY whose offset trails the bracketed
    [parent name #DECL ...].  A #DECL can contain ']', so the bracket run is
    scanned balanced rather than matched with a regex.
    """
    m = _PCODE.search(text)
    pcode = m.group(1) if m else None
    out = []

    for m in _RS.finditer(text):
        b = text.index("[", m.start())
        end = _balanced(text, b, "[", "]")
        if end < 0:
            continue
        inner = text[b + 1 : end - 1]
        off = re.search(r"<PCODE!?-?\s+\"[^\"]*\"\s+(\d+)\s*>", inner)
        nm = re.search(r">\s*([^\s\]]+)", inner)
        if off and nm:
            out.append((nm.group(1), int(off.group(1))))

    for m in _RSE.finditer(text):
        b = text.index("[", m.start())
        end = _balanced(text, b, "[", "]")
        if end < 0:
            continue
        inner = text[b + 1 : end - 1].split()
        tail = re.match(r"\s*(\d+)", text[end:])
        if len(inner) >= 2 and tail:
            out.append((inner[1], int(tail.group(1))))
    return pcode, out


def module_functions(module, tape=DEFAULT_TAPE, sav=None):
    """[(function, offset, extent-upper-bound, [words])] for one module.

    The extent is up to the next function BY OFFSET, or the end of the block
    -- an upper bound, not a measured length; see the module docstring.
    """
    fb = os.path.join(CORPUS, tape, "ncompi", module + ".fbin")
    if not os.path.isfile(fb):
        return None, "no %s.fbin on tape %s" % (module, tape)
    with open(fb, encoding="latin-1", errors="replace") as fh:
        pcode, ents = fbin_entries(fh.read())
    if not pcode:
        return None, "%s.fbin names no PCODE block" % module
    if sav is None:
        sav = _sav_words(os.path.join(CORPUS, tape, "mudsav", "sav.file"))
    blk = sav_block(sav, pcode)
    if blk is None:
        return None, "block %s is not in the SAV file" % pcode
    ents = sorted(set(ents), key=lambda e: e[1])
    rows = []
    for i, (nm, off) in enumerate(ents):
        end = ents[i + 1][1] if i + 1 < len(ents) else len(blk)
        rows.append((nm, off, end - off, blk[off:end]))
    return (pcode, len(blk), rows), None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("modules", nargs="*")
    ap.add_argument("--tape", default=DEFAULT_TAPE)
    ap.add_argument("--list", action="store_true", help="every module with a recoverable block")
    a = ap.parse_args()

    savp = os.path.join(CORPUS, a.tape, "mudsav", "sav.file")
    if not os.path.isfile(savp):
        sys.exit("no SAV file on tape %s (%s)" % (a.tape, savp))
    sav = _sav_words(savp)

    if a.list:
        d = os.path.join(CORPUS, a.tape, "ncompi")
        names = sorted(f[:-5] for f in os.listdir(d) if f.endswith(".fbin"))
        have = miss = 0
        for mod in names:
            got, err = module_functions(mod, a.tape, sav)
            if got:
                have += 1
                print("  %-10s %-8s %6d words  %3d functions" % (mod, got[0], got[1], len(got[2])))
            else:
                miss += 1
                print("  %-10s -- %s" % (mod, err))
        print("\n%d module(s) recoverable, %d not, on tape %s" % (have, miss, a.tape))
        return

    for mod in a.modules or ["peeph"]:
        got, err = module_functions(mod, a.tape, sav)
        if not got:
            print("%s: %s" % (mod, err))
            continue
        pcode, nblk, rows = got
        print("%s -> block %s, %d words, %d functions" % (mod, pcode, nblk, len(rows)))
        for nm, off, ext, words in rows:
            nz = sum(1 for w in words if w)
            print("  %-22s @%-6d %5d words (%d nonzero)" % (nm, off, ext, nz))


if __name__ == "__main__":
    main()
