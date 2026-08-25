"""The Library System (docs/mdl-environment ch4).

pymdl loads the authentic package system (npck) plus PACKAGE "L" (libmud/nl.2)
at interpreter startup.  The file-based library utilities (L-LISTE, L-FILE, ...)
need the on-disk binary library and so define-but-don't-run here, but the two
library-INdependent utilities -- L-OBL (an atom's home OBLIST, ch4.1.8) and
L-PATH (the OBLISTs in the current path) -- work, resting on the OBLIST->name
association (<GET oblist OBLIST>).
"""
import io
import os

import pymdl
from pymdl.reader import Reader
from pymdl import eval as _ev
from pymdl.printer import unparse

DATA = os.path.join(os.path.dirname(__file__), "data")


def _ip():
    ip = pymdl.new_interpreter()
    _ev.evaluate(ip, Reader('<USE "L">', ip).read())
    return ip


def ev(ip, s):
    return unparse(_ev.evaluate(ip, Reader(s, ip).read()))


def _define_package(ip):
    # a tiny PACKAGE with one ENTRY (PUB) and one internal atom (PRIV), loaded
    # form by form the way a real file load does.
    for form in ('<PACKAGE "TP">', "<ENTRY PUB>", "<SETG PUB 1>",
                 "<SETG PRIV 2>", "<ENDPACKAGE>"):
        _ev.evaluate(ip, Reader(form, ip).read())


def test_use_exposes_entries_not_internals():
    # docs/mdl-environment 2.3 / 4: plain USE splices a PACKAGE's ENTRY oblist --
    # its entries are visible, its internal atoms are not.
    ip = pymdl.new_interpreter()
    _define_package(ip)
    ev(ip, '<USE "TP">')
    assert ev(ip, ",PUB") == "1"                       # entry visible
    try:
        ev(ip, ",PRIV"); assert False, "PRIV should be hidden after plain USE"
    except Exception:
        pass


def test_use_total_also_exposes_internals():
    # docs/mdl-environment 4.1.4: USE-TOTAL additionally splices the PACKAGE's
    # internal OBLIST, so its internal atoms become accessible too.
    ip = pymdl.new_interpreter()
    _define_package(ip)
    ev(ip, '<USE-TOTAL "TP">')
    assert ev(ip, ",PUB") == "1"                       # entry
    assert ev(ip, ",PRIV") == "2"                      # internal, exposed by USE-TOTAL


def test_translate_registry_and_listing():
    # docs/mdl-environment 4.1.5: TRANSLATE records a name->name mapping in
    # L-TRANSLATIONS; TRANSLATIONS lists it; UNTRANSLATE removes it.
    ip = pymdl.new_interpreter()
    assert ev(ip, '<TRANSLATE "FOO" "BAR">') == '"BAR"'
    assert ev(ip, ",L-TRANSLATIONS") == '("FOO" "BAR")'
    assert ev(ip, '<UNTRANSLATE "FOO">') == '"FOO"'
    assert ev(ip, ",L-TRANSLATIONS") == "()"


def test_translate_redirects_use():
    # docs/mdl-environment 4.1.5: <TRANSLATE old new> makes <USE old> behave as if
    # the named PACKAGE were new -- so USEing the alias splices new's oblist.
    ip = pymdl.new_interpreter()
    _define_package(ip)
    ev(ip, '<TRANSLATE "ALIAS" "TP">')
    ev(ip, '<USE "ALIAS">')
    assert ev(ip, ",PUB") == "1"                       # resolved through the translation


def test_oblist_carries_its_name():
    # the reverse association the doc's L-OBL relies on: <GET oblist OBLIST> is
    # the OBLIST's name ATOM (ch15.2.2).  Both the standard oblists and one made
    # by MOBLIST carry it.
    ip = pymdl.new_interpreter()
    ev(ip, "<SETG MYV 1>")
    assert ev(ip, "<GET <OBLIST? MYV> OBLIST>") == "INITIAL"
    assert ev(ip, "<GET <1 .OBLIST> OBLIST>") == "INITIAL"
    assert ev(ip, "<GET <2 .OBLIST> OBLIST>") == "ROOT"
    assert ev(ip, "<GET <MOBLIST FOO 1> OBLIST>") == "FOO"      # round-trips


def test_l_obl_reports_home_oblist():
    # docs/mdl-environment 4.1.8: <L-OBL atom> is <GET <OBLIST? atom> OBLIST> --
    # the name of the atom's home OBLIST.
    ip = _ip()
    assert ev(ip, "<APPLICABLE? ,L-OBL>") == "T"
    ev(ip, "<SETG MYV 1>")
    assert ev(ip, "<L-OBL MYV>") == "INITIAL"


def test_l_path_prints_current_oblist_path():
    # docs/mdl-environment 4.1.8: <L-PATH> prints the names of the OBLISTs in the
    # current OBLIST path; INITIAL and ROOT are always present.
    ip = _ip()
    assert ev(ip, "<APPLICABLE? ,L-PATH>") == "T"
    buf = io.StringIO(); ip.out = buf
    _ev.evaluate(ip, Reader("<L-PATH>", ip).read())
    ip.out = None
    out = buf.getvalue()
    assert "INITIAL" in out and "ROOT" in out


def test_insert_relocates_atom_preserving_value():
    # manual ch15: <INSERT atom oblist> re-homes THAT atom (identity + value),
    # so <INSERT <REMOVE a> ob> moves it without losing its GVAL.
    ip = pymdl.new_interpreter()
    ev_ = lambda s: pymdl.evaluate_str(s, ip)
    ev_("<SETG SRC <MOBLIST OSRC 1>>"); ev_("<SETG DST <MOBLIST ODST 1>>")
    ev_('<SETG A <INSERT "FOO" ,SRC>>')          # fresh atom FOO in SRC
    ev_("<SETG ,A 99>")                           # give it a value
    ev_("<SETG R <REMOVE ,A ,SRC>>")
    assert ev(ip, "<==? ,R ,A>") == "T"          # REMOVE returns the atom
    ev_("<SETG J <INSERT ,A ,DST>>")
    assert ev(ip, "<==? ,J ,A>") == "T"          # same atom back
    assert ev(ip, '<==? <LOOKUP "FOO" ,DST> ,A>') == "T"
    assert ev(ip, "<GVAL ,A>") == "99"           # value preserved across the move
    # a STRING argument still creates a fresh atom
    assert ev(ip, '<TYPE <INSERT "BAR" ,SRC>>') == "ATOM"


def test_ch15_endblock_insert_parse_lookup():
    # ch15 closes: ENDBLOCK returns the restored OBLIST path; INSERT errors on a
    # duplicate PNAME (find-or-create is <OR <LOOKUP> <INSERT>>); PARSE/LPARSE honor
    # the look-up OBLIST argument.
    import pytest
    ip = pymdl.new_interpreter()
    ev = lambda s: unparse(pymdl.evaluate_str(s, ip))
    ev('<SETG OB <MOBLIST MYOB 13>>')
    # ENDBLOCK -> the resultant LIST of OBLISTs (15.6)
    ev('<SETG OBX <MOBLIST OBX 13>>'); ev('<BLOCK (,OBX <ROOT>)>')
    assert ev('<TYPE <ENDBLOCK>>') == 'LIST'
    # INSERT duplicate errors (15.7.6)
    ev('<INSERT "K" ,OB>')
    with pytest.raises(Exception):
        ev('<INSERT "K" ,OB>')
    assert ev('<==? <OR <LOOKUP "K" ,OB> <INSERT "K" ,OB>> <LOOKUP "K" ,OB>>') == 'T'
    # PARSE/LPARSE look-up OBLIST arg (15.7.2) -- atoms intern there, not .OBLIST
    assert ev('<==? <OBLIST? <PARSE "WW" 10 ,OB>> ,OB>') == 'T'
    assert ev('<==? <OBLIST? <1 <LPARSE "XX" 10 ,OB>>> ,OB>') == 'T'
    assert ev('<==? <OBLIST? <PARSE "ZZ" 10 (,OB)>> ,OB>') == 'T'  # LIST-of-oblists form
    assert ev('<==? <OBLIST? <PARSE "YY">> <1 .OBLIST>>') == 'T'   # no arg -> default


def test_dynamic_loading(tmp_path):
    # ch4.1.2: applying (or GVALing) an undefined ATOM on the INITIAL OBLIST whose
    # PNAME is an ENTRY of a not-yet-loaded PACKAGE auto-loads that PACKAGE and
    # continues with the entry's value (the source-derived ENTRY->PACKAGE index).
    import pytest
    (tmp_path / "greeter.mud").write_text(
        '<PACKAGE "GREETER"><ENTRY GREET GREETING>'
        '<DEFINE GREET (N) <STRING "hi " .N>><SETG GREETING "yo"><ENDPACKAGE>\n')
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)            # default L-SEARCH-PATH has [] (SNAME)
    assert ev(ip, '<GASSIGNED? GREET>') == '#FALSE ()'
    assert ev(ip, '<GREET "bob">') == '"hi bob"'    # undefined call -> auto-load + apply
    assert ev(ip, ',GREETING') == '"yo"'            # undefined GVAL -> auto-load
    # L-NO-MAGIC disables it (ch4.1.2)
    ip2 = pymdl.new_interpreter(); ip2._file_root = str(tmp_path)
    ev(ip2, '<SETG L-NO-MAGIC T>')
    with pytest.raises(Exception):
        ev(ip2, '<GREET "x">')
    # a name in no package still errors normally
    with pytest.raises(Exception):
        ev(ip, '<NO-SUCH-FN 1>')


def test_pymac_library(tmp_path):
    # ch4: a pymdl-native "library" = a directory of pymac modules (Python
    # stand-ins for compiled PACKAGEs).  USE / dynamic loading bring them in by
    # name, and the read-only L-* utilities (ch4.1.8) report on the catalog.
    (tmp_path / "mathx.py").write_text(
        'PACKAGE = "MATHX"\nENTRIES = ["SQUARE"]\n'
        'def register(interp):\n'
        '    from pymdl.pymaclib import define_entry\n'
        '    from pymdl import types as T\n'
        '    define_entry(interp, "SQUARE", lambda i, a: T.Fix(a[0].value * a[0].value))\n')
    (tmp_path / "greet.py").write_text(
        'PACKAGE = "GREET"\nENTRIES = ["HELLO"]\n'
        'def register(interp):\n'
        '    from pymdl.pymaclib import define_entry\n'
        '    from pymdl import types as T\n'
        '    define_entry(interp, "HELLO", lambda i, a: T.String("hi " + a[0].value))\n')
    ip = pymdl.new_interpreter()
    ip._pymac_dirs = [str(tmp_path)]
    # explicit USE loads the pymac package; its ENTRY is then callable
    assert ev(ip, '<USE "MATHX">') == 'USE'
    assert ev(ip, '<SQUARE 7>') == '49'
    # dynamic loading: an undefined ENTRY auto-loads its pymac package (ch4.1.2)
    assert ev(ip, '<HELLO "bob">') == '"hi bob"'
    # read-only library utilities over the catalog (ch4.1.8)
    ev(ip, '<USE "L">')
    assert ev(ip, '<L-COUNTP>') == '11'  # two pymacs + built-in LUP/DBMAIN/COMPILE/SQUOZE/SORTX
                                         # + TEMPLATE/TEMHLP/TEMHAK (ch6.6) + PRIMHK
    assert ev(ip, '<L-COUNTE>') == '31'  # their entries + LUP 7 + DBMAIN 8 + COMPILE 5
                                         # + TEMPLATE 1 + TEMHLP 6 + TEMHAK 2
    assert ev(ip, '<L-FIND "HELLO">') == '![["GREET" "%s"]!]' % tmp_path.name
    assert 'greet.py' in ev(ip, '<L-FILE "GREET">')


def test_use_defer_pymac(tmp_path):
    # ch4.1.3: USE-DEFER makes a pymac PACKAGE's ENTRYs available without loading
    # its body; the first call to an entry loads the PACKAGE (thunk trampoline).
    (tmp_path / "greet.py").write_text(
        'PACKAGE = "GREET"\nENTRIES = ["HELLO"]\n'
        'def register(interp):\n'
        '    from pymdl.pymaclib import define_entry\n'
        '    from pymdl import types as T\n'
        '    interp.setg("GREET-LOADED", T.Atom("T"), None)\n'
        '    define_entry(interp, "HELLO", lambda i, a: T.String("hi " + a[0].value))\n')
    ip = pymdl.new_interpreter(); ip._pymac_dirs = [str(tmp_path)]
    assert ev(ip, '<USE-DEFER "GREET">') == 'T'
    assert ev(ip, '<GASSIGNED? GREET-LOADED>') == '#FALSE ()'   # not loaded yet
    assert ev(ip, '<HELLO "bob">') == '"hi bob"'                # first call -> load
    assert ev(ip, '<GASSIGNED? GREET-LOADED>') == 'T'           # now loaded
    assert ev(ip, '<HELLO "sue">') == '"hi sue"'                # real entry, cached


def test_datfile_library():
    # ch4.1.6: a real `.dat` datfile -- 100332/commud's libmud.dat.281, a COMMUD
    # USER library (not a system one), vendored under its own ITS sname; plain MDL
    # text) backs the catalog + USE-DATFILE.  USE-DATFILE applies a package's
    # compile-time side effects (NEWTYPE/data OFFSETs) and defers function bodies.
    import os, pytest
    datfile = os.path.join(DATA, "libmud-commud-100332.dat")
    ip = pymdl.new_interpreter()
    ip._datfiles = [datfile]
    ev(ip, '<USE "L">')
    assert ev(ip, '<L-COUNTP>') == '68'  # datfile packages + the built-in pymacs
    assert ev(ip, '<L-FIND "SHOW-TAILOR">') == '![["R-TAIL" "LIBMUD"]!]'
    # USE-DATFILE applies side effects: V-DEFS defines NEWTYPE VIEW + OFFSET VWIDTHS
    assert ev(ip, '<VALID-TYPE? VIEW>') == '#FALSE ()'
    ev(ip, '<USE-DATFILE "V-DEFS">')
    assert ev(ip, '<VALID-TYPE? VIEW>') != '#FALSE ()'          # NEWTYPE now defined
    assert ev(ip, ',VWIDTHS') == "%<OFFSET 19 VIEW!-V-DEFS>"    # data entry (OFFSET) set
    # a function entry is deferred; with no pymac body, calling it errors
    ev(ip, '<USE-DATFILE "R-TAIL">')
    with pytest.raises(Exception):
        ev(ip, '<SHOW-TAILOR>')


def test_one_library_under_both_names_and_the_era_database_as_era_material():
    # ch4.1: LIBMUD; (ITS) and PS:<MDLLIB> (Tenex) are the two names npck's
    # default L-SEARCH-PATH gives the SAME system library, and here that is
    # ours -- the LUP-built pair over our own packages.
    #
    # The MIT-DM installation's own 257-package database used to be served at
    # LIBMUD; ahead of it.  That made a foreign installation's index the
    # environment's library, and an index holds POINTERS (ch4) into a purified
    # group we do not have: <USE "DATIME"> answered with RSUBR-ENTRYs that died
    # on the first call.  It is era material now, read as such.
    import io
    import os as _os
    from pymdl import types as T
    from pymdl.subrs.system import _candidate_paths
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    from pymdl.mudbug import load_tool
    load_tool(ip, "NLIB")
    ev(ip, '<USE "LIB">')
    # both names, one library: PP is ours, HOSTS was only ever the era's
    for spec in ('LIBMUD;LIBMUD NLIB', 'MDLLIB;LIBMUD NLIB'):
        assert ev(ip, '<PACKAGE-FIND!-LIB!-PACKAGE "PP" "%s">' % spec) != '#FALSE ()'
        assert ev(ip, '<PACKAGE-FIND!-LIB!-PACKAGE "HOSTS" "%s">' % spec) == '#FALSE ()'
    # and LIBMUD; still reaches the library system's own SOURCES, as the era
    # directory held them beside the database
    assert any(_os.path.isfile(p) for p in
               _candidate_paths(ip, [T.String("LIBMUD;NPCK 26")]))
    # the era database is still READ -- by the authentic LIB package, from the
    # era-material directory, which is what it is good for
    era = _os.path.join(DATA, "libmud-9006255.dat")
    txt = open(era, "rb").read().decode("latin-1")
    assert txt.count('<PACKAGE "') == 257
    assert '<PACKAGE "LSRTNS">' in txt      # the only record of that vintage


def test_lup_library_maintenance(tmp_path):
    # ch4.1.10: the "LUP" package maintains a library -- a catalog of package ->
    # source-file pointers (like LIBMUD, it points at files, never contains
    # bodies).  Activation copies-and-locks; changes publish only at LUP-DCT.
    (tmp_path / "mypkg.mud").write_text(
        '<PACKAGE "MYPKG">\n<ENTRY HELLO-FN>\n'
        '<DEFINE HELLO-FN () 123>\n<ENDPACKAGE>\n')
    lib = str(tmp_path / "testlib.cat")
    ip = pymdl.new_interpreter()
    assert ev(ip, '<USE "LUP">') == 'USE'            # a built-in library package
    assert ev(ip, '<LUP-ACT "%s">' % lib) == 'T'     # created + activated
    assert ev(ip, '<LUP-ADD-PACK "%s">' % (tmp_path / "mypkg.mud")) == 'T'
    # re-adding without update? is refused ("not otherwise allowed")
    assert ev(ip, '<LUP-ADD-PACK "%s">' % (tmp_path / "mypkg.mud")).startswith('#FALSE')
    assert ev(ip, '<LUP-ADD-PACK "%s" T>' % (tmp_path / "mypkg.mud")) == 'T'
    # "PACKAGEs added to a library aren't available ... until it is deactivated"
    assert ev(ip, '<PACKAGE-FIND "MYPKG" "testlib.cat">') == '#FALSE ()'
    assert ev(ip, '<LUP-DCT>') == 'T'                # publish (rename back)
    assert 'mypkg.mud' in ev(ip, '<PACKAGE-FIND "MYPKG" "testlib.cat">')
    # USE resolves through the library: the catalog points at the source file
    assert ev(ip, '<USE "MYPKG">') == 'USE'
    assert ev(ip, '<HELLO-FN>') == '123'
    # LUP-DEL removes the pointer (the body file is untouched)
    ev(ip, '<LUP-ACT "%s">' % lib)
    assert ev(ip, '<LUP-DEL "MYPKG">') == 'T'
    ev(ip, '<LUP-DCT>')
    assert ev(ip, '<PACKAGE-FIND "MYPKG" "testlib.cat">') == '#FALSE ()'
    assert (tmp_path / "mypkg.mud").exists()
    # LIB-GC compacts the catalog file in place
    assert ev(ip, '<LIB-GC "%s">' % lib) == 'T'


def test_internal_library_finds(tmp_path):
    # ch4.1.9: PACKAGE-FIND / ENTRY-FIND / DEFER-FIND answer from the library
    # catalog with the documented result shapes.
    (tmp_path / "mypkg.mud").write_text(
        '<PACKAGE "MYPKG">\n<ENTRY HELLO-FN SHARED-FN>\n'
        '<DEFINE HELLO-FN () 123>\n<DEFINE SHARED-FN () "a">\n<ENDPACKAGE>\n')
    lib = str(tmp_path / "lib.cat")
    ip = pymdl.new_interpreter()
    ev(ip, '<USE "LUP">')
    ev(ip, '<LUP-ACT "%s">' % lib)
    ev(ip, '<LUP-ADD-PACK "%s">' % (tmp_path / "mypkg.mud"))
    ev(ip, '<LUP-DCT>')
    # PACKAGE-FIND -> the file containing the package, or #FALSE
    assert 'mypkg.mud' in ev(ip, '<PACKAGE-FIND "MYPKG" "lib.cat">')
    assert ev(ip, '<PACKAGE-FIND "NOPE" "lib.cat">') == '#FALSE ()'
    # ENTRY-FIND -> a LIST of [package file rpackage? rentry?] per provider
    r = ev(ip, '<ENTRY-FIND "HELLO-FN" "lib.cat">')
    assert r.startswith('("MYPKG"') and 'mypkg.mud' in r and '#FALSE ()' in r
    assert ev(ip, '<ENTRY-FIND "NOPE" "lib.cat">') == '#FALSE ()'
    # DEFER-FIND -> [rpackage? name file entries rentries]
    r = ev(ip, '<DEFER-FIND "MYPKG" "lib.cat">')
    assert r.startswith('[#FALSE () "MYPKG"')
    assert '("HELLO-FN" "SHARED-FN")' in r


def test_dynamic_load_asks_on_ambiguity(tmp_path):
    # ch4.1.2: a console reference to an entry advertised by MORE than one
    # PACKAGE displays the choices and asks which to load (npck's DISP-CHOICE
    # dialog); the answer number picks the package, 0 means none/error.
    import io
    (tmp_path / "apkg.mud").write_text(
        '<PACKAGE "APKG">\n<ENTRY SHARED-FN>\n'
        '<DEFINE SHARED-FN () "from-a">\n<ENDPACKAGE>\n')
    (tmp_path / "bpkg.mud").write_text(
        '<PACKAGE "BPKG">\n<ENTRY SHARED-FN>\n'
        '<DEFINE SHARED-FN () "from-b">\n<ENDPACKAGE>\n')
    ip = pymdl.new_interpreter()
    ip._package_dirs = [str(tmp_path)]
    ip.input_lines = ["2"]                            # answer: the second package
    buf = io.StringIO(); ip.out = buf
    assert ev(ip, '<SHARED-FN>') == '"from-b"'
    out = buf.getvalue()
    assert "To get SHARED-FN dynamically load" in out
    assert "0\tnone -- generate error" in out
    assert "1\tAPKG  from" in out and "2\tBPKG  from" in out
    assert "# to load?" in out


def test_l_noisy_announces_loads(tmp_path):
    # ch4.1.7: with ,L-NOISY (initially T), the name of a PACKAGE is printed
    # whenever it is loaded -- npck's /NAME format, with =translation when a
    # TRANSLATE is in effect (ch4.1.5).
    import io
    (tmp_path / "grn.mud").write_text(
        '<PACKAGE "GRN">\n<ENTRY GRNF>\n<DEFINE GRNF () 7>\n<ENDPACKAGE>\n')
    ip = pymdl.new_interpreter(); ip._package_dirs = [str(tmp_path)]
    buf = io.StringIO(); ip.out = buf
    assert ev(ip, '<USE "GRN">') == 'USE'
    assert buf.getvalue() == '/GRN '
    # a second USE does not reload -- and does not announce
    buf2 = io.StringIO(); ip.out = buf2
    ev(ip, '<USE "GRN">')
    assert buf2.getvalue() == ''
    # quiet with L-NOISY off
    ip2 = pymdl.new_interpreter(); ip2._package_dirs = [str(tmp_path)]
    ev(ip2, '<SETG L-NOISY <>>')
    buf3 = io.StringIO(); ip2.out = buf3
    ev(ip2, '<USE "GRN">')
    assert buf3.getvalue() == ''


def test_translate_loads_under_new_name(tmp_path):
    # ch4.1.5: <TRANSLATE old new> -- USE of old searches for old's file but the
    # package registers (OBLISTs and all) as new; the noisy note shows old=new.
    import io
    (tmp_path / "grn.mud").write_text(
        '<PACKAGE "GRN">\n<ENTRY GRNF>\n<DEFINE GRNF () 7>\n<ENDPACKAGE>\n')
    ip = pymdl.new_interpreter(); ip._package_dirs = [str(tmp_path)]
    assert ev(ip, '<TRANSLATE "GRN" "GRN2">') == '"GRN2"'
    buf = io.StringIO(); ip.out = buf
    assert ev(ip, '<USE "GRN">') == 'USE'
    assert buf.getvalue() == '/GRN=GRN2 '
    ip.out = None
    assert ev(ip, '<GRNF>') == '7'
    assert ev(ip, '<UNTRANSLATE "GRN">') == '"GRN"'


def test_l_no_defer_makes_use_defer_load(tmp_path):
    # ch4.1.7: with ,L-NO-DEFER true, USE-DEFER works exactly like USE -- the
    # package loads immediately instead of thunking.
    (tmp_path / "greet.py").write_text(
        'PACKAGE = "GREET"\nENTRIES = ["HELLO"]\n'
        'def register(interp):\n'
        '    from pymdl.pymaclib import define_entry\n'
        '    from pymdl import types as T\n'
        '    interp.setg("GREET-LOADED", T.Atom("T"), None)\n'
        '    define_entry(interp, "HELLO", lambda i, a: T.String("hi"))\n')
    ip = pymdl.new_interpreter(); ip._pymac_dirs = [str(tmp_path)]
    ev(ip, '<SETG L-NO-DEFER T>')
    assert ev(ip, '<USE-DEFER "GREET">') == 'USE'      # behaved exactly like USE
    assert ev(ip, '<GASSIGNED? GREET-LOADED>') == 'T'  # loaded NOW, not deferred


def test_l_load_loads_package_body(tmp_path):
    # ch4.1.8: <L-LOAD name> loads the named PACKAGE from the libraries.
    (tmp_path / "grn.mud").write_text(
        '<PACKAGE "GRN">\n<ENTRY GRNF>\n<DEFINE GRNF () 7>\n<ENDPACKAGE>\n')
    import io
    ip = pymdl.new_interpreter(); ip._package_dirs = [str(tmp_path)]
    ip.out = io.StringIO()
    assert ev(ip, '<L-LOAD "GRN">') == '"DONE"'
    assert ev(ip, '<L-LOAD "NOSUCH">') == '#FALSE ()'


def test_dbmain_over_the_pymac_library(tmp_path):
    # ch4.2.2: DBMAIN's user functions answer over the pymac library (the
    # compiled-code base): CLISTF/LISTF list the 'files', FIND-FILE/SPEC-FIND
    # locate them, GET-FILE copies one out, STATUS counts; the FIXUP base is
    # truthfully empty and free storage truthfully zero (no database file).
    import io, os
    (tmp_path / "mathx.py").write_text(
        'PACKAGE = "MATHX"\nENTRIES = ["SQUARE"]\n'
        'def register(interp):\n'
        '    from pymdl.pymaclib import define_entry\n'
        '    from pymdl import types as T\n'
        '    define_entry(interp, "SQUARE", lambda i, a: T.Fix(a[0].value ** 2))\n')
    ip = pymdl.new_interpreter(); ip._pymac_dirs = [str(tmp_path)]
    ip.out = io.StringIO()
    assert ev(ip, '<USE "DBMAIN">') == 'USE'
    ip.out = buf = io.StringIO()
    ev(ip, '<CLISTF>')
    assert "MATHX PYMAC" in buf.getvalue()             # fn1 fn2 size location
    ip.out = buf = io.StringIO()
    assert ev(ip, '<FIND-FILE "SAV MATHX">') == 'T'
    assert "mathx.py" in buf.getvalue()
    assert ev(ip, '<FIND-FILE "SAV NOSUCH">') == '#FALSE ()'
    ip.out = buf = io.StringIO()
    assert ev(ip, '<SPEC-FIND "MATHX">') == '1'
    ip.out = buf = io.StringIO()
    ev(ip, '<STATUS>')
    assert "FIXUP: 0 files, 0 free" in buf.getvalue()  # truthfully empty
    ip.out = buf = io.StringIO()
    assert ev(ip, '<FLIST>') == '0'
    assert "Total free storage: 0" in buf.getvalue()
    out = tmp_path / "copy.py"
    assert ev(ip, '<GET-FILE "SAV MATHX" "%s">' % out) == 'T'
    assert out.read_text().startswith('PACKAGE = "MATHX"')
    ip.out = io.StringIO()
    assert ev(ip, '<DELETE "SAV MATHX">') == 'T'       # immediate: no demon
    assert not (tmp_path / "mathx.py").exists()


def test_compile_package(tmp_path):
    # env-manual ch5.1.1: <USE "COMPILE"> is the ERA compiler -- the vendored
    # ncompi binaries booted in a companion session on first use, PCOMP-style
    # (this test pays that boot; the session is per-process).  FILE-COMPILE
    # orders by call graph, the era compiler emits REAL PDP-10 code,
    # GROUP-DUMP writes an NBIN with ch19.8 binary portions, failures stay
    # unchanged, a RECORD file accumulates; the output loads in a fresh
    # interpreter and RUNS on the in-process machine; STATUS reports.  The
    # corpus's <LOOKUP "COMPILE" <ROOT>> gate stays #FALSE even after
    # <USE "COMPILE"> (ENTRYs live on the package OBLIST, as with a
    # separately-loaded compiler MDL).
    import io
    import os as _os
    # the ERA compiler is now OPT-IN: the package must not reach into a
    # development tree, so it drives ncompi only when PYMDL_ERA_COMPILER names
    # the directory holding era_compiler.py.  A test may of course point at it.
    _os.environ["PYMDL_ERA_COMPILER"] = _os.path.join(
        _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__))), "tools")
    (tmp_path / "prog.mud").write_text(
        '<DEFINE LEAF (X) <+ .X 1>>\n<DEFINE MID (X) <LEAF <LEAF .X>>>\n'
        '<SETG K 9>\n')
    ip = pymdl.new_interpreter(); ip._file_root = str(tmp_path)
    assert ev(ip, '<LOOKUP "COMPILE" <ROOT>>') == '#FALSE ()'
    ip.out = io.StringIO()
    assert ev(ip, '<USE "COMPILE">') == 'USE'
    assert ev(ip, '<LOOKUP "COMPILE" <ROOT>>') == '#FALSE ()'   # the gate holds
    ip.out = io.StringIO()
    assert ev(ip, '<FILE-COMPILE "prog.mud">') == '"prog.nbin"'
    rec = (tmp_path / "prog.record").read_text()
    assert "compiled LEAF" in rec and "compiled MID" in rec
    assert rec.index("compiled LEAF") < rec.index("compiled MID")   # leaves first
    raw = (tmp_path / "prog.nbin").read_bytes()
    assert any(b >= 0o360 for b in raw)          # real binary portions on disk
    # the compiled file loads into a FRESH interpreter and RUNS as machine code
    j = pymdl.new_interpreter(); j._file_root = str(tmp_path)
    j.out = io.StringIO()
    assert ev(j, '<FLOAD "PROG NBIN">') == '"DONE"'
    assert ev(j, '<TYPE ,MID>') == 'RSUBR'
    assert ev(j, '<TYPE <1 ,MID>>') == 'CODE'    # REAL code in the code slot
    assert ev(j, '<MID 5>') == '7'               # era machine code, executed
    assert ev(j, ',K') == '9'                    # non-DEFINE forms unchanged
    # STATUS reports the finished compilation
    ip.out = buf = io.StringIO()
    assert ev(ip, '<STATUS>') == 'T'
    assert "Group: PROG" in buf.getvalue() and "Compiled 2 of 2" in buf.getvalue()
    # COMPILE of one FUNCTION compiles it and prints the real RSUBR
    ev(ip, '<DEFINE SQ2 (X) <* .X .X>>')
    ip.out = buf = io.StringIO()
    ev(ip, '<COMPILE SQ2>')
    assert buf.getvalue().startswith("#RSUBR [#CODE")


def test_prefer_source_reorders_l_second_names(tmp_path, monkeypatch):
    """PYMDL_PREFER_SOURCE=1 (implied by PYMDL_NO_PDP10): look for a PACKAGE's
    SOURCE before its compiled object file.

    npck sets L-SECOND-NAMES to `["FBIN" "GBIN" "NBIN" ">"]` on ITS -- compiled
    first.  Right for the era, where compiled code ran natively; backwards here,
    where an .fbin must be EMULATED and the source can just be interpreted.
    4.1.1 makes L-SECOND-NAMES a settable VECTOR and shows the search mechanism
    being tailored, so this reorders the VALUE and leaves the era file alone.

    Scope worth knowing: this governs DIRECTORY search only.  A library index
    records the exact file it was told about, and no second-name ordering
    redirects that -- which is why the switch does not move the
    PYMDL_NO_PDP10 baseline, whose failures come through library lookups.
    """
    (tmp_path / "twoway.mud").write_text(
        '<PACKAGE "TWOWAY">\n<ENTRY WHICH>\n<DEFINE WHICH () "from-source">\n<ENDPACKAGE>\n')
    (tmp_path / "twoway.fbin").write_text(
        '<PACKAGE "TWOWAY">\n<ENTRY WHICH>\n<DEFINE WHICH () "from-fbin">\n<ENDPACKAGE>\n')

    def which(prefer):
        # NO_PDP10 implies PREFER_SOURCE, so the "off" arm must clear both --
        # otherwise this test passes or fails depending on how the suite was
        # invoked, which is how it first broke
        monkeypatch.delenv("PYMDL_PREFER_SOURCE", raising=False)
        monkeypatch.delenv("PYMDL_NO_PDP10", raising=False)
        if prefer:
            monkeypatch.setenv("PYMDL_PREFER_SOURCE", "1")
        ip = pymdl.new_interpreter()
        ip.out = io.StringIO()
        ip._file_root = str(tmp_path)
        ev(ip, '<USE "TWOWAY">')
        return ev(ip, "<WHICH>")

    assert which(False) == '"from-fbin"'        # the era's own preference
    assert which(True) == '"from-source"'       # ours, when there is no emulator


def test_file_compile_is_native_by_default(tmp_path, monkeypatch):
    """ch5.1.1 with the NATIVE compiler, which is what runs unless the era one
    is explicitly enabled.

    The package must not reach into `tools/` or `tests/` to find a compiler --
    it did, which is how a *package* module ended up loading era material from
    the test tree.  So `pycomp` is the default, and FILE-COMPILE writes a
    Python OBJECT FILE: the generated code as text, plus the constants and
    #DECL patterns as MDL text re-read on load, because an MDL object is not a
    Python literal.

    The point of an object file is that it stands alone, so this loads it into
    a session that has never seen the MDL source."""
    import io
    import os as _os
    monkeypatch.delenv("PYMDL_ERA_COMPILER", raising=False)
    (tmp_path / "prog.mud").write_text(
        "<DEFINE LEAF (X) <+ .X 1>>\n"
        "<DEFINE MID (X) <LEAF <* .X 2>>>\n")
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    ip.out = io.StringIO()
    assert ev(ip, '<USE "COMPILE">') == "USE"
    # the SIDECAR name for this source -- <source>.py, full extension and all.
    # It was <stem>.py, which no loader looks for: the object file was written
    # beside the source and never read, and this test did not notice because
    # it exec'd the file directly instead of asking MDL to load it.
    assert ev(ip, '<FILE-COMPILE "prog.mud">') == '"prog.mud.py"'

    rec = (tmp_path / "prog.record").read_text()
    assert "compiled LEAF" in rec and "compiled MID" in rec
    assert rec.index("compiled LEAF") < rec.index("compiled MID")   # leaves first
    assert "done: 2 of 2" in rec

    # a FRESH session, no MDL source: the object file alone must suffice
    j = pymdl.new_interpreter()
    j.out = io.StringIO()
    ns = {}
    exec(compile((tmp_path / "prog.mud.py").read_text(),
                 "prog.mud.py", "exec"), ns)
    ns["install"](j)
    assert ev(j, "<TYPE ,MID>") == "RSUBR"       # a genuine ch19 RSUBR
    assert ev(j, "<MID 5>") == "11"              # and it RUNS -- 5*2 then +1
    assert ev(j, "<LEAF 41>") == "42"

    # ...and the path a person actually takes: FLOAD the SOURCE, and the
    # object file beside it is picked up as its sidecar, so what loads is
    # COMPILED.  Without this the object file can be perfect and unreachable.
    k = pymdl.new_interpreter()
    k.out = io.StringIO()
    k._file_root = str(tmp_path)
    assert ev(k, '<FLOAD "PROG MUD">') == '"DONE"'
    assert ev(k, "<TYPE ,MID>") == "RSUBR"
    assert ev(k, "<MID 5>") == "11"


def test_the_package_does_not_reach_into_tools_or_tests():
    """A package that imports from the repo's `tools/` or reads `tests/data/`
    is depending on a development tree it has no right to assume -- and it
    broke exactly that way: after the era material moved out of the package,
    `pymac/compile.py` was a *package* module loading from the test tree.

    The emulator itself stays; what must not happen is the package REQUIRING
    era material or a checkout layout to be present."""
    import pathlib
    pkg = pathlib.Path(pymdl.__file__).parent
    offenders = []
    for py in pkg.rglob("*.py"):
        text = py.read_text(encoding="utf-8", errors="replace")
        for needle in ('"tools"', "'tools'", "tests/data", '"tests"', "'tests'"):
            if needle in text and "PYMDL_ERA_COMPILER" not in text:
                offenders.append("%s: %s" % (py.relative_to(pkg), needle))
    assert not offenders, offenders


def test_ch418_utilities_honour_their_library_argument(tmp_path):
    """ch4.1.8: "All of the functions below except L-PATH and L-OBL accept an
    optional STRING argument, a library specification.  If it is defaulted,
    they operate on the public library."

    This was once a witnessed gap, and the witness is the one that found it: point
    the utilities at the era's OWN index -- tests/data/libmud-9006255.nlib --
    and they used to print the nine names of the pymac catalog, the same nine
    they print for every library on earth, because they never looked at the
    argument at all.

    Defaulted they still answer over the catalog, which is right: the public
    library of THIS installation is its compiled-code base (the DBMAIN
    doctrine).  Given a library, the answer comes from that library.
    """
    import io
    import shutil
    import pymdl
    from pymdl.printer import unparse as up
    (tmp_path / "mdllib").mkdir()
    shutil.copy(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                             "data", "libmud-9006255.nlib"),
                tmp_path / "mdllib" / "libmud.nlib")
    ip = pymdl.new_interpreter()
    ip._file_root = str(tmp_path)
    ip.out = io.StringIO()

    def ev(s):
        ip.out = io.StringIO()
        return up(pymdl.evaluate_str(s, ip)), ip.out.getvalue()

    LIB = '"MDLLIB;LIBMUD NLIB"'
    default, _ = ev("<L-COUNTP>")
    era, _ = ev("<L-COUNTP %s>" % LIB)
    assert int(default) < int(era)                  # the catalog is the small one
    assert int(era) > 200                           # a real era index
    assert ev("<L-COUNTE %s>" % LIB)[0] != ev("<L-COUNTE>")[0]
    # L-LISTP prints the LIBRARY's packages, not the catalog's nine
    n, out = ev("<L-LISTP %s>" % LIB)
    names = out.split()
    assert n == era and len(names) == int(era)
    assert "PP" in names                            # an era package, not a pymac one
    # L-FILE and L-FIND reach the same database
    assert ev('<L-FILE "PP" %s>' % LIB)[0] == '"DSK:MUDBUG;PPRINT FBIN"'
    assert ev('<L-FIND "PPRINT" %s>' % LIB)[0] == '![["PP" "MDLLIB;LIBMUD NLIB"]!]'
    # and a library that is not there says so rather than answering anyway
    assert "FALSE" in ev('<L-COUNTP "NO;SUCH NLIB">')[0]


def test_the_boot_does_not_require_USE_to_be_interpreted(monkeypatch):
    """The library boot must not care HOW USE is implemented.

    pkgsys gates loading nl.2 -- the whole PACKAGE "L" -- on npck having
    defined USE.  It asked that by testing for a Python T.Function, so with
    PYMDL_PYCOMPILE_ALL (which makes DEFINE compile USE to an RSUBR) the gate
    went false and nl.2 was silently skipped: L-LISTP and the rest simply
    absent, and L-LOAD left as npck's own MDL FUNCTION.

    That cost 13 failing tests on the compile-everything bar and was recorded
    as the largest cluster of compiled-code divergences -- diagnosed as a
    compiler bug in USE's oblist splicing, which it was not.  What the gate
    means is "USE is applicable", so that is what it asks now.
    """
    import io
    import pymdl
    from pymdl.printer import unparse as up
    monkeypatch.setenv("PYMDL_PYCOMPILE_ALL", "1")
    monkeypatch.setenv("PYMDL_PYCOMPILE_ONLY", "USE")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()

    def ev(s):
        ip.out = io.StringIO()
        return up(pymdl.evaluate_str(s, ip))

    assert ev("<TYPE ,USE>") == "RSUBR"          # compiled, as asked
    assert ev("<TYPE ,L-LISTP>") == "SUBR"       # ...and PACKAGE "L" still loaded
    assert ev("<APPLICABLE? ,L-COUNTP>") == "T"


def test_which_compiler_runs_is_a_switch(tmp_path, monkeypatch):
    """COMPILE and FILE-COMPILE choose, in GROUP-DUMP's own idiom.

    COMPILE began as the ERA path only -- real PDP-10 code -- and was made
    native by default when the package had to stand alone, since the era path
    needs material a package does not ship.  That left `PYCOMPILE`'s docstring
    asserting the old split and the package asserting the new one.

    It is a switch now, not a fact: an OPTIONAL argument, else the `COMPILER`
    GVAL, else what PYMDL_ERA_COMPILER has always meant.  The era's own shape
    -- GROUP-DUMP is `(PRINTER ,PPRINT)`, an optional defaulted from a GVAL --
    so existing code says nothing and keeps working.
    """
    import io
    import pytest
    import pymdl
    from pymdl.env import MDLError
    monkeypatch.delenv("PYMDL_ERA_COMPILER", raising=False)
    (tmp_path / "prog.mud").write_text("<DEFINE LEAF (X) <+ .X 1>>\n")
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    assert ev(ip, '<USE "COMPILE">') == "USE"

    # nothing said, no era available -> native, the sidecar name
    assert ev(ip, '<FILE-COMPILE "prog.mud">') == '"prog.mud.py"'
    # said explicitly, per call
    assert ev(ip, '<FILE-COMPILE "prog.mud" "a.py" NATIVE>') == '"a.py"'
    # asking for ERA when it is unreachable SAYS so rather than silently
    # compiling something else
    with pytest.raises(MDLError) as e:
        ev(ip, '<FILE-COMPILE "prog.mud" "b.nbin" ERA>')
    assert "ERA" in str(e.value) and "PYMDL_ERA_COMPILER" in str(e.value)
    # ...and the GVAL sets it for every call after
    ev(ip, "<SETG COMPILER ERA>")
    with pytest.raises(MDLError):
        ev(ip, '<FILE-COMPILE "prog.mud">')
    ev(ip, "<SETG COMPILER NATIVE>")
    assert ev(ip, '<FILE-COMPILE "prog.mud">') == '"prog.mud.py"'

    # COMPILE takes the same switch in the same position
    ev(ip, "<DEFINE SQ (X) <* .X .X>>")
    ip.out = io.StringIO()
    assert ev(ip, "<COMPILE SQ <> NATIVE>").startswith("#RSUBR")
    assert ev(ip, "<TYPE ,SQ>") == "RSUBR"
    assert ev(ip, "<SQ 6>") == "36"


# --- a pymac ENTRY has the era's shape for LOADED code -----------------------

def _fresh(pkg):
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    pymdl.evaluate_str('<USE "%s">' % pkg, ip)
    return ip


def _pv(ip, form):
    ip.out = io.StringIO()
    return unparse(pymdl.evaluate_str(form, ip))


def test_a_pymac_entry_is_an_rsubr_not_a_subr():
    """What the era made of code it ASSEMBLED and loaded was an RSUBR.

    coding.mud -- the era's own assembler -- ends by building

        <RSUBR [<CHTYPE <UVECTOR ...> CODE> !.IMPS !.MCS !.PQS]>

    and hands sub-entries out as RSUBR-ENTRY.  A SUBR was a different thing:
    a primitive MIDAS-assembled INTO the interpreter, neither loadable nor a
    package.  pymac is the analog of the first, so its entries are RSUBRs,
    with PYCODE where the era had CODE because this machine's code is Python.
    """
    ip = _fresh("DBMAIN")
    assert _pv(ip, "<TYPE ,LISTF>") == "RSUBR"
    assert _pv(ip, "<TYPE <1 ,LISTF>>") == "PYCODE"


def test_the_difference_is_one_an_era_program_can_see():
    """An RSUBR is PRIMTYPE VECTOR [code name decl]; a SUBR is PRIMTYPE WORD.

    This is why the shape mattered rather than being cosmetic: everything
    that walks an RSUBR's structure -- PURIFY, GROUP-DUMP's NBIN writer,
    RSUBR-LINK, the glue machinery, the DECL in slot 3 -- met a wall.
    """
    ip = _fresh("DBMAIN")
    assert _pv(ip, "<PRIMTYPE ,LISTF>") == "VECTOR"
    assert _pv(ip, "<LENGTH ,LISTF>") == "3"
    assert _pv(ip, "<2 ,LISTF>") == "LISTF"          # the name slot
    assert _pv(ip, "<TYPE? ,LISTF RSUBR>") == "RSUBR"
    assert _pv(ip, "<APPLICABLE? ,LISTF>") == "T"    # and still callable


def test_sort_stays_a_subr_because_it_is_a_documented_primitive():
    """SORT is in appendix 2; SORTX is not, and is documented an RSUBR.

    ch7.6.3.2: "the SUBR SORT calls the RSUBR (chapter 19) SORTX".  So the
    boundary is not per-package taste -- a primitive stand-in stays a SUBR, a
    loaded-code stand-in does not, and no pymac package declares SORT.
    """
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    assert _pv(ip, "<TYPE ,SORT>") == "SUBR"


def test_an_explicit_subr_still_passes_through_define_entry():
    """The escape hatch for a genuine primitive stand-in.

    define_entry binds a `types` object as-is, so a package that really is
    standing in for an interpreter primitive keeps its SUBR by passing one.
    """
    from pymdl import pymaclib
    from pymdl import types as T
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    pymaclib.define_entry(ip, "MY-PRIMITIVE", T.Subr("MY-PRIMITIVE",
                                                     lambda i, a: T.Fix(1)))
    assert _pv(ip, "<TYPE ,MY-PRIMITIVE>") == "SUBR"
    assert _pv(ip, "<MY-PRIMITIVE>") == "1"
