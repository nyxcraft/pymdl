"""The COMPILE package on its native path, as the book's chapter 34 states it.

Three things the era manual (5.1.1) promises of FILE-COMPILE and this package
keeps whichever compiler runs: a FUNCTION that does not compile is left
unchanged, the reason is written down, and the output file is the input with
the compiled FUNCTIONs replaced.  Measured here on the native compiler, which
needs no era material, so this runs in any checkout.

The refusal case is the one that was wrong: `<COMPILE QU <>>` on a FUNCTION
with a QUOTEd parameter let pycomp's Python `Unsupported` escape to the caller
(2026-09-10, found writing the chapter), where PYCOMPILE answered
`#FALSE (reason)` and left the FUNCTION alone.
"""

import io

import pymdl
from pymdl import unparse

SRC = """<DEFINE SQUARE (N) #DECL ((N) FIX) <* .N .N>>
<DEFINE SUMSQ (L) #DECL ((L) <LIST [REST FIX]>) <MAPF ,+ ,SQUARE .L>>
<DEFINE QU ('A) .A>
"""


def _ip(root):
    ip = pymdl.new_interpreter()
    ip._file_root = str(root)
    ip.out = io.StringIO()
    return ip


def _ev(ip, text):
    return unparse(pymdl.evaluate_str(text, ip), ip)


def test_compile_refusal_is_an_mdl_false_and_leaves_the_function(tmp_path):
    ip = _ip(tmp_path)
    _ev(ip, '<USE "COMPILE">')
    _ev(ip, "<DEFINE QU ('A) .A>")
    assert _ev(ip, "<COMPILE QU <>>") == '#FALSE ("a QUOTEd parameter")'
    assert _ev(ip, "<TYPE ,QU>") == "FUNCTION"
    assert "failed QU: a QUOTEd parameter" in ip.out.getvalue()
    rec = _ev(ip, "<PYCOMPILE-RECORD>")
    assert "QU" in rec and "QUOTEd" in rec


def test_compile_success_binds_an_rsubr_with_python_code(tmp_path):
    ip = _ip(tmp_path)
    _ev(ip, '<USE "COMPILE">')
    _ev(ip, "<DEFINE SQUARE (N) #DECL ((N) FIX) <* .N .N>>")
    assert _ev(ip, "<COMPILE SQUARE <>>") == "#RSUBR [#PYCODE SQUARE SQUARE #FALSE ()]"
    assert _ev(ip, "<TYPE ,SQUARE>") == "RSUBR"
    assert _ev(ip, "<SQUARE 7>") == "49"
    # the package's ENTRYs are not on ROOT: the corpus gate stays FALSE
    assert _ev(ip, '<LOOKUP "COMPILE" <ROOT>>') == "#FALSE ()"


def test_file_compile_writes_object_file_and_record(tmp_path):
    (tmp_path / "sq.mud").write_text(SRC)
    ip = _ip(tmp_path)
    _ev(ip, '<USE "COMPILE">')
    assert _ev(ip, '<FILE-COMPILE "sq.mud">') == '"sq.mud.py"'
    record = (tmp_path / "sq.record").read_text()
    assert "compiled SQUARE" in record
    assert "compiled SUMSQ" in record
    assert "failed QU: a QUOTEd parameter" in record
    assert record.rstrip().endswith("done: 2 of 3")
    obj = (tmp_path / "sq.mud.py").read_text()
    assert "# --- SQUARE ---" in obj and "# --- SUMSQ ---" in obj and "# --- QU ---" not in obj

    # the object file is a sidecar: reading the source runs it, so the
    # compiled FUNCTIONs replace their DEFINEs and the refused one stays
    fresh = _ip(tmp_path)
    assert _ev(fresh, '<FLOAD "sq.mud">') == '"DONE"'
    assert _ev(fresh, "<TYPE ,SQUARE>") == "RSUBR"
    assert _ev(fresh, "<TYPE ,SUMSQ>") == "RSUBR"
    assert _ev(fresh, "<TYPE ,QU>") == "FUNCTION"
    assert _ev(fresh, "<SUMSQ (1 2 3)>") == "14"
    assert _ev(fresh, "<QU <+ 1 2>>") == "<+ 1 2>"


def test_status_reports_the_group(tmp_path):
    (tmp_path / "sq.mud").write_text(SRC)
    ip = _ip(tmp_path)
    _ev(ip, '<USE "COMPILE">')
    assert _ev(ip, "<STATUS>") == "#FALSE ()"
    assert "No compilation." in ip.out.getvalue()
    _ev(ip, '<FILE-COMPILE "sq.mud">')
    _ev(ip, "<STATUS>")
    out = ip.out.getvalue()
    assert "Group: SQ" in out and "Compiled 3 of 3" in out
