#!/usr/bin/env python3
"""Structural probe for an era MDL <SAVE> file (ITS 55 or Tenex 104/105).

The format is MDL's own, not the OS's: the launcher in zork.exe GETs only
mdl104.exe and hands madadv.save to MDL, whose RESTORE reads what SAVE
wrote.  The writer is mudsys save.mcr159 (SAVEON:), and the header it
emits, verified against ~/muddle/lcml/madadv.save (decode the lcml
transport with tools/ansi_decode.py first, or pass --a36 here):

    word 0   MUDSTR+2 -- a word of the version STRING, rubouts as spaces
             (madadv.save: ASCII7 "104 A", from "MUDDLE 104 APR..." --
             RESTORE compares this against the running interpreter)
    word 1   P.TOP    -- top of core (madadv.save: 0,,442000)
    word 2   0 for a slow save (the fast path writes nothing here)
    word 3   VECTOP   -- core requirement (madadv.save: 0,,420603)
    word 4+  the saved core image (madadv.save continues 0,,422000 then
             raw interpreter/heap words; the BLT/JRST-looking words early
             on are SAVED CODE, not file structure)

Mapping the body into pymdl structures is the Tenex arc's phase-3 work;
this tool is the recon instrument for it.

    mdlsave_probe.py [--a36] FILE
"""

import sys


def a7(w):
    out = []
    for s in range(29, -1, -7):
        c = (w >> s) & 0x7F
        out.append(chr(c) if 32 <= c < 127 else ".")
    return "".join(out)


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    if "--a36" in argv:
        sys.path.insert(0, __file__.rsplit("/", 1)[0])
        from ansi_decode import words as _w

        w = _w(args[0])
    else:
        raw = open(args[0], "rb").read()
        w = [int.from_bytes(raw[i : i + 8], "big") for i in range(0, len(raw), 8)]
    print("words: %d (%.1f pages)" % (len(w), len(w) / 512.0))
    print("version word : %012o  %r" % (w[0], a7(w[0])))
    print("P.TOP        : %012o" % w[1])
    print("save mode    : %s" % ("slow (word 2 = 0)" if w[2] == 0 else "fast? %012o" % w[2]))
    print("VECTOP       : %012o" % w[3])
    for i in range(4, 12):
        print("body %03o     : %012o  %r" % (i, w[i], a7(w[i])))


if __name__ == "__main__":
    main(sys.argv)
