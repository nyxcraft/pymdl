#!/usr/bin/env python3
"""Decode a TOPS-20 ANSI-ASCII transport file into 36-bit words.

The ~/muddle/lcml files (mdl104/105/106.exe, madadv.save, agc.mud104 --
Alderson's UChicago-lineage set, see lcml/README.md) travel in the standard
five-bytes-per-word encoding: each 36-bit word is five ASCII bytes whose low
seven bits carry word bits 0-34 in order, with bit 35 riding as the HIGH bit
of the FIFTH byte.  Verified against the README's own word counts (every
file divides by five exactly) and against structure: mdl105.exe decodes to
001776000011 at word 0 -- the TOPS-20 EXE directory-section header, LH 1776
with its length in the RH.

    ansi_decode.py FILE            octal word dump to stdout
    ansi_decode.py FILE OUT.BIN    packed big-endian 8-bytes-per-word file

As a module: `words(path)` returns the words as a list of ints.
"""

import sys


def words(path):
    raw = open(path, "rb").read()
    out = []
    for i in range(0, len(raw) - 4, 5):
        b = raw[i : i + 5]
        w = 0
        for j in range(5):
            w = (w << 7) | (b[j] & 0x7F)
        out.append((w << 1) | ((b[4] >> 7) & 1))
    return out


def main(argv):
    if len(argv) < 2:
        sys.exit(__doc__)
    ws = words(argv[1])
    if len(argv) > 2:
        with open(argv[2], "wb") as f:
            for w in ws:
                f.write(w.to_bytes(8, "big"))
        print("%d words -> %s" % (len(ws), argv[2]))
    else:
        try:
            for a, w in enumerate(ws):
                print("%06o: %012o" % (a, w))
        except BrokenPipeError:  # `| head` is a normal way to use this
            pass


if __name__ == "__main__":
    main(sys.argv)
