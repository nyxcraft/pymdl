"""MAT -- Muddle ATsign, the portable MDL cross-reference listing program
(K. Shane Hartman, MIT LCS, version 1.4, 1982), vendored verbatim under
src/pymdl/mdl/mat.mud.

MAT reads MDL source files and writes a formatted listing: a big-letter title
banner, the numbered source with per-line cross-references, a symbol table, and
(with /C) a cross-reference listing.  Running the real program end-to-end
exercises a lot of the I/O and structure machinery -- file CHANNELs, READSTRING
with an end-of-file routine, the CHANNEL name slots (MAKE-FILENAME rebuilds
"DEV:<DIR>NAME.EXT" from them), MAPF/MAPR, and the STRING-BUFFER jcl parser.
"""
import os

import pymdl
from pymdl.loader import load_source

MAT = os.path.join(os.path.dirname(pymdl.__file__), "mdl", "mat.mud")

SAMPLE = """<DEFINE SQUARE (N) #DECL ((N) FIX) <* .N .N>>
<DEFINE TWICE (N) <+ .N .N>>
<SETG PI 3>
<DEFINE AREA (R) <* ,PI <SQUARE .R>>>
"""


def _run_mat(tmp_path, jcl):
    (tmp_path / "test.mud").write_text(SAMPLE)
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    rep = load_source(ip, path=MAT)
    # the whole package loads (it is a single <PACKAGE "MAT"> ... <ENDPACKAGE>)
    assert rep.ok == rep.total, rep
    pymdl.evaluate_str('<USE "MAT">', ip)
    result = pymdl.evaluate_str(jcl, ip)
    return ip, result


def test_mat_cross_reference_listing(tmp_path):
    ip, result = _run_mat(tmp_path, '<MAT "test.mud/C">')
    assert pymdl.unparse(result) == '"DONE"'

    # MAT names the record file from the default TITLE1/TITLE2 ("FOO"/"MAT").
    out = (tmp_path / "foo.mat").read_text()

    # title banner (BIGPRINT) spells the file name FN1="TEST", FN2="MUD" in
    # big letters -- proves the single-filespec split into CHANNEL slots 3/4.
    assert "Muddle Atsign Listing for" in out
    assert "TTT" in out and "MMM" in out

    # the page header is rebuilt by MAKE-FILENAME from the CHANNEL name slots:
    # <9 ch> device, <10 ch> directory, <3 ch> name, <4 ch> extension.
    assert "DSK:<" in out and "test.mud" in out

    # numbered source listing, with cross-refs in the left margin: line 0004
    # (AREA) references PI (defined 0003) and SQUARE (defined 0001).
    assert "0004" in out and "<DEFINE AREA" in out

    # symbol table with each symbol's definition location and type
    assert "Symbol Table" in out
    for sym, typ in (("AREA", "Function"), ("SQUARE", "Function"),
                     ("TWICE", "Function"), ("PI", "Gval")):
        assert sym in out and typ in out

    # the /C cross-reference listing: SQUARE is referenced from AREA
    assert "Cross Reference Listing" in out
    idx = out.index("Cross Reference Listing")
    assert "SQUARE" in out[idx:] and "AREA" in out[idx:]


def test_mat_symbol_table_only(tmp_path):
    # /N -> symbol table only (no cross-reference listing section)
    ip, result = _run_mat(tmp_path, '<MAT "test.mud/N">')
    assert pymdl.unparse(result) == '"DONE"'
    out = (tmp_path / "foo.mat").read_text()
    assert "Symbol Table" in out
    assert "Cross Reference Listing" not in out


def test_mat_rejects_the_xgp_switches_this_revision_never_had(tmp_path):
    # ch8.2.1 documents /X (XGP output) and /F[fonts] (XGP fonts, implies /X).
    # The MAT we run does not implement them -- and it is the ONLY MAT source
    # that survives: 5609/mdllib/mat.mud.1, the sole hit for mat.* across the
    # whole archive, with zero occurrences of "XGP" in it.  So the manual
    # describes a later revision than any tape preserved.
    #
    # pymdl used to ADD the switches to the vendored file.  That is the wrong
    # direction: it edits the corpus to implement something the corpus never
    # had, and it hides the fact.  The file is the tape's now; the difference
    # is written down in docs/mdl-environment/gap.md instead.
    import io
    from pymdl.env import MDLError
    for jcl in ('<MAT "test.mud/X/C">', '<MAT "test.mud/F[20FG,25FG,20FG]/C">'):
        (tmp_path / "test.mud").write_text(SAMPLE)
        ip = pymdl.new_interpreter()
        ip._file_root = str(tmp_path)
        load_source(ip, path=MAT)
        pymdl.evaluate_str('<USE "MAT">', ip)
        ip.out = io.StringIO()
        try:
            pymdl.evaluate_str(jcl, ip)
        except MDLError as e:
            assert "Unrecognized Switch" in e.message
        else:
            raise AssertionError("expected MAT to reject " + jcl)
    # and the switches it DOES have still work
    (tmp_path / "test.mud").write_text(SAMPLE)
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    load_source(ip, path=MAT)
    pymdl.evaluate_str('<USE "MAT">', ip)
    ip.out = io.StringIO()
    assert pymdl.unparse(pymdl.evaluate_str('<MAT "test.mud/C">', ip)) == '"DONE"'
    assert "Muddle Atsign Listing for" in (tmp_path / "foo.mat").read_text()
