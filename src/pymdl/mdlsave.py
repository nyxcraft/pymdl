"""Reader for MDL <SAVE> images (the era's saved-interpreter core dumps).

Format from mudsys/save.mcr159 ("SAVE AND RESTORE STATE OF A MUDDLE"), the
fast path (DSK1==0 builds write nothing else):

  word 0     MUDSTR+2 -- the interpreter version string word ("54 "/"55 ")
  word 1     P.TOP
  word 2     0 (a zero here is what RESTORE dispatches to the fast loader on)
  word 3     VECTOP -- the GC-space top; rounded up to a page it is both the
             page count RESTORE maps and where FSAVE stopped writing
  word 4     PARTOP rounded to a page ("don't write out hole")
  words 5..  memory words 5..round(VECTOP)-1 -- file offset == address
  then       the purified-structure pages: the CHKPGI-selected pages in
             [PURTOP>>10 .. HIBOT>>10], ascending; for every image seen so
             far the range is dense, so they map contiguously from PURTOP

PURTOP is read from the interpreter's own cells in the image (two adjacent
cells hold it: 0o122/0o123 in release 54, 0o123/0o124 in 55).  The
interpreter's high segment (its code, above HIBOT, and every built-in atom
that lives there) is NOT in the file -- it was shared from the TS MUDDLE
executable -- so pointers above the pure region resolve to None.

Object walking uses the in-core representations (mudsys/muddle.mcr324,
atomhk.mcr131):

  value       2 words: [type,,flags][value-word]
  TYPVEC      pairs [TATOM,,CH+SAT][name-atom], indexed by type code; the
              SAT low bits give the primtype behavior (1 word / 2-word list
              node / vector / uvector / string / atom)
  atom        +0/+1 value cell (+1 RH -> the value slot pair, e.g. into the
              transfer vector), +2 [link,,oblist], +3.. ASCIZ pname
  oblist      TOBLS: AOBJN to a uvector of hash buckets, each a list of
              atoms (list node: [TATOM,,next][,,atom])
  list node   [element-type,,next][element-value]
  vector      AOBJN -len,,addr over [type][value] element pairs
  uvector     AOBJN over one-word elements (utype in the dope)
  string      [TCHSTR,,count][byte pointer]; the pointer's P field selects
              the starting 7-bit byte, strings share GC words
"""

from __future__ import annotations

from . import its36

TYPE_NAMES = {}
for _i, _nm in enumerate(
    "LOSE FIX FLOAT CHRS ENTRY SUBR FSUBR UNBOUND BIND ILLEGAL TIME LIST FORM "
    "SEG EXPR FUNARG LOCL FALSE DEFER UVEC OBLS VEC CHAN LOCV TVP BVL TAG PVP "
    "LOCI TP SP LOCS MACRO PDL ARGS AB TB FRAME CHSTR ATOM LOCD BYTE ENV ACT "
    "ASOC LOCU LOCSTR LOCA CBLK TMPLT LOCT LOCR INFO QRSUBR QENT RDTB WORD "
    "RSUBR CODE SATC BITS STORAGE PICTURE SKIP LINK INTH HAND LOCN DECL "
    "DISMISS DCLI ENTER SPLICE PCODE TYPEW TYPEC GATOM READA UNWIN".split()
):
    TYPE_NAMES[_i] = _nm

TFIX, TSUBR, TLIST, TFORM, TSEG, TEXPR, TFALSE = 1, 5, 11, 12, 13, 14, 17
TUVEC, TOBLS, TVEC, TCHSTR, TATOM, TMACRO = 19, 20, 21, 38, 39, 32
TUNBOU, TENTER, TRSUBR, TCODE = 7, 71, 57, 58

_SH = (29, 22, 15, 8, 1)
_BP_POS = {0o44: 0, 0o35: 1, 0o26: 2, 0o17: 3, 0o10: 4, 0o01: 5}


def _sgn(w):
    return w - (1 << 36) if w & (1 << 35) else w


def load_pdump(path):
    """An ITS PDUMP-format executable (e.g. MUDSAV;TS MUD55, the release-55
    interpreter) as a sparse {page-number: [1024 words]} map.  Format per
    dasm's pdump-file.c: a zero word, a 256-entry page map (a page is in the
    file iff its descriptor has the READ 0o200000 or WRITE 0o400000 bit and
    neither ABS nor SHARE), then the present pages in order."""
    ws = its36.decode(open(path, "rb").read())
    pages = {}
    at = 257
    for i in range(256):
        info = ws[1 + i]
        if info == 0 or info & 0o500000000000:  # absent / ABS / SHARE
            continue
        if info & 0o600000:  # READ or WRITE
            pages[i] = ws[at : at + 1024]
            at += 1024
    return pages


class Image:
    """A decoded <SAVE> file: sparse memory plus object-walking helpers.

    ``interp`` optionally names the matching interpreter executable (PDUMP
    format); its pages fill the addresses a SAVE file never contains -- the
    shared high segment above HIBOT, where the built-in atoms live -- so
    pnames and the full TYPVEC resolve instead of rendering as ?hiseg."""

    def __init__(self, path, interp=None):
        ws = its36.decode(open(path, "rb").read())
        self.ws = ws
        self.version = its36.ascii_word(ws[0]).strip()
        self.ptop = ws[1]
        self.vectop = ws[3]
        self.gcw = min((ws[3] + 0o1777) & ~0o1777, len(ws))
        self.purtop = 0
        for c in (0o122, 0o123):  # release 54 / release 55 cells
            if ws[c] and ws[c] == ws[c + 1] and not ws[c] >> 18:
                self.purtop = ws[c]
                break
        self.puretop = self.purtop + max(0, len(ws) - self.gcw)
        self._typvec = None
        self._hiseg = load_pdump(interp) if interp else None

    # -- memory ---------------------------------------------------------
    def rd(self, a):
        if 0 <= a < self.gcw:
            return self.ws[a]
        if self.purtop and self.purtop <= a < self.puretop:
            k = self.gcw + (a - self.purtop)
            return self.ws[k] if k < len(self.ws) else None
        if self._hiseg is not None and a >= self.puretop:
            page = self._hiseg.get(a >> 10)
            if page is not None:
                return page[a & 0o1777]
        return None

    # -- atoms and oblists ------------------------------------------------
    def pname(self, atom):
        out, a = "", atom + 3
        while True:
            w = self.rd(a)
            if w is None:
                return None
            if (w >> 18) == 0o440015:
                # a pname of exactly 5n characters has no NUL: the next word
                # is the atom block's dope (byte-pointer template left half;
                # the right half carries GC info and varies)
                return out
            for sh in _SH:
                c = (w >> sh) & 0x7F
                if c == 0:
                    return out
                out += chr(c)
            a += 1
            if len(out) > 200:
                return None

    def oblists(self):
        """(bucket-base, bucket-count) of every oblist found in GC space."""
        seen = {}
        for a in range(self.gcw - 1):
            if (self.ws[a] >> 18) == TOBLS:
                v = self.ws[a + 1]
                cnt = (1 << 18) - (v >> 18)
                ptr = v & 0o777777
                if (
                    0 < cnt <= 1024
                    and self.rd(ptr) is not None
                    and self.rd(ptr + cnt - 1) is not None
                ):
                    seen[(ptr, cnt)] = True
        return sorted(seen)

    def atoms(self):
        """(pname, atom-address) for every atom on every oblist."""
        out = []
        for base, cnt in self.oblists():
            for i in range(cnt):
                node = self.rd(base + i)
                if node is None:
                    continue
                node &= 0o777777
                hops = 0
                while node and hops < 1000:
                    w0, w1 = self.rd(node), self.rd(node + 1)
                    if w0 is None or w1 is None or (w0 >> 18) & 0o177 != TATOM:
                        break
                    nm = self.pname(w1 & 0o777777)
                    if nm is not None:
                        out.append((nm, w1 & 0o777777))
                    node = w0 & 0o777777
                    hops += 1
        return out

    def atom(self, name):
        for nm, a in self.atoms():
            if nm == name:
                return a
        return None

    def val(self, atom):
        """The (type-word, value-word) pair of an atom's value slot, or None.

        The inline pair at atom+0/atom+1 is a LOCI -- a locative -- so the real
        (type, value) lives at what its right half points to, and following the
        pointer is correct.  (Checked on the tape: GRATE, NORTH and OPEN all
        have inline=(000034000000, 77...) typed LOCI, and the pointed-to pair
        types as OBJECT / DIRECTION / VERB.)

        A NULL pointer means the atom is UNASSIGNED, and it is guarded here
        because it used not to be: ptr 0 read addresses 0 and 1 and returned
        whatever was there as if it were a value.  Every unassigned global in
        an image therefore reported the SAME fictitious value -- on
        7005458/mudsav/newmud.save, ('325524020101', '000000060000'), which
        types as DECL.  Reported by the zork-player session against tape
        9006255's MADMAN;MADADV SAVE (GRATE!-WORDS at 5150) and reproduced here
        on a different image.

        This mattered more than a wrong number: it made a TOOL and the
        INTERPRETER disagree about the same bytes.  Someone patching an image
        could have val() call an atom assigned while the interpreter still
        correctly answered UNASSIGNED-VARIABLE, with nothing to say which was
        confused.

        None means "no value readable here" and does not distinguish unassigned
        from out-of-range; no caller needs that distinction today.
        """
        w1 = self.rd(atom + 1)
        if w1 is None:
            return None
        ptr = w1 & 0o777777
        if not ptr:
            return None  # unassigned: do NOT read address 0
        t0, v = self.rd(ptr), self.rd(ptr + 1)
        if t0 is None or v is None:
            return None
        return (t0, v)

    # -- types ------------------------------------------------------------
    def typevec(self):
        """type code -> (name or None, sat) from the live TYPVEC."""
        if self._typvec is not None:
            return self._typvec
        best = None
        a = 0
        while a < self.gcw - 2:
            if (self.rd(a) or 0) >> 18 & 0o177 == TATOM:
                s = a
                while a < self.gcw and (self.rd(a) or 0) >> 18 & 0o177 == TATOM:
                    a += 2
                n = (a - s) // 2
                # the live vector names FIX at entry 1 and ATOM at entry 39
                if (
                    n >= 60
                    and self.pname((self.rd(s + 3) or 0) & 0o777777) == "FIX"
                    and self.pname((self.rd(s + 79) or 0) & 0o777777) == "ATOM"
                ):
                    best = (s, n)
            else:
                a += 1
        tv = {}
        if best:
            s, n = best
            for k in range(n):
                w0 = self.rd(s + 2 * k)
                w1 = self.rd(s + 2 * k + 1)
                tv[k] = (self.pname(w1 & 0o777777), w0 & 0o7777)
        self._typvec = tv
        return tv

    def type_name(self, t):
        nm = self.typevec().get(t, (None, 0))[0]
        return nm or TYPE_NAMES.get(t, "TYPE-%d" % t)

    def _sat(self, t):
        tv = self.typevec()
        if t in tv:
            return tv[t][1] & 0o777
        return None

    # -- value rendering ---------------------------------------------------
    def string(self, count, bp):
        p = (bp >> 30) & 0o77
        addr = bp & 0o777777
        start = _BP_POS.get(p, 0)
        out = []
        for k in range(count):
            i = start + k
            w = self.rd(addr + i // 5)
            if w is None:
                break
            out.append(chr((w >> _SH[i % 5]) & 0x7F))
        return "".join(out)

    def render(self, t0, v, depth=0, width=20, seen=None):
        """A value pair as MDL-ish text (unmapped pointers -> ?hiseg).

        The live world graph is cyclic (rooms hold exits holding rooms);
        a structure already being printed comes out as [-> name]."""
        t = (t0 >> 18) & 0o177
        if depth > 10:
            return "..."
        if seen is None:
            seen = set()
        sat = self._sat(t)
        builtin = TYPE_NAMES.get(t)
        pre = "" if builtin else "#%s " % self.type_name(t)
        if t == TFIX or sat == 1 and t not in (TSUBR, 6):
            return pre + str(_sgn(v))
        if t == 2:
            return pre + "%.6g" % _float(v)
        if sat == 0o15 or t == TATOM:  # an atom
            nm = self.pname(v & 0o777777)
            return (pre + nm) if nm else pre + "?hiseg-atom"
        if sat == 0o20 or t == TCHSTR:  # a string
            return pre + '"%s"' % self.string(t0 & 0o777777, v)
        if t == TUNBOU:
            return "#UNBOUND"
        if sat == 2 or t in (TLIST, TFORM, TEXPR, TFALSE, TMACRO):
            node = v & 0o777777
            out = []
            while node and len(out) < width:
                w0, w1 = self.rd(node), self.rd(node + 1)
                if w0 is None:
                    out.append("?hiseg")
                    break
                out.append(self.render(w0, w1, depth + 1, width, seen))
                node = w0 & 0o777777
            body = " ".join(out)
            if t == TFORM:
                return "<%s>" % body
            if t == TFALSE:
                return "#FALSE (%s)" % body
            if t == TEXPR:
                return "#FUNCTION (%s)" % body
            return pre + "(%s)" % body
        if sat in (4, 5) or t in (TVEC, TUVEC):  # vectors
            cnt = (1 << 18) - (v >> 18) if v >> 18 else 0
            ptr = v & 0o777777
            out = []
            if sat == 5 or t == TVEC:  # [type][value] pairs
                if ptr in seen:
                    w0, w1 = self.rd(ptr), self.rd(ptr + 1)
                    nm = None
                    if w0 is not None and (w0 >> 18) & 0o177 == TATOM:
                        nm = self.pname(w1 & 0o777777)
                    return pre + "[-> %s]" % (nm or "%o" % ptr)
                seen = seen | {ptr}
                for k in range(0, min(cnt, 2 * width), 2):
                    w0, w1 = self.rd(ptr + k), self.rd(ptr + k + 1)
                    if w0 is None:
                        out.append("?hiseg")
                        break
                    out.append(self.render(w0, w1, depth + 1, width, seen))
                if cnt > 2 * width:
                    out.append("...")
                return pre + "[%s]" % " ".join(out)
            for k in range(min(cnt, width)):  # uniform: raw words
                w = self.rd(ptr + k)
                out.append("*%o*" % w if w is not None else "?hiseg")
            if cnt > width:
                out.append("...")
            return pre + "![%s!]" % " ".join(out)
        if t == TENTER:
            return "#RSUBR-ENTRY [...]"
        if t == TRSUBR:
            return "#RSUBR [...]"
        if t == TSUBR or t == 6:
            return "#%s ?hiseg" % ("SUBR" if t == TSUBR else "FSUBR")
        return "#%s *%o*" % (self.type_name(t), v)

    # -- conversion to live pymdl objects -----------------------------------
    def to_pymdl(self, interp, t0, v, memo=None, depth=0):
        """The value pair as a live pymdl object.

        Atoms intern by pname into the interpreter's current oblist path;
        NEWTYPE structures keep their era type name (the printer shows
        #ROOM [...] etc.); pointers into the missing interpreter high
        segment become HISEG-<addr> atoms.  Cyclic vectors are memoized so
        the world graph converts once."""
        from . import types as T
        from .reader import _intern

        if memo is None:
            memo = {}
        if depth > 200:
            return T.Atom("DEPTH-LIMIT")
        t = (t0 >> 18) & 0o177
        sat = self._sat(t)
        tname = self.type_name(t)

        def intern(name):
            path = interp.lvals.get("OBLIST")
            ob = None
            if path:
                items = getattr(path[-1], "items", None) or ()
                ob = next((o for o in items if getattr(o, "type_name", "") == "OBLIST"), None)
            if ob is None:
                return T.Atom(name)
            return _intern(ob, name)

        if t == 2:
            return T.Float(_float(v))
        if t == TUNBOU:
            return intern("UNBOUND-VALUE")
        if sat == 0o15 or t == TATOM:
            nm = self.pname(v & 0o777777)
            a = intern(nm if nm is not None else "HISEG-%o" % (v & 0o777777))
            return a if t == TATOM else a.chtype(tname)
        if sat == 0o20 or t == TCHSTR:
            s = T.String(self.string(t0 & 0o777777, v))
            return s if t == TCHSTR else s.chtype(tname)
        if sat == 2 or t in (TLIST, TFORM, TSEG, TEXPR, TFALSE, TMACRO):
            node = v & 0o777777
            items = []
            while node and len(items) < 5000:
                w0, w1 = self.rd(node), self.rd(node + 1)
                if w0 is None:
                    items.append(intern("HISEG-%o" % node))
                    break
                items.append(self.to_pymdl(interp, w0, w1, memo, depth + 1))
                node = w0 & 0o777777
            if t == TFORM:
                return T.Form(items)
            if t == TSEG:
                return T.Form(items).chtype("SEGMENT")
            if t == TEXPR:
                return T.Function(items)
            if t == TFALSE:
                return T.False_(items)
            lst = T.List(items)
            return lst if t == TLIST else lst.chtype(tname)
        if sat == 5 or t == TVEC:  # vector: [type][value]
            cnt = (1 << 18) - (v >> 18) if v >> 18 else 0
            ptr = v & 0o777777
            if ptr in memo:
                return memo[ptr]
            vec = T.Vector([])
            if t != TVEC:
                vec.type_name = tname
            memo[ptr] = vec
            for k in range(0, cnt, 2):
                w0, w1 = self.rd(ptr + k), self.rd(ptr + k + 1)
                if w0 is None:
                    vec.store.append(intern("HISEG-%o" % (ptr + k)))
                    break
                vec.store.append(self.to_pymdl(interp, w0, w1, memo, depth + 1))
            return vec
        if sat == 4 or t in (TUVEC, TCODE):  # uniform vector
            cnt = (1 << 18) - (v >> 18) if v >> 18 else 0
            ptr = v & 0o777777
            dope = self.rd(ptr + cnt)
            utype = (dope >> 18) & 0o177 if dope is not None else 0
            items = []
            for k in range(cnt):
                w = self.rd(ptr + k)
                if w is None:
                    break
                if utype == TATOM:
                    nm = self.pname(w & 0o777777)
                    items.append(intern(nm if nm else "HISEG-%o" % (w & 0o777777)))
                else:
                    items.append(T.Fix(_sgn(w)))
            uv = T.Uvector(items)
            if t != TUVEC:
                uv.type_name = tname  # e.g. CODE
            return uv
        if t == TRSUBR or t == TENTER:
            cnt = (1 << 18) - (v >> 18) if v >> 18 else 0
            ptr = v & 0o777777
            if ptr in memo:
                return memo[ptr]
            vec = T.Vector([])
            vec.type_name = "RSUBR" if t == TRSUBR else "RSUBR-ENTRY"
            memo[ptr] = vec
            for k in range(0, cnt, 2):
                w0, w1 = self.rd(ptr + k), self.rd(ptr + k + 1)
                if w0 is None:
                    break
                vec.store.append(self.to_pymdl(interp, w0, w1, memo, depth + 1))
            return vec
        w = T.Fix(_sgn(v))  # FIX and word-like
        if t != TFIX and tname not in ("WORD",):
            try:
                return w.chtype(tname)
            except Exception:
                return w
        return w


def _float(w):
    exp = ((w >> 27) & 0o377) - 0o200
    frac = (w & ((1 << 27) - 1)) / float(1 << 27)
    if w & (1 << 35):
        return -(_float(((~w) + 1) & ((1 << 36) - 1)))
    return frac * (2.0**exp)


def main(argv=None):
    import sys

    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("usage: python -m pymdl.mdlsave save-file [atom...]")
        return 2
    img = Image(args[0])
    atoms = img.atoms()
    if len(args) == 1:
        print(
            "MDL release %s image: %d words GC, pure %o..%o, %d oblists, "
            "%d atoms"
            % (img.version, img.gcw, img.purtop, img.puretop, len(img.oblists()), len(atoms))
        )
        return 0
    index = {}
    for nm, a in atoms:
        index.setdefault(nm, a)
    for name in args[1:]:
        a = index.get(name)
        if a is None:
            print("%s: not found" % name)
            continue
        vs = img.val(a)
        if vs is None:
            print("%s: no value slot" % name)
            continue
        print("%s:\n  %s" % (name, img.render(vs[0], vs[1], width=40)))
    return 0


if __name__ == "__main__":
    import sys

    sys.exit(main())
