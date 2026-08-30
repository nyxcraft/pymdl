#!/usr/bin/env python3
"""Materialize an era MDL <SAVE> file's state into a pymdl interpreter.

The mapping lane's phase proper, built on mdlsave_probe's proven layouts
(fast-save format, 440015 atom signature, LOCI chain, four-word global
slots).  INCREMENT 1: the save's atoms intern onto a dedicated MADADV
oblist in a Tenex-personality interpreter, and every FIX-typed global
(type code 1) is SETGed -- 187 of them in madadv.save, MUDDLE 104 and
SCORE-MAX 500 among them -- so pymdl can answer questions about the 1978
state through its own GVAL machinery.  Structured values (the type-14x
game NEWTYPEs, strings, lists) are counted and deferred: each will land
with its own verification, and the endgame -- full RESTORE -- also needs
the EXE's pure high segment married in, as the era's GET+RESTORE did.

    PYTHONPATH=src python3 tools/mdlsave_load.py   # self-verifying demo
"""

import sys

sys.path.insert(0, __file__.rsplit("/", 1)[0])
from ansi_decode import words

SAVE = "/home/su-nkisseberth/muddle/lcml/madadv.save"


def read_save(path=SAVE):
    img = words(path)
    partop = img[4] & 0o777777

    def core(a):
        return img[16 + (a - 0o20)] if 0o20 <= a < partop else 0

    return core, partop


def fix_globals(core, partop):
    """(name, value) for every FIX-typed global, back-pointer verified."""
    out = []
    for a in range(0o6000, partop - 1):
        if (core(a) >> 18) != 0o440015:
            continue
        n = (core(a + 1) >> 18) & 0o377777
        bot = a + 2 - n
        if n < 6 or bot < 0o6000:
            continue
        vt = core(bot)
        if (vt >> 18) != 0o34 or (vt & 0o777777) != 0:
            continue
        slot = core(bot + 1) & 0o777777
        if (core(slot - 1) & 0o777777) != bot:
            continue  # the slot's back-pointer must name this atom
        if (core(slot) >> 18) != 0o1:
            continue
        name = []
        for x in range(bot + 3, a):
            w = core(x)
            for s in range(29, -1, -7):
                c = (w >> s) & 0x7F
                if c == 0:
                    break
                name.append(chr(c) if 32 <= c < 127 else "?")
            else:
                continue
            break
        v = core(slot + 1)
        out.append(("".join(name), v if v < (1 << 35) else v - (1 << 36)))
    return out


def load(interp, oblist="MADADV", path=SAVE):
    """Intern the save's FIX globals on `oblist`; return the count."""
    from pymdl import types as T

    core, partop = read_save(path)
    pairs = fix_globals(core, partop)
    for name, v in pairs:
        if name:
            interp.setg(name, T.Fix(v), oblist)
    return len(pairs)


def main():
    sys.path.insert(0, __file__.rsplit("/", 2)[0] + "/src")
    import io

    import pymdl

    ip = pymdl.new_interpreter(os_name="TENEX")
    ip.out = io.StringIO()
    n = load(ip)
    print("materialized %d FIX globals onto the MADADV oblist" % n)
    for probe, want in (("MUDDLE", 104), ("SCORE-MAX", 500), ("OBJSVLN", 3600)):
        got = ip.gval(probe, "MADADV").value
        print(
            "  <GVAL %s!-MADADV> = %d  %s" % (probe, got, "OK" if got == want else "WANT %d" % want)
        )


if __name__ == "__main__":
    main()
