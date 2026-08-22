"""The authentic LIBMUD library database (env-manual ch4.1.6).

The vendored LIB package (libmud/nlib.17, Lebling's library system) runs in
pymdl over builtin stand-ins for its hand-assembled crufties, and answers
queries from a REAL era library: tests/data/libmud-1976.nlib is a pristine
copy of mdl-1971-1987/mdl/9006231/libmud/libmud.nlib (the MIT-DM LIBMUD
database, 302 packages / 2389 function entries), stored in itstar's
evacuated 36-bit format (its36.py)."""
import io
import os

import pytest

import pymdl
from pymdl import its36
from pymdl.mudbug import load_tool
from pymdl.printer import unparse
from eradata import ARCHIVE

DATA = os.path.join(os.path.dirname(__file__), "data")


def test_its36_decode():
    # the evacuated format: five 7-bit ASCII bytes per word (bit 0 zero), or a
    # 0o36x-escaped 4+8+8+8+8 raw word; the library magic is sixbit LIBMUD
    ws = its36.decode(open(os.path.join(DATA, "libmud-1976.nlib"), "rb").read())
    assert ws[0] == 0o545142556544
    assert its36.sixbit_word(ws[0]) == "LIBMUD"
    assert ws[4] == 251 and ws[5] == 751          # HLEN1 / HLEN2
    assert len(ws) == 19463
    # escaped-word decode: 0xf0 0 0 0 0xfb -> 251
    assert its36.decode(bytes([0o360, 0, 0, 0, 251])) == [251]
    # ASCII path: five 7-bit chars, bit 0 dropped
    assert its36.decode(b"LIBMU") == [sum((ord(c) & 0x7F) << s for c, s in
                                          zip("LIBMU", (29, 22, 15, 8, 1)))]


def test_authentic_lib_package_against_1976_libmud():
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = DATA
    rep = load_tool(ip, "NLIB")
    assert rep["ok"] >= 110                       # the MDL half; asm blocks skip
    def ev(s):
        return unparse(pymdl.evaluate_str(s, ip))
    ev('<USE "LIB">')
    # PACKAGE-FIND: where did a package live in 1976?
    assert ev('<PACKAGE-FIND!-LIB!-PACKAGE "PP" "LIBMUD-1976 NLIB">') == '"DSK:MUDBUG;PPRINT FBIN"'
    assert ev('<PACKAGE-FIND!-LIB!-PACKAGE "HISTORY" "LIBMUD-1976 NLIB">') == \
        '"DSK:LIBRM2;HISTOR NBIN"'
    assert ev('<PACKAGE-FIND!-LIB!-PACKAGE "NO-SUCH-PKG" "LIBMUD-1976 NLIB">') == '#FALSE ()'
    # ENTRY-FIND: which package exports PPRINT?  (an RENTRY of PP)
    assert ev('<ENTRY-FIND!-LIB!-PACKAGE "PPRINT" "LIBMUD-1976 NLIB">') == \
        '("PP" "DSK:MUDBUG;PPRINT FBIN" #FALSE () T)'
    # DEFER-FIND: the full 1976 manifest of a package
    d = ev('<DEFER-FIND!-LIB!-PACKAGE "HISTORY" "LIBMUD-1976 NLIB">')
    assert d == ('[#FALSE () "HISTORY" "DSK:LIBRM2;HISTOR NBIN" '
                 '("SCRIPT-HISTORY" "HISTORY" "LONG-TERM-HISTORY" "MAKE-SAVE") ()]')
    # PP's 1976 RENTRY list contains the same names our vendored pprint.mud has
    d = ev('<DEFER-FIND!-LIB!-PACKAGE "PP" "LIBMUD-1976 NLIB">')
    for entry in ('"PPRINT"', '"COLPP"', '"EPRINT"', '"FRLVAL"', '"DENSE"'):
        assert entry in d


def test_nbin_object_file_reads_as_rsubr_data():
    # ch19.8: an NBIN file's binary portion (signalled to READ by control-C)
    # now reads as DATA -- the code block, the textual [0 name decl refs...]
    # RSUBR tail, and the ch19.9 fixup block (kept under .KEEP-FIXUPS via the
    # (rsubr RSUBR) association).  Fixture: nlupcr.nbin, the 1976 compiled
    # NLUPCRF helpers (pristine from mdl/9006231/libmud/).
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = DATA
    def ev(s):
        return unparse(pymdl.evaluate_str(s, ip))
    ev('<SET KEEP-FIXUPS T>')
    assert ev('<FLOAD "NLUPCR NBIN">') == '"DONE"'
    assert ev('<TYPE ,ZERO>') == 'RSUBR'
    assert ev('<TYPE <1 ,ZERO>>') == 'CODE'
    assert ev('<LENGTH <1 ,ZERO>>') == '170'          # the code words
    assert ev('<2 ,ZERO>') == 'ZERO'                  # name slot
    assert ev('<TYPE <3 ,ZERO>>') == 'DECL'
    assert ev('<TYPE ,TDSKDATE>') == 'RSUBR-ENTRY'    # %<RSUBR-ENTRY '[ZERO ..] 50>
    assert ev('<TYPE ,STR-BLT>') == 'RSUBR-ENTRY'
    # fixups: release word (55) first, kept on the (rsubr RSUBR) association
    assert ev('<TYPE <GET ,ZERO RSUBR>>') == 'UVECTOR'
    assert ev('<1 <GET ,ZERO RSUBR>>') == '55'


def test_unassm_disassembles_1976_compiled_code():
    # the archaeology pipeline end to end: evacuated NBIN -> RSUBR data ->
    # the authentic UNASSM renders 1976 compiled MDL back to assembler source,
    # including MCALLs through the reference vector by name.
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = DATA
    load_tool(ip, "PP")
    load_tool(ip, "UNASSM")
    def ev(s):
        return unparse(pymdl.evaluate_str(s, ip))
    ev('<USE "UNASSM">')
    ev('<FLOAD "NLUPCR NBIN">')
    ip.out = buf = io.StringIO()
    assert ev('<UNASSEMBLE ,ZERO ,OUTCHAN <>>') == 'T'
    out = buf.getvalue()
    assert "<TITLE ZERO>" in out
    assert "<MCALL\t2 DB-ACCESS>" in out              # era calling convention
    assert "TAG1" in out and "<PUSHJ\tP* TAG1>" in out
    assert len(out.splitlines()) > 150


def test_standins_verified_against_era_binaries():
    # The archaeology tooling (its36 + NBIN reading) let the compiled-only
    # stand-ins be checked against the real 1970s artifacts:
    # - HASHER now runs the REAL algorithm from its surviving assembler source
    #   (muddle/hasher.ujil05): seed = the 36-bit word of FLOAT 3.1457, then
    #   per 7-bit char XOR into the left half + ROT by the char code.  TYPE
    #   WORD, and only PRIMTYPE ATOM/STRING per its DECLARE.
    # - SQUOZE takes the optional flag word of the era package's DECL
    #   (mdllib/squoze.nbin): low four bits ride in the result's top four.
    # - RGLOC-CHTYPE (muddle/rglocs.nbin DECL: ("VALUE" <PRIMTYPE WORD> LOCR))
    #   reinterprets a LOCR as a stable stand-in WORD, for CLEAN's HASH.
    # - PUREQ's era DECL (muddle/pureq.nbin: ANY -> <OR ATOM FALSE>) matches
    #   the existing predicate stand-in.
    import pytest
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    def ev(s):
        return unparse(pymdl.evaluate_str(s, ip))
    # the empty string leaves the seed untouched: HASHER "" IS the word of
    # the FLOAT 3.1457 (checkable via the ch18 WORD reinterpretation)
    assert ev('<==? <CHTYPE <HASHER ""> FIX> <CHTYPE 3.1457 FIX>>') == 'T'
    assert ev('<TYPE <HASHER "CLEAN">>') == 'WORD'
    assert ev('<==? <HASHER "ABC"> <HASHER "ABC">>') == 'T'      # deterministic
    assert ev('<HASHER FOO>') == ev('<HASHER "FOO">')            # ATOM = its PNAME
    with pytest.raises(Exception):
        ev('<HASHER (1 2)>')                                     # the DECLARE
    # SQUOZE flag bits (optional <PRIMTYPE WORD> second argument)
    plain = int(ev('<SQUOZE "FOO">'))
    flagged = int(ev('<SQUOZE "FOO" *17*>'))
    assert flagged - plain == 0o17 << 32
    # RGLOC-CHTYPE: WORD, stable per slot
    ev('<SETG XG 1>')
    assert ev('<TYPE <RGLOC-CHTYPE <RGLOC XG>>>') == 'WORD'
    assert ev('<==? <RGLOC-CHTYPE <RGLOC XG>> <RGLOC-CHTYPE <RGLOC XG>>>') == 'T'
    # PUREQ: predicate shape per the era DECL (TYPE? returns the matched type)
    assert ev('<TYPE? <PUREQ "s"> ATOM FALSE>') in ('ATOM', 'FALSE')


def test_datfile_load_from_1976_pair():
    # ch4.1.6 era mechanics, end to end: DATFILE-LOAD is the core of npck's
    # LOAD-DATFILE -- the authentic DEFER-FIND supplies the DEFINF from
    # libmud-1976.nlib (datfile ACCPTR + ENTLEN), then the record's forms
    # READ-EVAL from libmud-1976.dat (evacuated-format text; ACCPTR counts
    # era characters).  The record defines the package's entry stubs carrying
    # the 1976 RSUBR DECLs.
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = DATA
    load_tool(ip, "NLIB")
    def ev(s):
        return unparse(pymdl.evaluate_str(s, ip))
    assert ev('<DATFILE-LOAD "DMX" "LIBMUD-1976 NLIB">') == '"DMX"'
    assert ev('<TYPE ,DMX.MAKE!-DMX!-PACKAGE>') == 'RSUBR-ENTRY'
    assert '"VALUE" DMX!-DMX FIX FIX "OPTIONAL" FIX' in ev('<3 ,DMX.MAKE!-DMX!-PACKAGE>')
    assert ev('<DATFILE-LOAD "INV" "LIBMUD-1976 NLIB">') == '"INV"'
    assert ev('<TYPE ,INV-INSERT!-INV!-PACKAGE>') == 'RSUBR-ENTRY'
    assert 'INVERSION' in ev('<3 ,INV-INSERT!-INV!-PACKAGE>')       # the era DECL
    assert ev('<DATFILE-LOAD "NO-SUCH" "LIBMUD-1976 NLIB">') == '#FALSE ()'


def test_fbin_loads_as_data():
    # ch19.8: an FBIN file is ASCII -- the impure half of the purified triad.
    # The vendored dfl.fbin (1976) FLOADs as data: READST (package-internal)
    # is an RSUBR whose code slot is the %<PCODE "1DFL" 0> pure pointer, the
    # visible entries are RSUBR-ENTRYs into it, and the GLUE bits ride as text.
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = DATA
    def ev(s):
        return unparse(pymdl.evaluate_str(s, ip))
    assert ev('<FLOAD "DFL FBIN">') == '"DONE"'
    assert ev('<TYPE ,READST!-IDFL!-DFL!-PACKAGE>') == 'RSUBR'
    assert ev('<TYPE <1 ,READST!-IDFL!-DFL!-PACKAGE>>') == 'PCODE'
    assert ev('<1 ,READST!-IDFL!-DFL!-PACKAGE>') == '%<PCODE "1DFL" 0>'
    assert ev('<3 ,READST!-IDFL!-DFL!-PACKAGE>') == '#DECL ("VALUE" FIX STRING CHANNEL)'
    assert ev('<TYPE ,DFL!-DFL!-PACKAGE>') == 'RSUBR-ENTRY'
    assert ev('<TYPE ,UN-DFL!-DFL!-PACKAGE>') == 'RSUBR-ENTRY'


_CORPUS_7005458 = os.path.join(ARCHIVE, "7005458")


def test_sav_pure_code_disassembles():
    # the FBIN triad end to end against the real 1976 code: FLOAD the FBIN,
    # pull its pure-code block from mudsav/sav.file via SAV-BLOCK, graft it
    # into the real reference vector with the manual's own 19.6 idiom
    # (<CHTYPE ,name VECTOR> / PUT / <RSUBR .V>), and UNASSM renders the
    # purified 1976 code -- line-for-line the surviving hand source of READST
    # (dfl.hand: <CAIL A* 100> is *144* octal, the MQUOTE <RGLOC MUDDLE>
    # prologue, the SIN-vs-buffer branches).
    # tests/data/mudsav/sav.file is a database we BUILT (ndem.create, alloc,
    # write_blocks, insert) holding the single 'file' this needs: 1DFL SAV55,
    # 2 blocks, copied word for word from block 352 of the archive's
    # mdl/7005458/mudsav/sav.file.  25 KB standing in for 25 MB.  The code
    # under the disassembler is still MIT's, which is the whole point here.
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = DATA
    load_tool(ip, "PP")
    load_tool(ip, "UNASSM")
    def ev(s):
        return unparse(pymdl.evaluate_str(s, ip))
    ev('<USE "UNASSM">')
    ev('<FLOAD "DFL FBIN">')
    assert ev('<TYPE <SET C <SAV-BLOCK "1DFL" "MUDSAV;SAV FILE">>>') == 'CODE'
    # 2 blocks of 1024: the length(7 bits at 28) field newlf's SRCH-DIR reads
    assert ev('<LENGTH .C>') == '2048'
    ev('<SET V <CHTYPE ,READST!-IDFL!-DFL!-PACKAGE VECTOR>>')
    ev('<PUT .V 1 .C>')
    ev('<SETG PUREDFL <RSUBR .V>>')
    ip.out = buf = io.StringIO()
    try:
        ev('<UNASSEMBLE ,PUREDFL ,OUTCHAN <>>')
    except Exception:
        pass                        # UNASSM runs off the block's glue padding
    out = buf.getvalue()
    assert "<TITLE READST>" in out
    assert "<CAIL\tA* *144* >" in out          # dfl.hand's <CAIL A* 100>
    assert "<MOVNI\tE* 1 >" in out
    assert len(out.splitlines()) > 900


def test_lup_writes_a_real_library(tmp_path):
    # ch4.1.10: the authentic LUP package (libmud/nlup.70, all interpreted
    # MDL) runs on builtin stand-ins for its NLUPCRF crufties (ZERO, STR-BLT,
    # MYIOT, TDSKDATE/IDSKDATE) and WRITES era-format libraries: LUP-ACT
    # creates the 1024-word database (hash tables, free chain, sixbit LIBMUD
    # magic) and activates it through the full lock/version-copy dance;
    # LUP-ADD-PACK loads a package source and adds its entries (ALLOC /
    # BUCKET-ADD / STR-BLT surgery, GROW-ALLOC paging); LUP-DCT commits by
    # renaming the new version over the old.  A FRESH interpreter's authentic
    # LIB reader then answers from the written file.
    (tmp_path / "tpack.mud").write_text(
        '<PACKAGE "TPACK">\n<ENTRY TFOO TBAR>\n<RENTRY TQUUX>\n'
        '<DEFINE TFOO (X) #DECL ((VALUE X) FIX) <+ .X 1>>\n'
        '<DEFINE TBAR (S) #DECL ((VALUE S) STRING) .S>\n'
        '<DEFINE TQUUX () T>\n<ENDPACKAGE>\n')
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    load_tool(ip, "NLUP")
    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip))
    ev('<USE "LUP">')
    assert ev('<LUP-ACT "TLIB">') == 'T'
    d = ev('<LUP-ADD-PACK "tpack.mud">')
    assert '"TPACK"' in d and '"TQUUX"' in d          # the DEFINF comes back
    assert ev('<LUP-DCT>') == '"DONE"'
    # no sname was given, so the files land in the current directory -- the
    # file root, pymdl's stand-in for the era's login directory (the 55's
    # <SNAME> at boot is that directory, and ,SNM answers the same)
    lib = tmp_path / "tlib.nlib"
    assert lib.is_file() and lib.stat().st_size % 5120 == 0
    assert its36.decode(lib.read_bytes())[0] == 0o545142556544   # the magic
    # the datfile record: era behavior for an interpreted package is the
    # ENTRY/RENTRY lists (RSUBR-ENTRY stubs are written only for compiled
    # entries with RSUBR DECLs)
    dat = (tmp_path / "tlib.dat").read_text()
    assert '<PACKAGE "TPACK">' in dat and '<RENTRY TQUUX>' in dat
    # a fresh interpreter's authentic reader answers from the written library
    jp = pymdl.new_interpreter()
    jp.out = io.StringIO()
    jp._file_root = str(tmp_path)
    load_tool(jp, "NLIB")
    def ej(s):
        return unparse(pymdl.evaluate_str(s, jp))
    assert ej('<PACKAGE-FIND!-LIB!-PACKAGE "TPACK" ";TLIB NLIB">') == '":;tpack mud"'
    assert ej('<ENTRY-FIND!-LIB!-PACKAGE "TFOO" ";TLIB NLIB">') == \
        '("TPACK" ":;tpack mud" #FALSE () #FALSE ())'
    assert ej('<ENTRY-FIND!-LIB!-PACKAGE "TQUUX" ";TLIB NLIB">') == \
        '("TPACK" ":;tpack mud" #FALSE () T)'          # the RENTRY flag
    d = ej('<DEFER-FIND!-LIB!-PACKAGE "TPACK" ";TLIB NLIB">')
    assert '("TBAR" "TFOO")' in d and '("TQUUX")' in d
    assert ej('<DATFILE-LOAD "TPACK" ";TLIB NLIB" "DSK;TLIB DAT">') == '"TPACK"'
    # and the authentic LUP can DELETE from its own library
    ev('<LUP-ACT "TLIB">')
    assert ev('<LUP-DEL "TPACK">') != '#FALSE ()'
    assert ev('<LUP-DCT>') == '"DONE"'
    kp = pymdl.new_interpreter()
    kp.out = io.StringIO()
    kp._file_root = str(tmp_path)
    load_tool(kp, "NLIB")
    assert unparse(pymdl.evaluate_str(
        '<PACKAGE-FIND!-LIB!-PACKAGE "TPACK" ";TLIB NLIB">', kp)) == '#FALSE ()'


def test_lib_gc_and_lib_stat_on_1976_libmud(tmp_path):
    # ch4.1.10: the authentic LIB-GC compacts the REAL 1976 LIBMUD -- every
    # package whose source file exists and is no newer than its CRDATE takes
    # the copy path (COPY-PACKAGE + datfile copy), so the whole 302-package /
    # 2491-entry database survives verbatim -- and LIB-STAT reports on the
    # result through the same DB-ACCESS/HASH-HACK machinery the era ran.
    W36 = (1 << 36) - 1
    PTR = (1 << 25) - 1

    def walk(path):
        """(packages, entries, mis-bucketed fn names) by structural walk."""
        ws = its36.decode(open(path, "rb").read())
        h1, h2 = ws[4], ws[5]

        def bucket_of(name):                 # the validated era HASH-NAME
            acc = 0
            for k in range(0, len(name), 5):
                w = 0
                for j, c in enumerate(name[k:k + 5]):
                    w |= (ord(c) & 0x7F) << (29 - 7 * j)
                acc ^= w
            if acc & (1 << 35):
                acc -= 1 << 36
            return acc % h2 + 6 + h1

        pkgs = []
        for b in range(6, 6 + h1):
            p = ws[b] & PTR
            while p:
                ln = (ws[p] >> 25) & 0x3FF
                fl = (ws[p + 1] >> 25) & 0x3FF
                nm = "".join(its36.ascii_word(ws[p + 5 + j])
                             for j in range((ln + 4) // 5))[:ln]
                fb = p + 5 + (ln + 4) // 5
                fname = "".join(its36.ascii_word(ws[fb + j])
                                for j in range((fl + 4) // 5))[:fl]
                pkgs.append((nm, fname))
                p = ws[p] & PTR
        ents, mis = 0, []
        for b in range(6 + h1, 6 + h1 + h2):
            p = ws[b] & PTR
            while p:
                ln = (ws[p] >> 25) & 0x3FF
                nm = "".join(its36.ascii_word(ws[p + 2 + j])
                             for j in range((ln + 4) // 5))[:ln]
                ents += 1
                if bucket_of(nm) != b:
                    mis.append(nm)
                p = ws[p] & PTR
        return pkgs, ents, mis

    import re
    import shutil
    src = os.path.join(DATA, "libmud-1976.nlib")
    shutil.copy(src, tmp_path / "libmud.nlib")
    shutil.copy(os.path.join(DATA, "libmud-1976.dat"), tmp_path / "libmud.dat")
    pkgs, ents, mis = walk(src)
    assert (len(pkgs), ents) == (302, 2491)
    # stub source files: the copy path only checks existence + CRDATE (mtime),
    # so a minimal PACKAGE suffices; 1970 predates every stored CRDATE
    old = 13046400                           # 1970-06-01, before any era CRDATE
    for nm, spec in pkgs:
        m = re.match(r"(?:([A-Z0-9]+):)?(?:([A-Z0-9.]+);)?([^ ]+)(?: (.*))?$",
                     spec)
        assert m, spec
        _, snm, fn1, fn2 = m.groups()
        d = tmp_path / snm.lower() if snm else tmp_path
        d.mkdir(exist_ok=True)
        f = d / (fn1.lower() + ("." + fn2.lower()
                                if fn2 and fn2 != ">" else ""))
        f.write_text('<PACKAGE "%s">\n<ENDPACKAGE>\n' % nm)
        os.utime(f, (old, old))
    os.utime(tmp_path / "libmud.nlib", (old, old))
    os.utime(tmp_path / "libmud.dat", (old, old))

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    ip.decl_deep = False                     # shallow DECLs: the GC sweep is big
    load_tool(ip, "NLUP")

    def ev(s):
        ip.out = io.StringIO()
        r = unparse(pymdl.evaluate_str(s, ip))
        return r, ip.out.getvalue()

    ev('<USE "LUP">')
    r, out = ev('<LIB-GC "DSK;LIBMUD" "DSK;LIBMUD">')
    assert r == '"DONE"'
    assert not re.search(r"FLUSH|NOT FOUND", out, re.I), out
    # the compacted library: everything survives, in era format
    new = tmp_path / "dsk" / "libmud.nlib"
    ws = its36.decode(new.read_bytes())
    assert ws[0] == 0o545142556544 and (ws[4], ws[5]) == (251, 751)
    npkgs, nents, nmis = walk(str(new))
    assert (len(npkgs), nents) == (302, 2491)
    assert sorted(p[0] for p in npkgs) == sorted(p[0] for p in pkgs)
    # era bit-rot rides through: the same 9 fn entries sit one bucket below
    # their hash in the 1976 file, and the copy path preserves chains verbatim
    assert sorted(nmis) == sorted(mis) and len(mis) == 9
    assert "SDATA" in mis
    # the copied datfile is intact (43782 words of text records)
    assert (tmp_path / "dsk" / "libmud.dat").stat().st_size > 200000
    # LIB-STAT reads the result back through DB-HASH-MAP/HASH-HACK
    r, out = ev('<LIB-STAT "DSK;LIBMUD">')
    assert "302 packages" in out and "2491 entries" in out
    assert "Free chain is" in out and "words lost." in out
    assert "263 packages with data file entries" in out
    # and the authentic LIB reader answers from the GC'd library
    jp = pymdl.new_interpreter()
    jp.out = io.StringIO()
    jp._file_root = str(tmp_path)
    load_tool(jp, "NLIB")
    f = unparse(pymdl.evaluate_str(
        '<ENTRY-FIND!-LIB!-PACKAGE "TTY-GET" "DSK;LIBMUD NLIB">', jp))
    assert f.startswith("(")                 # found: (pkg file ...) not #FALSE
    f = unparse(pymdl.evaluate_str(
        '<ENTRY-FIND!-LIB!-PACKAGE "SDATA" "DSK;LIBMUD NLIB">', jp))
    assert f == "#FALSE ()"                  # era bit-rot: hash-unreachable


def test_lup_add_del_on_1976_libmud(tmp_path):
    # ch4.1.10: the authentic LUP mutates the REAL 1976 LIBMUD -- LUP-ADD-PACK
    # splices a 303rd package into fifty-year-old hash chains (GC-ALLOC into
    # the era free chain, BUCKET-ADD, datfile append at the exact end of the
    # 1976 records), LUP-DEL unlinks a real package, and each LUP-DCT commits
    # a version the authentic LIB reader then answers from.
    import filecmp
    import shutil
    PTR = (1 << 25) - 1

    def census(path):
        ws = its36.decode(open(path, "rb").read())
        h1, h2 = ws[4], ws[5]
        names, ents = set(), 0
        for b in range(6, 6 + h1):
            p = ws[b] & PTR
            while p:
                ln = (ws[p] >> 25) & 0x3FF
                names.add("".join(its36.ascii_word(ws[p + 5 + j])
                                  for j in range((ln + 4) // 5))[:ln])
                p = ws[p] & PTR
        for b in range(6 + h1, 6 + h1 + h2):
            p = ws[b] & PTR
            while p:
                ents += 1
                p = ws[p] & PTR
        return names, ents

    src = os.path.join(DATA, "libmud-1976.nlib")
    shutil.copy(src, tmp_path / "libmud.nlib")
    shutil.copy(os.path.join(DATA, "libmud-1976.dat"), tmp_path / "libmud.dat")
    (tmp_path / "tpack.mud").write_text(
        '<PACKAGE "TPACK">\n<ENTRY TFOO TBAR>\n'
        '<DEFINE TFOO (X) #DECL ((VALUE X) FIX) <+ .X 1>>\n'
        '<DEFINE TBAR () T>\n<ENDPACKAGE>\n')
    orig, oents = census(src)
    assert (len(orig), oents) == (302, 2491)

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    ip.decl_deep = False
    load_tool(ip, "NLUP")

    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip))

    ev('<USE "LUP">')
    assert ev('<LUP-ACT "DSK;LIBMUD">') == 'T'
    d = ev('<LUP-ADD-PACK "tpack.mud">')
    assert '"TPACK"' in d
    assert " 218910 " in d          # datfile access: the 1976 records' exact end
    assert ev('<LUP-DCT>') == '"DONE"'
    new = tmp_path / "dsk" / "libmud.nlib"
    names, ents = census(str(new))
    assert (names, ents) == (orig | {"TPACK"}, 2493)
    # the source library is never touched: versions commit to a new file
    assert filecmp.cmp(tmp_path / "libmud.nlib", src, shallow=False)

    # a second activation deletes a real 1976 package (CRITIC: 2 entries)
    assert ev('<LUP-ACT "DSK;LIBMUD">') == 'T'
    assert ev('<LUP-DEL "CRITIC">') != '#FALSE ()'
    assert ev('<LUP-DCT>') == '"DONE"'
    names, ents = census(str(new))
    assert (names, ents) == ((orig | {"TPACK"}) - {"CRITIC"}, 2491)

    # the authentic reader answers from the mutated library
    jp = pymdl.new_interpreter()
    jp.out = io.StringIO()
    jp._file_root = str(tmp_path)
    load_tool(jp, "NLIB")
    ej = lambda s: unparse(pymdl.evaluate_str(s, jp))
    assert ej('<ENTRY-FIND!-LIB!-PACKAGE "CRITIC" "DSK;LIBMUD NLIB">') == '#FALSE ()'
    assert ej('<ENTRY-FIND!-LIB!-PACKAGE "TFOO" "DSK;LIBMUD NLIB">').startswith('("TPACK"')
    assert ej('<ENTRY-FIND!-LIB!-PACKAGE "TTY-GET" "DSK;LIBMUD NLIB">').startswith('("TTY"')
    # the appended datfile record loads; CRITIC's is orphaned in place (era
    # behavior: LUP-DEL leaves datfile text for LIB-GC to reclaim)
    assert ej('<DATFILE-LOAD "TPACK" "DSK;LIBMUD NLIB" "DSK;LIBMUD DAT">') \
        == '"TPACK"'
    dat = (tmp_path / "dsk" / "libmud.dat").read_text()
    assert '<PACKAGE "TPACK">' in dat and '<PACKAGE "CRITIC">' in dat





def test_newlf_dbmain_over_a_pure_mapping_library(tmp_path):
    # ch4.2.2: DBMAIN's own function library (mdllib/newlf.mud, pure MDL,
    # load_tool("NEWLF")) reads a real pure-mapping-library pair through
    # plain era binary channels (ACCESS/READB in words).  STATUS, FIND-FILE,
    # SPEC-FIND, CLISTF, FLIST and GET-FILE all answer from it.
    #
    # The databases are tests/data/era's extracts -- era blocks, era format,
    # a directory holding the 44 the compiler names instead of MIT's 307.
    # This used to run against the archive's full 11 MB pair and assert its
    # contents (307 'files', NPCK at block 82, 846 free blocks, the whole
    # EDIT re-addition lineage).  Those were facts about one 1981 library,
    # not about the reader, and they are gone with it; what is checked here
    # is every verb of the reader, and that they agree with each other.
    src = os.path.join(ARCHIVE, "9006255", "mudsav")
    (tmp_path / "mudsav").mkdir()
    for f in ("sav.file", "fixup.file"):
        os.symlink(os.path.join(src, f), tmp_path / "mudsav" / f)
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    load_tool(ip, "NEWLF")

    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip)), ip.out.getvalue()

    r, out = ev("<STATUS>")
    assert out.count("TOTAL NUMBER OF FILES= 44") == 2   # SAV and FIXUP alike
    r, out = ev('<FIND-FILE "SAV;3CACS SAV55">')
    assert "3CACS\tSAV55\t" in out                      # length and block too
    r, out = ev('<FIND-FILE "SAV;NOSUCH SAV55">')
    assert r == "#FALSE ()"
    # SPEC-FIND sees every 'file' whose name carries the substring, and the
    # compiler's blocks come in leading-digit families exactly as EDIT did
    r, out = ev('<SPEC-FIND "ITIME">')
    for line in ("ITIME\tSAV55", "1ITIME\tSAV55"):
        assert line in out
    r, out = ev('<CLISTF "FIXUP">')
    lines = [l for l in out.splitlines() if "\t" in l]
    assert len(lines) == 44 and lines == sorted(lines)
    r, out = ev('<FLIST "FIXUP">')
    assert "FREE STORAGE" in out                         # agrees with <STATUS>

    # GET-FILE extracts a 'file' content-exact: DRAGIT FIX55 out of the 1976
    # dump's FIXUP database equals the demon's between-dumps recovery copy
    # (MUDRST;DRAGIT FIX55), per the ch4.2.1 procedure.  Both sides are era
    # artifacts -- the block was lifted from 9006231's fixup.file, the copy
    # it is checked against is 9006231's own -- so this still compares MIT's
    # data with MIT's data, with no archive on the machine.
    root2 = tmp_path / "b"
    (root2 / "mudsav").mkdir(parents=True)
    os.symlink(os.path.join(ARCHIVE, "9006231", "mudsav", "fixup.file"),
               root2 / "mudsav" / "fixup.file")
    os.symlink(os.path.join(src, "sav.file"), root2 / "mudsav" / "sav.file")
    jp = pymdl.new_interpreter()
    jp.out = io.StringIO()
    jp._file_root = str(root2)
    load_tool(jp, "NEWLF")
    r = unparse(pymdl.evaluate_str(
        '<GET-FILE "FIXUP;DRAGIT FIX55" "dragit.fix55">', jp))
    assert r == "T"
    got = its36.decode((root2 / "dragit.fix55").read_bytes())
    want = its36.decode(open(os.path.join(
        ARCHIVE, "9006231", "mudrst", "dragit.fix55"), "rb").read())
    n = want[0] + 2                                  # header: [words release]
    assert want[1] == 55 and got[:n] == want[:n]

    # the FIXUP record format, validated against the release's own symbol
    # table (mudsav/squoze.tab55, (squoze, value) pairs): each record is
    # [squoze-name+flags, value,,offset, offset,,offset ..., 0] and the
    # value half-word is the symbol's release-55 address
    CH = " 0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ.$%"

    def unsquoze(w):
        v = w & ((1 << 32) - 1)
        s = ""
        for _ in range(6):
            v, r = divmod(v, 40)
            s = CH[r] + s
        return s.strip()

    tab = its36.decode(open(os.path.join(
        ARCHIVE, "7005458", "mudsav", "squoze.tab55"), "rb").read())
    sym = {unsquoze(tab[k]): tab[k + 1] for k in range(0, len(tab) - 1, 2)}
    k, seen = 2, 0
    while seen < 5 and k < n:
        name = unsquoze(want[k])
        value = want[k + 1] >> 18
        if name in sym:
            assert sym[name] == value, name
            seen += 1
        k += 2
        while k < n and want[k] != 0:                # the offset words
            k += 1
        k += 1                                       # past the terminator
    assert seen == 5


def test_use_loads_through_era_library(tmp_path):
    # §4.1.1: a STRING element of L-SEARCH-PATH names a binary library.
    # <USE> then resolves packages through the era .nlib database (via the
    # authentic LIB reader, loaded on demand): the recorded source file when
    # it exists, the datfile record otherwise, with the session personality
    # untouched.  The text catalog stays the default (empty L-SEARCH-PATH).
    import shutil
    (tmp_path / "tpack.mud").write_text(
        '<PACKAGE "TPACK">\n<ENTRY TFOO TBAR>\n'
        '<DEFINE TFOO (X) <+ .X 1>>\n<DEFINE TBAR () T>\n<ENDPACKAGE>\n')
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    load_tool(ip, "NLUP")

    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip))

    ev('<LUP-ACT "TLIB">')
    ev('<LUP-ADD-PACK "tpack.mud">')
    assert ev("<LUP-DCT>") == '"DONE"'

    # a fresh interpreter opts in via the era knob and USEs through the db
    jp = pymdl.new_interpreter()
    jp.out = io.StringIO()
    jp._file_root = str(tmp_path)
    ej = lambda s: unparse(pymdl.evaluate_str(s, jp))
    ej("<SETG MUDDLE 105>")                  # a non-default session personality
    ej('<SETG L-SEARCH-PATH ("DSK;TLIB")>')
    assert ej('<USE "TPACK">') == "USE"
    assert ej("<TFOO 41>") == "42"
    assert ej(",MUDDLE") == "105"            # ...survives the pinned-55 library ops

    # with the source hidden, the same USE falls back to the datfile record
    os.rename(tmp_path / "tpack.mud", tmp_path / "tpack.hid")
    kp = pymdl.new_interpreter()
    kp.out = io.StringIO()
    kp._file_root = str(tmp_path)
    ek = lambda s: unparse(pymdl.evaluate_str(s, kp))
    ek('<SETG L-SEARCH-PATH ("DSK;TLIB")>')
    assert ek('<USE "TPACK">') == "USE"
    assert ek('<SPNAME <GET <OBLIST? TFOO> OBLIST>>') == '"TPACK"'

    # and the REAL 1976 LIBMUD serves USE-DATFILE loads from the fixtures
    root = tmp_path / "mit"
    root.mkdir()
    shutil.copy(os.path.join(DATA, "libmud-1976.nlib"), root / "libmud.nlib")
    shutil.copy(os.path.join(DATA, "libmud-1976.dat"), root / "libmud.dat")
    mp = pymdl.new_interpreter()
    mp.out = io.StringIO()
    mp._file_root = str(root)
    em = lambda s: unparse(pymdl.evaluate_str(s, mp))
    em("<SETG MUDDLE 105>")                  # a non-default session personality
    em('<SETG L-SEARCH-PATH ("LIBMUD")>')
    em("<SETG L-USE-DATFILE T>")             # npck's USE-DATFILE preference
    assert em('<USE "HISTORY">') == "USE"
    assert em('<SPNAME <GET <OBLIST? MAKE-SAVE> OBLIST>>') == '"HISTORY"'
    assert em(",MUDDLE") == "105"            # ...survives the pinned-55 library ops


def test_era_library_default_path_dynamic_and_defer(tmp_path):
    # §4.1.1/2/3 over the REAL 1976 LIBMUD, with NO search-path setup: npck's
    # own default L-SEARCH-PATH names "LIBMUD", so a library file of that name
    # under the file root serves plain <USE>; an unbound console reference
    # dynamically loads through the authentic ENTRY-FIND ("PACKAGEs in the
    # current libraries", §4.1.2); and USE-DEFER builds its stubs from the
    # library's DEFER-FIND entry list (§4.1.3).
    import shutil
    root = tmp_path / "mit"
    root.mkdir()
    shutil.copy(os.path.join(DATA, "libmud-1976.nlib"), root / "libmud.nlib")
    shutil.copy(os.path.join(DATA, "libmud-1976.dat"), root / "libmud.dat")

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(root)
    ev = lambda s: unparse(pymdl.evaluate_str(s, ip))
    ev("<SETG L-USE-DATFILE T>")            # sources aren't on disk: datfile
    # (a) plain USE, default path: found in the era library
    assert ev('<USE "HISTORY">') == "USE"
    assert ev('<SPNAME <GET <OBLIST? MAKE-SAVE> OBLIST>>') == '"HISTORY"'

    # (b) dynamic loading: a bare reference to an ENTRY of an unloaded
    # package resolves through the era ENTRY-FIND and auto-USEs it
    jp = pymdl.new_interpreter()
    jp.out = io.StringIO()
    jp._file_root = str(root)
    ej = lambda s: unparse(pymdl.evaluate_str(s, jp))
    ej("<SETG L-USE-DATFILE T>")
    from pymdl.pkgsys import _era_entry_find
    hits = _era_entry_find(jp, "MAKE-SAVE")
    assert hits and hits[0][0] == "HISTORY"          # the library answers
    ej(",MAKE-SAVE")                                 # unbound GVAL -> dyn load
    assert ej('<SPNAME <GET <OBLIST? MAKE-SAVE> OBLIST>>') == '"HISTORY"'

    # (c) USE-DEFER: stubs from the library's DEFER-FIND, loaded on first call
    kp = pymdl.new_interpreter()
    kp.out = io.StringIO()
    kp._file_root = str(root)
    ek = lambda s: unparse(pymdl.evaluate_str(s, kp))
    ek("<SETG L-USE-DATFILE T>")
    from pymdl.pkgsys import _era_defer_find
    era = _era_defer_find(kp, "HISTORY")
    assert era is not None and "MAKE-SAVE" in era[0]
    assert ek('<USE-DEFER "HISTORY">') == "T"
    assert ek("<APPLICABLE? ,MAKE-SAVE>") == "T"     # the stub, without loading


def test_use_dbmain_is_the_real_library_when_dbs_present(tmp_path):
    # ch4.2.2: <USE "DBMAIN"> with a pure-mapping database pair under the file
    # root loads the real function library (newlf.mud) -- the answers come
    # from MUDSAV;SAV FILE / FIXUP FILE, not the pymac front.
    src = os.path.join(ARCHIVE, "9006255", "mudsav")
    (tmp_path / "mudsav").mkdir()
    for f in ("sav.file", "fixup.file"):
        os.symlink(os.path.join(src, f), tmp_path / "mudsav" / f)
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip)), ip.out.getvalue()
    r, _ = ev('<USE "DBMAIN">')
    assert r == "USE"
    r, out = ev("<STATUS>")
    assert "TOTAL NUMBER OF FILES= 44" in out        # read out of the database
    r, out = ev('<FIND-FILE "SAV;3CACS SAV55">')
    assert "3CACS\tSAV55\t" in out


def test_shipped_system_library_serves_bare_checkout():
    # §4.1.1: pymdl ships an administered SYSTEM LIBRARY -- a real era
    # .nlib/.dat pair built by the authentic LUP over the vendored tool
    # packages (tools/build_mdllib.py), served as PS:<MDLLIB> / LIBMUD; by
    # the filespec resolver.  In a BARE interpreter (no file root at all),
    # USE resolves through the genuine library machinery, dynamic loading
    # answers from the authentic ENTRY-FIND, and USE-DEFER from DEFER-FIND.
    from pymdl.pkgsys import _era_entry_find, _era_defer_find
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ev = lambda s: unparse(pymdl.evaluate_str(s, ip))
    assert ev('<USE "TRACE">') == "USE"
    assert ip.gvals.get(("DB-OPEN", "LIB")) is not None   # the era reader ran
    assert ev("<APPLICABLE? ,TRACE>") == "T"

    jp = pymdl.new_interpreter()
    jp.out = io.StringIO()
    hits = _era_entry_find(jp, "PPRINT")                  # §4.1.2 entry->package
    assert hits and hits[0][0] == "PP"

    kp = pymdl.new_interpreter()
    kp.out = io.StringIO()
    era = _era_defer_find(kp, "PP")                       # §4.1.3
    assert era is not None and "PPRINT" in era[0]
    ek = lambda s: unparse(pymdl.evaluate_str(s, kp))
    assert ek('<USE-DEFER "PP">') == "T"
    assert ek("<APPLICABLE? ,PPRINT>") == "T"             # the stub, pre-load

    # pymac packages are administered PEERS: Python is this machine's
    # compiled code, recorded in the library as .pym 'binaries' and served
    # by the same genuine machinery (files "MDLLIB;<name> PYM")
    mp = pymdl.new_interpreter()
    mp.out = io.StringIO()
    em = lambda s: unparse(pymdl.evaluate_str(s, mp))
    assert em('<USE "COMPILE">') == "USE"
    assert mp.gvals.get(("DB-OPEN", "LIB")) is not None
    assert em("<APPLICABLE? ,FILE-COMPILE>") == "T"
    hits = _era_entry_find(pymdl.new_interpreter(), "FILE-COMPILE")
    assert hits == [("COMPILE", "MDLLIB;COMPILE PYM")]

    # the manifest miss-probe answers unknown names without new db work
    # (the era reader itself is already resident: the 55 boot's nl cascade
    # <USE "LIB" ...> loads it in every session, as on real ITS MDL)
    lp = pymdl.new_interpreter()
    lp.out = io.StringIO()
    assert _era_entry_find(lp, "NO-SUCH-ENTRY-XYZ") == []
    assert lp.gvals.get(("DB-OPEN", "LIB")) is not None
