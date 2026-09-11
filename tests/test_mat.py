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
    for sym, typ in (
        ("AREA", "Function"),
        ("SQUARE", "Function"),
        ("TWICE", "Function"),
        ("PI", "Gval"),
    ):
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
    # is written down in matxgp.mud's own header instead.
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


# --- pymdl's own /X and /F (ch8.2.1) -----------------------------------------

MATXGP = os.path.join(os.path.dirname(pymdl.__file__), "mdl", "matxgp.mud")


def _run_mat_xgp(tmp_path, jcl):
    """As _run_mat, but with pymdl's MAT extension loaded over the era MAT.

    A FRESH interpreter per run, deliberately: the vendored MAT is
    single-run per session -- a second <MAT> in one interpreter signals
    OUT-OF-BOUNDS, with the corpus file untouched and no extension loaded.
    That is the era program's own state, kept as it is.
    """
    (tmp_path / "test.mud").write_text(SAMPLE)
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    assert load_source(ip, path=MAT).ok
    rep = load_source(ip, path=MATXGP)
    assert rep.ok == rep.total, rep
    pymdl.evaluate_str('<USE "MAT">', ip)
    pymdl.evaluate_str('<USE "MATXGP">', ip)
    return ip, pymdl.evaluate_str(jcl, ip)


def _g(ip, form):
    return pymdl.unparse(pymdl.evaluate_str(form, ip))


def test_x_switch_names_the_output_file_xgp(tmp_path):
    """8.2: the output second name depends on whether /X was used.

    The era MAT signals `Unrecognized Switch /X`; this revision predates the
    manual's.  In it the output second name is ,TITLE2 (MY-OPEN opens
    <OPEN "PRINT" fn1 ,TITLE2>), defaulting to "MAT", so /X sets it "XGP".
    """
    ip, result = _run_mat_xgp(tmp_path, '<MAT "test.mud/X">')
    assert pymdl.unparse(result) == '"DONE"'
    assert _g(ip, ",XGP?") == "T"
    assert (tmp_path / "foo.xgp").exists()
    assert not (tmp_path / "foo.mat").exists()


def test_without_x_the_output_is_unchanged(tmp_path):
    ip, result = _run_mat_xgp(tmp_path, '<MAT "test.mud">')
    assert pymdl.unparse(result) == '"DONE"'
    assert _g(ip, ",XGP?") == "#FALSE ()"
    assert (tmp_path / "foo.mat").exists()
    assert not (tmp_path / "foo.xgp").exists()


def test_f_switch_records_fonts_and_performs_an_x(tmp_path):
    """8.2.1: /F names text, header and comment fonts, and implies /X."""
    ip, _ = _run_mat_xgp(tmp_path, '<MAT "test.mud/F[BIG,SMALL,ITAL]">')
    assert _g(ip, ",XGP-FONTS") == '("BIG" "SMALL" "ITAL")'
    assert _g(ip, ",XGP?") == "T"  # /F causes a /X
    assert (tmp_path / "foo.xgp").exists()


def test_f_defaults_each_missing_font_to_20fg(tmp_path):
    """8.2.1 gives 20FG as THE default font, so a short list fills with it."""
    ip, _ = _run_mat_xgp(tmp_path, '<MAT "test.mud/F[BIG]">')
    assert _g(ip, ",XGP-FONTS") == '("BIG" "20FG" "20FG")'
    ip, _ = _run_mat_xgp(tmp_path, '<MAT "test.mud/F">')  # bare /F, no [..]
    assert _g(ip, ",XGP-FONTS") == '("20FG" "20FG" "20FG")'
    assert _g(ip, ",XGP?") == "T"


def test_the_xgp_switches_change_no_output_byte(tmp_path):
    """The listing is IDENTICAL with and without /X and /F.

    This is the whole claim of the naming-only reading: pymdl has no XGP, no
    KST font survives anywhere in the corpus, and the fonts are recorded
    rather than rendered.  If this test ever fails, someone has started
    inventing a raster format.
    """
    _run_mat_xgp(tmp_path, '<MAT "test.mud">')
    plain = (tmp_path / "foo.mat").read_text()
    (tmp_path / "foo.mat").unlink()
    _run_mat_xgp(tmp_path, '<MAT "test.mud/F[BIG,SMALL,ITAL]">')
    assert (tmp_path / "foo.xgp").read_text() == plain


def test_other_switches_still_reach_the_era_mat(tmp_path):
    """Stripping /X and /F must leave the rest of the jcl alone."""
    ip, result = _run_mat_xgp(tmp_path, '<MAT "test.mud/C/X">')
    assert pymdl.unparse(result) == '"DONE"'
    out = (tmp_path / "foo.xgp").read_text()
    assert "Cross Reference" in out or "SQUARE" in out


def test_loading_the_extension_twice_does_not_recurse(tmp_path):
    """MAT-ERA is captured once.

    The wrapper SETGs the same atom the era package exported, so a second
    load would capture the WRAPPER as the original and recurse until the
    stack went.
    """
    (tmp_path / "test.mud").write_text(SAMPLE)
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    load_source(ip, path=MAT)
    load_source(ip, path=MATXGP)
    rep = load_source(ip, path=MATXGP)
    assert rep.ok == rep.total, rep
    pymdl.evaluate_str('<USE "MAT">', ip)
    pymdl.evaluate_str('<USE "MATXGP">', ip)
    assert pymdl.unparse(pymdl.evaluate_str('<MAT "test.mud/X">', ip)) == '"DONE"'
    assert (tmp_path / "foo.xgp").exists()


def test_use_reaches_the_loose_programs(tmp_path):
    """ch8.2/8.3: MAT and INQUIRE are packages a user USEs.

    They live at the root of the vendored MDL tree rather than in mudbug/ or
    mprog/ -- MAT came off 5609/mdllib and INQUIRE off 9006255/mprog2, and
    neither is a debugging tool or one of pymdl's own library packages -- so
    the package search never reached them and <USE "MAT"> answered
    PACKAGE MAT NOT-FOUND (found writing the book's chapter 32, 2026-09-10).
    Loading MAT by an explicit path, as the tests above do, always worked.
    """
    import io

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    assert pymdl.unparse(pymdl.evaluate_str('<USE "MAT">', ip)) == "USE"
    assert pymdl.unparse(pymdl.evaluate_str("<TYPE ,MAT>", ip)) == "FUNCTION"

    jp = pymdl.new_interpreter()
    jp.out = io.StringIO()
    assert pymdl.unparse(pymdl.evaluate_str('<USE "INQUIRE">', jp)) == "USE"
    assert pymdl.unparse(pymdl.evaluate_str("<TYPE ,INQUIRE>", jp)) == "FUNCTION"
