"""The authentic LIBMUD library database (env-manual ch4.1.6).

The vendored LIB package (libmud/nlib.17, Lebling's library system) runs in
pymdl over builtin stand-ins for its hand-assembled crufties, and answers
queries from a REAL era library: tests/data/libmud-1976.nlib is a pristine
copy of mdl-1971-1987/mdl/9006231/libmud/libmud.nlib (the MIT-DM LIBMUD
database, 302 packages / 2389 function entries), stored in itstar's
evacuated 36-bit format (its36.py)."""
import io
import os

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
