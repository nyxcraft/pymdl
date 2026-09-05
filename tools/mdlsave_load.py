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


def global_slots(core, partop):
    """(name, type-code, slot-addr) for every global, back-pointer
    verified at its four-word slot."""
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
        if name:
            yield "".join(name), core(slot) >> 18, slot


def fix_globals(core, partop):
    """(name, value) for every FIX-typed global (type code 1)."""
    out = []
    for name, ty, slot in global_slots(core, partop):
        if ty == 0o1:
            v = core(slot + 1)
            out.append((name, v if v < (1 << 35) else v - (1 << 36)))
    return out


def string_globals(core, partop):
    """(name, text) for every STRING-typed global (type code 046): the
    type word's RH is the length, the value a 010700 byte pointer whose
    text begins ONE WORD PAST its address (the ILDB-before rule)."""
    out = []
    for name, ty, slot in global_slots(core, partop):
        if ty != 0o46:
            continue
        ln = core(slot) & 0o777777
        addr = (core(slot + 1) & 0o777777) + 1
        chars, x = [], addr
        while len(chars) < ln:
            w = core(x)
            for s in range(29, -1, -7):
                if len(chars) >= ln:
                    break
                chars.append(chr((w >> s) & 0x7F))
            x += 1
        out.append((name, "".join(chars)))
    return out


def game_types(core, partop):
    """{type-code: era name} from the atoms themselves: an ATOM that IS a
    TYPE carries the code in its dope word's valid-type field (appendix
    1).  madadv.save answers the complete game vocabulary -- 127 ROOM,
    142 OBJECT, 124 DOOR, 145 NEXIT, 123 CEXIT, 126 EXIT, 125 DIRECTION,
    134 ADV (the adventurer), 136 VERB, 144 ADJECTIVE, 143 OFFSET (which
    corrects an earlier reading: the small "handles" in vocabulary gvals
    are era OFFSETs, appendix 1's index-in-the-right-half) -- with 024
    OBLIST as the interpreter-type sanity anchor.
    """
    found = {}
    for a in range(0o6000, partop - 1):
        if (core(a) >> 18) != 0o440015:
            continue
        n = (core(a + 1) >> 18) & 0o377777
        bot = a + 2 - n
        if n < 6 or bot < 0o6000:
            continue
        vt = core(a) & 0o777
        if not (core(a) & 0o777777):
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
        found.setdefault(vt, "".join(name))
    return found


def rooms(core, partop):
    """[(name, exits)] for every room on ,ROOMS, exits as
    (direction, kind-code, payload) triples -- the probe's walk, kept
    data-shaped for materialization."""

    def pname(bot):
        for a in range(bot + 3, bot + 60):
            if (core(a) >> 18) == 0o440015:
                out = []
                for x in range(bot + 3, a):
                    w = core(x)
                    for sft in range(29, -1, -7):
                        c = (w >> sft) & 0x7F
                        if c == 0:
                            return "".join(out)
                        out.append(chr(c) if 32 <= c < 127 else "?")
                return "".join(out)
        return "?"

    def stringv(t, v):
        n = t & 0o777777
        out, x = [], (v & 0o777777) + 1
        while len(out) < n:
            w = core(x)
            for sft in range(29, -1, -7):
                if len(out) >= n:
                    break
                out.append(chr((w >> sft) & 0x7F))
            x += 1
        return "".join(out)

    head = None
    for name, ty, slot in global_slots(core, partop):
        if name == "ROOMS" and ty == 0o13:
            head = core(slot + 1) & 0o777777
            break
    out = []
    p = head or 0
    while p and len(out) < 400:
        t, v = core(p), core(p + 1)
        rec = v & 0o777777
        nm = stringv(core(rec + 4), core(rec + 5))
        exits = []
        et, ev = core(rec + 6), core(rec + 7)
        if (et >> 18) & 0o777 == 0o126:
            base = ev & 0o777777
            n = 0o1000000 - (ev >> 18)
            i = 0
            while i + 3 < n + 1 and i < 40:
                dt, dv = core(base + i), core(base + i + 1)
                xt, xv = core(base + i + 2), core(base + i + 3)
                if (dt >> 18) & 0o777 != 0o47:
                    break
                d = pname(dv & 0o777777)
                kind = (xt >> 18) & 0o777
                if kind == 0o127:
                    exits.append(
                        (d, kind, stringv(core((xv & 0o777777) + 4), core((xv & 0o777777) + 5)))
                    )
                elif kind == 0o145:
                    exits.append((d, kind, stringv(xt, xv)))
                else:
                    exits.append((d, kind, None))
                i += 4
        out.append((nm, exits))
        p = t & 0o777777
    return out


def load(interp, oblist="MADADV", path=SAVE):
    """Intern the save's FIX globals on `oblist`; return the count."""
    from pymdl import types as T

    core, partop = read_save(path)
    fixes = fix_globals(core, partop)
    for name, v in fixes:
        interp.setg(name, T.Fix(v), oblist)
    strs = string_globals(core, partop)
    for name, txt in strs:
        interp.setg(name, T.String(txt), oblist)
    # the map, live AND WEARING ITS ERA TYPES: the game's NEWTYPEs
    # register under the names the save itself supplied (game_types), on
    # the era's own primtypes -- ROOM and EXIT are PRIMTYPE VECTOR, NEXIT
    # is PRIMTYPE STRING (the 145 pair is string-shaped in the image).
    # ,ROOMS!-MADADV is then a LIST of #ROOM [name-STRING exit-#EXIT...]
    # with each exit [direction kind payload].
    for tname, prim in (("ROOM", "VECTOR"), ("EXIT", "VECTOR"), ("NEXIT", "STRING")):
        interp.newtypes.setdefault(tname, prim)
    rl = []
    for nm, exits in rooms(core, partop):
        ev = []
        for d, k, pl in exits:
            if pl is not None and k == 0o145:
                payload = T.String(pl)
                payload.type_name = "NEXIT"
            elif pl is not None:
                payload = T.String(pl)
            else:
                payload = T.False_()
            x = T.Vector([T.String(d), T.Fix(k), payload])
            x.type_name = "EXIT"
            ev.append(x)
        r = T.Vector([T.String(nm), T.Vector(ev)])
        r.type_name = "ROOM"
        rl.append(r)
    interp.setg("ROOMS", T.List(rl), oblist)
    return len(fixes), len(strs), len(rl)


def main():
    sys.path.insert(0, __file__.rsplit("/", 2)[0] + "/src")
    import io

    import pymdl

    ip = pymdl.new_interpreter(os_name="TENEX")
    ip.out = io.StringIO()
    nf, ns, nr = load(ip)
    from mdlsave_load import game_types
    from mdlsave_load import read_save as _rs

    c2, p2 = _rs()
    types = game_types(c2, p2)
    print(
        "game types named: %d (127=%s 142=%s 143=%s 145=%s)"
        % (len(types), types.get(0o127), types.get(0o142), types.get(0o143), types.get(0o145))
    )
    print(
        "materialized %d FIX, %d STRING globals and %d rooms onto the MADADV oblist" % (nf, ns, nr)
    )
    r = ip.gval("ROOMS", "MADADV")
    import pymdl

    ip.setg("R", r)
    from pymdl.printer import unparse

    print("  <LENGTH ,R> =", unparse(pymdl.evaluate_str("<LENGTH ,R>", ip)))
    print("  first room  =", unparse(pymdl.evaluate_str("<1 <1 ,R>>", ip)))
    print("  its TYPE    =", unparse(pymdl.evaluate_str("<TYPE <1 ,R>>", ip)))
    print("  an exit     =", unparse(pymdl.evaluate_str("<2 <177 ,R>>", ip))[:90])
    print("  exit TYPE   =", unparse(pymdl.evaluate_str("<TYPE <1 <2 <177 ,R>>>>", ip)))
    for probe, want in (("MUDDLE", 104), ("SCORE-MAX", 500), ("OBJSVLN", 3600)):
        got = ip.gval(probe, "MADADV").value
        print(
            "  <GVAL %s!-MADADV> = %d  %s" % (probe, got, "OK" if got == want else "WANT %d" % want)
        )
    for probe, want in (
        ("PANELBROKE", "The panel is not that easily destroyed."),
        ("DEV", "DSK"),
    ):
        got = ip.gval(probe, "MADADV").value
        print("  <GVAL %s!-MADADV> = %r  %s" % (probe, got, "OK" if got == want else "MISMATCH"))


if __name__ == "__main__":
    main()
