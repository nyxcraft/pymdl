#!/usr/bin/env python3
"""Structural probe for an era MDL <SAVE> file (ITS 55 or Tenex/TOPS-20
104/105).

The format is MDL's own, not the OS's: the launcher in zork.exe GETs only
mdl104.exe and hands madadv.save to MDL, whose RESTORE reads what SAVE
wrote.  madadv.save is a FAST save -- the bare 0 at word 2 is written only
on the fast path (save.mcr's `MOVEI A,0 / SKIPE flag / PUSHJ WRDOUT`:
the slow path SKIPS it), a reading that flipped this tool once: the slow
path's chunk/checksum walker parsed one phantom chunk out of raw core
before the sizes gave the truth.

TOPS-20 FAST SAVE LAYOUT (verified to the word on madadv.save):

    word 0      MUDSTR+2, a word of the version STRING ("104 " here);
                RESTORE compares it against the running interpreter
    word 1      P.TOP                  (madadv: 442000)
    word 2      0 -- the fast marker
    word 3      VECTOP                 (madadv: 420603)
    word 4      PARTOP rounded up to a page (madadv: 422000)
    word 5      the saved push-down pointer P (madadv: 777117,,47053,
                an AOBJN-form -n,,addr)
    words 6-15  core words 6..17 ("make page boundaries win")
    word 16..   core [20, word4) VERBATIM -- for madadv, 422000-20 =
                140272 words, exactly the file remainder: the size
                equation is the format's proof

Mapping the image's GC space into pymdl structures is the Tenex arc's
phase-3 proper; this tool is its recon instrument.

OBJECT-RECORD FACTS VERIFIED SO FAR (SWORD's record at 273501, reached
through its type-142 second atom): nine TYPE/value pairs; the type-043
elements are counting pointers to blocks of one-word ATOM pointers --
SWORD's first holds SWORD, ORCRIST, GLAMDRING, BLADE and its second
ELVISH, the synonym and adjective vocabularies -- the type-046 STRING
carries (length in the type word's RH, byte pointer with 010700 in the
left half pointing ONE BYTE BEFORE, ILDB semantics: "sword" reads at
word+1, lowercase); type-143 is the object's own PRIMTYPE-WORD handle,
self-referencing; type-001 a flags FIX.  Type codes pinned so far:
001 FIX, 034 LOCI, 046 STRING, 047 ATOM (as a pair type; 015 is the
ATOM's own dope/storage code, form 440015), 142/143 the game's object
types, 127 its ROOM type, 025 VECTOR.

THE RECORD'S LAST TWO ELEMENTS DECODED (2026-08-29): the type-025
element is the PROPERTY VECTOR, alternating (ATOM indicator, value)
pairs whose indicators are the documented MDL-Zork slots -- SWORD
carries ODESCO "On hooks above the mantelpiece hangs an...", ODESC1
"There is an elvish sword here.", OSIZE 30, OFMSGS, OTVAL 0 -- and the
type-127 element is the object's LOCATION: the containing ROOM record,
which opens with an LROOM indicator, names itself with a STRING
("Living Room"), carries its own handle (141, equal to LIVING-ROOM's
global value: the graph cross-verifies), a flags FIX and pointers to
exits and contents.  Objects link rooms, rooms name themselves, and
the 1978 prose is intact.

    mdlsave_probe.py [--a36] FILE [--strings] [--symbols SYMFILE]

--symbols decodes a DDT-style SQUOZE symbol file (mdl104.symbols: pairs of
flag-nibble+radix-40 name and value words) and cross-checks the anchors
against the image: core[VECTOP] must equal the file's own word 3 and
core[P.TOP] its word 1 -- both hold on madadv.save, with VECBOT = 6000
bounding vector space and MUDSTR at 751042 landing OUTSIDE the image,
because a fast save carries the impure low segment only; the high segment
is mdl104.exe's and RESTORE reunites them.
"""

import sys


def a7(w):
    out = []
    for s in range(29, -1, -7):
        c = (w >> s) & 0x7F
        out.append(chr(c) if 32 <= c < 127 else ".")
    return "".join(out)


def load(argv, args):
    if "--a36" in argv:
        sys.path.insert(0, __file__.rsplit("/", 1)[0])
        from ansi_decode import words as _w

        return _w(args[0])
    raw = open(args[0], "rb").read()
    return [int.from_bytes(raw[i : i + 8], "big") for i in range(0, len(raw), 8)]


SQ = "\0" + "0123456789" + "ABCDEFGHIJKLMNOPQRSTUVWXYZ" + ".$%"


def squoze(x):
    x &= (1 << 32) - 1
    out = []
    for _ in range(6):
        x, r = divmod(x, 40)
        out.append(SQ[r])
    return "".join(reversed(out)).strip("\0")


def read_symbols(path):
    """A DDT SQUOZE symbol file -> {name: value}; flag nibble 1 marks a
    defined symbol word, its value in the next word."""
    sys.path.insert(0, __file__.rsplit("/", 1)[0])
    from ansi_decode import words as _w

    sw = _w(path)
    table = {}
    i = 0
    while i + 1 < len(sw):
        a = sw[i]
        if (a >> 32) == 1 and a:
            table.setdefault(squoze(a), sw[i + 1] & 0o777777)
            i += 2
        else:
            i += 1
    return table


def main(argv):
    args = [a for a in argv[1:] if not a.startswith("--")]
    if not args:
        sys.exit(__doc__)
    w = load(argv, args)
    print("words: %d (%.1f pages)" % (len(w), len(w) / 512.0))
    print("version word : %012o  %r" % (w[0], a7(w[0])))
    print("P.TOP        : %012o" % w[1])
    fast = w[2] == 0
    print("save mode    : %s" % ("FAST (word 2 = 0)" if fast else "slow/chunked"))
    print("VECTOP       : %012o" % w[3])
    if not fast:
        print("(slow-save chunk walking not implemented; madadv is fast)")
        return
    partop = w[4] & 0o777777
    print("PARTOP page  : %012o" % w[4])
    print("saved P      : %012o" % w[5])
    span = partop - 0o20
    body = len(w) - 16
    print(
        "core [20,%o) : %d words; file remainder %d -- %s"
        % (partop, span, body, "EXACT" if span == body else "MISMATCH")
    )
    if "--strings" in argv:
        core = {a: w[16 + (a - 0o20)] for a in range(0o20, min(partop, 0o20 + body))}
        text = []
        for a in range(0o20, 0o20 + body):
            x = core.get(a, 0)
            for sft in range(29, -1, -7):
                c = (x >> sft) & 0x7F
                text.append(chr(c) if 32 <= c < 127 else "\x00")
        import re

        blob = "".join(text)
        for m in list(re.finditer(r"[ -~]{25,}", blob))[:20]:
            print("  %07o: %r" % (0o20 + m.start() // 5, m.group(0)[:90]))
    if "--atoms" in argv:
        # ATOM blocks self-identify: dope word 1's left half is
        # 440015 -- high bit, vector bit, and the 104's ATOM type code
        # 015 -- with the length (dope 2 LH) giving the block bottom and
        # the print name packed ASCII-7, five per word, NUL-padded, at
        # [bottom+3, dope1) after the value cell and OBLIST pointer
        # (appendix 1's layout, verified on OBLIST's own block at 46572).
        # madadv.save yields 2122 atoms this way, THIS-PROCESS through
        # TROLL and GRUE; ROOT is absent because pure atoms live in the
        # EXE's high segment (the transfer-vector case).
        def _cw(a):
            return w[16 + (a - 0o20)] if 0o20 <= a < partop else 0

        def _pname(bot, top):
            out = []
            for x in range(bot, top):
                v = _cw(x)
                for sft in range(29, -1, -7):
                    c = (v >> sft) & 0x7F
                    if c == 0:
                        return "".join(out)
                    out.append(chr(c) if 32 <= c < 127 else "?")
            return "".join(out)

        found = []
        for a in range(0o20, partop - 1):
            if (_cw(a) >> 18) == 0o440015:
                n = (_cw(a + 1) >> 18) & 0o377777
                bot = a + 2 - n
                if n >= 6 and bot >= 0o20:
                    nm = _pname(bot + 3, a)
                    if nm and all(32 < ord(c) < 127 for c in nm):
                        found.append((bot, nm))
        print("atoms: %d" % len(found))
        for bot, nm in found[: 40 if len(found) > 40 else len(found)]:
            print("  %06o %s" % (bot, nm))
    if "--gvals" in argv:
        # atom -> global value, the LOCI chain decoded: an atom's value
        # cell is (LOCI,,bindid) with bindid 0 for a global; its value
        # word is a counting pointer to a GLOBAL-STACK SLOT of four
        # words: [-n,,owning-atom] [type,,0] [value] [link].  The
        # back-pointer self-verifies every read.  Proven on ,MUDDLE:
        # type 1 (FIX), value 150 octal = 104 -- the save telling us its
        # own version through the object graph.  SWORD and LIVING-ROOM
        # answer type 143, a game NEWTYPE of PRIMTYPE WORD: DUNGEON's
        # objects are small handles, not pointers.
        def _cw(a):
            return w[16 + (a - 0o20)] if 0o20 <= a < partop else 0

        def _pn(bot, top):
            out = []
            for x in range(bot, top):
                v = _cw(x)
                for sft in range(29, -1, -7):
                    c = (v >> sft) & 0x7F
                    if c == 0:
                        return "".join(out)
                    out.append(chr(c) if 32 <= c < 127 else "?")
            return "".join(out)

        want = [a for a in argv[argv.index("--gvals") + 1 :] if not a.startswith("--")]
        shown = 0
        for a in range(0o20, partop - 1):
            if (_cw(a) >> 18) != 0o440015:
                continue
            n = (_cw(a + 1) >> 18) & 0o377777
            bot = a + 2 - n
            if n < 6 or bot < 0o20:
                continue
            nm = _pn(bot + 3, a)
            if want and nm not in want:
                continue
            vt, val = _cw(bot), _cw(bot + 1)
            if (vt >> 18) != 0o34 or (vt & 0o777777) != 0:
                continue  # not a global LOCI
            slot = val & 0o777777
            back = _cw(slot - 1) & 0o777777
            ok = back == bot
            print(
                "  %-20s type %03o value %012o%s"
                % (nm, _cw(slot) >> 18, _cw(slot + 1), "" if ok else "  BACKPTR MISMATCH")
            )
            shown += 1
            if not want and shown >= 25:
                break
    if "--rooms" in argv:
        # walk ,ROOMS -- a LIST (type 013: pairs of (type,,next)(value),
        # zero next terminating) of type-127 room records -- and render
        # each room's name and exits.  Exit kinds, all verified on the
        # Living Room: a bare 127 pair is an unconditional exit; 123 is a
        # CEXIT (flag ATOM, destination, refusal STRING: WEST is "Strange
        # Passage" under MAGIC-FLAG else "The door is nailed shut."); 124
        # a DEXIT (door object, both sides: the trap door joins Living
        # Room and Cellar).  Directions are ATOM (047) pairs.
        def _cw(a):
            return w[16 + (a - 0o20)] if 0o20 <= a < partop else 0

        def _pn(bot):
            for a in range(bot + 3, bot + 60):
                if (_cw(a) >> 18) == 0o440015:
                    out = []
                    for x in range(bot + 3, a):
                        v = _cw(x)
                        for sft in range(29, -1, -7):
                            c = (v >> sft) & 0x7F
                            if c == 0:
                                return "".join(out)
                            out.append(chr(c) if 32 <= c < 127 else "?")
                    return "".join(out) or "?"
            return "?"

        def _str(t, v):
            n = t & 0o777777
            out, x = [], (v & 0o777777) + 1
            while len(out) < n:
                vv = _cw(x)
                for sft in range(29, -1, -7):
                    if len(out) >= n:
                        break
                    out.append(chr((vv >> sft) & 0x7F))
                x += 1
            return "".join(out)

        def _rname(rec):
            return _str(_cw(rec + 4), _cw(rec + 5))

        def _exits(rec):
            t, v = _cw(rec + 6), _cw(rec + 7)
            if (t >> 18) & 0o777 != 0o126:
                return []
            base = v & 0o777777
            n = 0o1000000 - (v >> 18)
            out = []
            i = 0
            while i + 3 < n + 1 and i < 40:
                dt, dv = _cw(base + i), _cw(base + i + 1)
                et, ev = _cw(base + i + 2), _cw(base + i + 3)
                if (dt >> 18) & 0o777 != 0o47:
                    break
                d = _pn(dv & 0o777777)
                kind = (et >> 18) & 0o777
                tgt = ev & 0o777777
                if kind == 0o127:
                    out.append("%s -> %s" % (d, _rname(tgt)))
                elif kind == 0o123:
                    out.append(
                        "%s -> %s if %s else %r"
                        % (
                            d,
                            _rname(_cw(tgt + 3) & 0o777777),
                            _pn(_cw(tgt + 1) & 0o777777),
                            _str(_cw(tgt + 4), _cw(tgt + 5)),
                        )
                    )
                elif kind == 0o124:
                    # DEXIT: (142,,0)(door object)(127)(side one)(127)(side
                    # two) -- the door's NAME is its object record's own
                    # STRING element, not a string pair here
                    out.append(
                        "%s -> %s via %s"
                        % (
                            d,
                            _rname(_cw(tgt + 5) & 0o777777),
                            _rname(_cw(tgt + 1) & 0o777777) or "?",
                        )
                    )
                elif kind == 0o145:
                    # NEXIT: the type word's RH is a string LENGTH and the
                    # value its 010700 byte pointer -- a no-exit refusal
                    # message ("The door is boarded..." at West of House)
                    out.append("%s -> X %r" % (d, _str(et, ev)))
                else:
                    out.append("%s -> [kind %o]" % (d, kind))
                i += 4
            return out

        # find ,ROOMS through the atom scan + LOCI chain
        rooms_head = None
        for a in range(0o20, partop - 1):
            if (_cw(a) >> 18) == 0o440015:
                n = (_cw(a + 1) >> 18) & 0o377777
                bot = a + 2 - n
                if n >= 6 and bot >= 0o20 and _pn(bot) == "ROOMS":
                    slot = _cw(bot + 1) & 0o777777
                    rooms_head = _cw(slot + 1) & 0o777777
                    break
        count = 0
        p_ = rooms_head or 0
        while p_ and count < 200:
            t, v = _cw(p_), _cw(p_ + 1)
            rec = v & 0o777777
            print("ROOM %-24s %s" % (_rname(rec), "; ".join(_exits(rec)[:4])))
            count += 1
            p_ = t & 0o777777
        print("rooms walked: %d" % count)
    if "--objects" in argv:
        # walk ,OBJECTS (a LIST like ,ROOMS; 191 elements) and group each
        # type-142 object record by its +16 location -- a type-127 room in
        # every top-level case.  Verified furnishings: the Living Room
        # holds sword, newspaper, carpet, trophy case, wooden door, lamp;
        # the Kitchen its bottle, sack and window; the Attic knife, rope,
        # brick; West of House the mailbox.  Object-in-object containment
        # rides the property vector (OCAN-class slots), not this element,
        # and is not rendered here yet.
        def _cw(a):
            return w[16 + (a - 0o20)] if 0o20 <= a < partop else 0

        def _str(t, v):
            n = t & 0o777777
            out, x = [], (v & 0o777777) + 1
            while len(out) < n:
                vv = _cw(x)
                for sft in range(29, -1, -7):
                    if len(out) >= n:
                        break
                    out.append(chr((vv >> sft) & 0x7F))
                x += 1
            return "".join(out)

        def _nm(rec):
            return _str(_cw(rec + 4), _cw(rec + 5)) or "?"

        head = None
        for a in range(0o20, partop - 1):
            if (_cw(a) >> 18) == 0o440015:
                n = (_cw(a + 1) >> 18) & 0o377777
                bot = a + 2 - n
                if n >= 6 and bot >= 0o20:
                    out = []
                    for x in range(bot + 3, a):
                        vv = _cw(x)
                        for sft in range(29, -1, -7):
                            c = (vv >> sft) & 0x7F
                            if c == 0:
                                break
                            out.append(chr(c) if 32 <= c < 127 else "?")
                        else:
                            continue
                        break
                    if "".join(out) == "OBJECTS":
                        slot = _cw(bot + 1) & 0o777777
                        head = _cw(slot + 1) & 0o777777
                        break
        from collections import defaultdict

        grouped = defaultdict(list)
        pp, total = head or 0, 0
        while pp and total < 400:
            t, v = _cw(pp), _cw(pp + 1)
            rec = v & 0o777777
            lt, lv = _cw(rec + 0o16), _cw(rec + 0o17)
            loc = _nm(lv & 0o777777) if (lt >> 18) & 0o777 == 0o127 else "(unplaced)"
            grouped[loc].append(_nm(rec))
            total += 1
            pp = t & 0o777777
        print("objects: %d in %d locations" % (total, len(grouped)))
        for loc in sorted(grouped):
            print("  %-24s %s" % (loc, ", ".join(grouped[loc])))
    if "--symbols" in argv:
        symf = argv[argv.index("--symbols") + 1]
        table = read_symbols(symf)
        print("symbols: %d decoded from %s" % (len(table), symf))

        def core(addr):
            if 6 <= addr < 0o20:
                return w[6 + (addr - 6)]
            if 0o20 <= addr < partop:
                return w[16 + (addr - 0o20)]
            return None

        for name, expect in (("VECTOP", w[3]), ("P.TOP", w[1]), ("VECBOT", None)):
            ad = table.get(name)
            if ad is None:
                print("  %-7s absent" % name)
                continue
            c = core(ad)
            mark = ""
            if expect is not None and c is not None:
                mark = "  == file header" if c == expect else "  MISMATCHES header %012o" % expect
            print(
                "  %-7s @ %06o  core %s%s"
                % (name, ad, "%012o" % c if c is not None else "(outside image)", mark)
            )


if __name__ == "__main__":
    main(sys.argv)
