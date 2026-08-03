"""MUDCOM -- MDL source comparison/checking (docs/mdl-environment ch8.1).

The original is a PDP-10 assembly program; pymdl's is a native program over the
real reader, driven by the same jcl forms (/switches, (atoms), {files}), with
the MUDCHK / MUDLST / MUDFND aliases.
"""
import io

from pymdl import mudcom

V1 = """
<DEFINE FOO (X) <+ .X 1>>
<DEFINE BAR (Y) <* .Y 2>>
<DEFMAC TWICE ('E) <FORM PROG () .E .E>>
<DEFINE USER (X) <TWICE <PRINT .X>>>
<SETG LIMIT 10>
<MSETG K 3>
<SET TMP 1>
"""

V2 = """
<DEFINE FOO (X) <+ .X 2>>
<DEFINE BAR (Y) <* .Y 2>>
<DEFMAC TWICE ('E) <FORM PROG () .E .E .E>>
<DEFINE USER (X) <TWICE <PRINT .X>>>
<SETG LIMIT 10>
<MSETG K 4>
<DEFINE NEW () 9>
"""


def _run(args):
    buf = io.StringIO()
    rc = mudcom.main(args, out=buf)
    return rc, buf.getvalue()


def _files(tmp_path):
    a = tmp_path / "v1.mud"; a.write_text(V1)
    b = tmp_path / "v2.mud"; b.write_text(V2)
    return str(a), str(b)


def test_compare_reports_removed_changed_inserted(tmp_path):
    a, b = _files(tmp_path)
    rc, out = _run([a, b, "/T"])
    assert rc == 0
    assert "LVAL TMP removed" in out
    assert "FUNCTION FOO changed" in out          # body differs
    assert "MACRO TWICE changed" in out
    assert "GVAL K changed" in out                # MSETG = SETG + MANIFEST (ch8.1)
    assert "MANIFEST K changed" in out
    assert "FUNCTION BAR" not in out              # identical: not reported
    assert "FUNCTION NEW inserted" in out
    assert "Totals: 1 removed, 4 changed, 1 inserted" in out


def test_m_switch_propagates_macro_changes(tmp_path):
    # /M: a FUNCTION calling a changed MACRO/MANIFEST is itself "changed",
    # reported with the culprit (ch8.1).
    a, b = _files(tmp_path)
    rc, out = _run(["/M", a, b])
    assert rc == 0
    assert "FUNCTION USER changed (calls changed TWICE)" in out


def test_forced_changed_atoms_jcl(tmp_path):
    # (atom ...) before the file names: consider those FUNCTIONs changed.
    a, b = _files(tmp_path)
    rc, out = _run(["(BAR)", a, b])
    assert rc == 0
    assert "FUNCTION BAR changed" in out          # identical, but forced


def test_mudchk_syntax_check(tmp_path):
    # MUDCHK file == MUDCOM /C file: report syntax errors with line numbers.
    bad = tmp_path / "bad.mud"
    bad.write_text("<DEFINE OK () 1>\n<DEFINE BROKEN (X <+ .X>\n<SETG FINE 2>\n")
    buf = io.StringIO()
    assert mudcom.main_mudchk([str(bad)], out=buf) == 1
    assert "bad.mud:2:" in buf.getvalue()
    good = tmp_path / "good.mud"; good.write_text("<DEFINE OK () 1>\n")
    buf = io.StringIO()
    assert mudcom.main_mudchk([str(good)], out=buf) == 0
    assert "no syntax errors" in buf.getvalue()


def test_mudlst_lists_functions_and_gvals(tmp_path):
    # MUDLST file == MUDCOM /L file: all FUNCTIONs and GVALs in the file.
    a, _ = _files(tmp_path)
    buf = io.StringIO()
    assert mudcom.main_mudlst([a], out=buf) == 0
    out = buf.getvalue()
    assert "FUNCTION FOO" in out and "FUNCTION BAR" in out
    assert "GVAL LIMIT" in out and "GVAL K" in out
    assert "LVAL" not in out                      # /L lists FUNCTIONs and GVALs


def test_mudfnd_finds_atoms_in_files(tmp_path):
    # MUDFND atom... {file file}: search the files for those FUNCTIONs/GVALs.
    a, b = _files(tmp_path)
    buf = io.StringIO()
    assert mudcom.main_mudfnd(["FOO", "LIMIT", "{%s}" % a], out=buf) == 0
    out = buf.getvalue()
    assert "FUNCTION FOO found in" in out and "GVAL LIMIT found in" in out
    buf = io.StringIO()
    assert mudcom.main_mudfnd(["NOSUCH", "{%s}" % a], out=buf) == 1
    assert "nothing found" in buf.getvalue()


def test_command_file_jcl(tmp_path):
    # "file" in the jcl splices further commands read from that file (ch8.1).
    a, b = _files(tmp_path)
    cmd = tmp_path / "cmds"
    cmd.write_text("(BAR) {%s}\n" % a)
    rc, out = _run(['"%s"' % cmd])
    assert rc == 0
    assert "FUNCTION BAR found in" in out
