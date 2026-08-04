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
    assert ev('<PACKAGE-FIND!-LIB "PP" "LIBMUD-1976 NLIB">') == '"DSK:MUDBUG;PPRINT FBIN"'
    assert ev('<PACKAGE-FIND!-LIB "HISTORY" "LIBMUD-1976 NLIB">') == \
        '"DSK:LIBRM2;HISTOR NBIN"'
    assert ev('<PACKAGE-FIND!-LIB "NO-SUCH-PKG" "LIBMUD-1976 NLIB">') == '#FALSE ()'
    # ENTRY-FIND: which package exports PPRINT?  (an RENTRY of PP)
    assert ev('<ENTRY-FIND!-LIB "PPRINT" "LIBMUD-1976 NLIB">') == \
        '("PP" "DSK:MUDBUG;PPRINT FBIN" #FALSE () T)'
    # DEFER-FIND: the full 1976 manifest of a package
    d = ev('<DEFER-FIND!-LIB "HISTORY" "LIBMUD-1976 NLIB">')
    assert d == ('[#FALSE () "HISTORY" "DSK:LIBRM2;HISTOR NBIN" '
                 '("SCRIPT-HISTORY" "HISTORY" "LONG-TERM-HISTORY" "MAKE-SAVE") ()]')
    # PP's 1976 RENTRY list contains the same names our vendored pprint.mud has
    d = ev('<DEFER-FIND!-LIB "PP" "LIBMUD-1976 NLIB">')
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
    assert ev('<TYPE ,DMX.MAKE!-DMX>') == 'RSUBR-ENTRY'
    assert '"VALUE" DMX!-DMX FIX FIX "OPTIONAL" FIX' in ev('<3 ,DMX.MAKE!-DMX>')
    assert ev('<DATFILE-LOAD "INV" "LIBMUD-1976 NLIB">') == '"INV"'
    assert ev('<TYPE ,INV-INSERT!-INV>') == 'RSUBR-ENTRY'
    assert 'INVERSION' in ev('<3 ,INV-INSERT!-INV>')       # the era DECL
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
    assert ev('<TYPE ,READST!-IDFL>') == 'RSUBR'
    assert ev('<TYPE <1 ,READST!-IDFL>>') == 'PCODE'
    assert ev('<1 ,READST!-IDFL>') == '%<PCODE "1DFL" 0>'
    assert ev('<3 ,READST!-IDFL>') == '#DECL ("VALUE" FIX STRING CHANNEL)'
    assert ev('<TYPE ,DFL!-DFL>') == 'RSUBR-ENTRY'
    assert ev('<TYPE ,UN-DFL!-DFL>') == 'RSUBR-ENTRY'


_CORPUS_7005458 = os.path.expanduser("~/mdl-1971-1987/mdl/7005458")


@pytest.mark.skipif(not os.path.isdir(_CORPUS_7005458),
                    reason="era corpus not present")
def test_sav_pure_code_disassembles():
    # the FBIN triad end to end against the real 1976 archive: FLOAD the FBIN,
    # pull its pure-code block from mudsav/sav.file via SAV-BLOCK, graft it
    # into the real reference vector with the manual's own 19.6 idiom
    # (<CHTYPE ,name VECTOR> / PUT / <RSUBR .V>), and UNASSM renders the
    # purified 1976 code -- line-for-line the surviving hand source of READST
    # (dfl.hand: <CAIL A* 100> is *144* octal, the MQUOTE <RGLOC MUDDLE>
    # prologue, the SIN-vs-buffer branches).
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = _CORPUS_7005458
    load_tool(ip, "PP")
    load_tool(ip, "UNASSM")
    def ev(s):
        return unparse(pymdl.evaluate_str(s, ip))
    ev('<USE "UNASSM">')
    ev('<FLOAD "MUDBUG;DFL FBIN">')
    assert ev('<TYPE <SET C <SAV-BLOCK "1DFL" "MUDSAV;SAV FILE">>>') == 'CODE'
    assert ev('<LENGTH .C>') == '1024'
    ev('<SET V <CHTYPE ,READST!-IDFL VECTOR>>')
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
