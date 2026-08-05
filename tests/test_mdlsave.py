"""MDL <SAVE> images read back as live object worlds (mdlsave.py).

Format from mudsys/save.mcr159; object layouts from muddle.mcr324 and
atomhk.  Fixture: tests/data/madadv-1977.save -- MADMAN;MADADV SAVE from
the last MITDDC dump ("This version created December 12." = December
1977: the four surviving save images order as 9006255/9005183 (~960
atoms, ADV-type era) -> 9005143 July 1977 (1,220) -> this one (1,608,
the ROOM-type rework, volcano, balloon)), recovered via
github.com/MITDDC/zork (zork/madman/madadv.save)."""
import os

import pytest

from pymdl.mdlsave import Image

DATA = os.path.join(os.path.dirname(__file__), "data")
_CORPUS = os.path.expanduser("~/mdl-1971-1987/mdl")


def test_madadv_save_world():
    img = Image(os.path.join(DATA, "madadv-1977.save"))
    assert img.version == "54"                     # the interpreter release
    assert img.purtop == 0o502000                  # purified game structure
    obls = img.oblists()
    assert len(obls) == 16                         # package-system oblists
    atoms = img.atoms()
    assert len(atoms) >= 1800
    names = {nm for nm, _ in atoms}
    for nm in ("LIVING-ROOM", "DISPATCH-HACK", "UNCONSCIOUS", "DIAGNOSE",
               "CAROUSEL-OUT", "BLOC", "WALL"):
        assert nm in names, nm
    # the game's NEWTYPEs, straight from the live TYPVEC
    tv = img.typevec()
    assert tv[89][0] == "ROOM" and tv[90][0] == "OBJECT"
    assert tv[101][0] == "SYNTAX" and tv[105][0] == "VERB"
    assert tv[11][0] == "LIST" and tv[39][0] == "ATOM"     # calibration
    # a room reads out: BLOC is the Volcano Bottom (December 1976 region)
    a = img.atom("BLOC")
    t0, v = img.val(a)
    txt = img.render(t0, v, width=8)
    assert txt.startswith("#ROOM [VLBOT")
    assert "bottom of a large dormant volcano" in txt
    assert '"Volcano Bottom"' in txt
    # and the world graph is cyclic: exits lead back
    assert "[-> " in txt


@pytest.mark.skipif(not os.path.isdir(_CORPUS), reason="era corpus not present")
def test_corpus_interpreter_saves():
    # the MDL team's own save images, both header layouts
    img = Image(os.path.join(_CORPUS, "7005458", "mudsav", "newmud.save"))
    assert img.version == "55" and img.purtop == 0o662000
    assert len(img.atoms()) > 300
    img = Image(os.path.join(_CORPUS, "9005183", "mudsys", "foo.save"))
    assert img.version == "54"
    assert len(img.atoms()) > 400


def test_madadv_world_to_live_pymdl_objects():
    # decoded structures become LIVE pymdl objects: rooms as #ROOM vectors,
    # MACRO bodies as list structure (unparse gives source back), compiled
    # functions as RSUBRs that the authentic UNASSM disassembles
    import io
    import pymdl
    from pymdl.mudbug import load_tool
    from pymdl.printer import unparse
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    img = Image(os.path.join(DATA, "madadv-1977.save"))

    def conv(name):
        t0, v = img.val(img.atom(name))
        return img.to_pymdl(ip, t0, v)

    room = conv("BLOC")
    assert room.type_name == "ROOM" and room.length() == 12
    assert unparse(room.items[2]) == '"Volcano Bottom"'
    assert room.items[0].name == "VLBOT"
    macro = conv("SEE-INSIDE?")
    src = unparse(macro)
    assert src.startswith("#MACRO (#FUNCTION (")
    assert "<FORM TRANSPARENT?" in src and "<FORM OOPEN?" in src  # DEFMAC style
    rsubr = conv("OBJ-PRINT")
    assert rsubr.type_name == "RSUBR"
    assert rsubr.items[0].type_name == "CODE"
    assert rsubr.items[0].length() == 123
    assert rsubr.items[1].name == "OBJ-PRINT"
    # the authentic disassembler renders the recovered 1977 game code
    load_tool(ip, "PP")
    load_tool(ip, "UNASSM")
    pymdl.evaluate_str('<USE "UNASSM">', ip)
    ip.gvals[("RECOVERED", None)] = rsubr
    ip.out = buf = io.StringIO()
    try:
        pymdl.evaluate_str("<UNASSEMBLE ,RECOVERED ,OUTCHAN <>>", ip)
    except Exception:
        pass          # the ref vector reaches the cyclic world graph
    out = buf.getvalue()
    assert "<TITLE OBJ-PRINT>" in out
    assert '<MQUOTE "#OBJECT [">' in out          # the printer's literal
    assert len(out.splitlines()) > 100


def test_second_madadv_specimen_is_an_earlier_world():
    # src/zork's own (9005183) madadv.save survives too -- an older game:
    # no volcano region or balloon yet, and type 89 is still ADV, not ROOM
    p = os.path.join(os.path.dirname(__file__), "..", "src", "zork",
                     "zork-1977-07", "src", "9005183", "madman", "madadv.save")
    if not os.path.isfile(p):
        pytest.skip("tree copy not present")
    img = Image(p)
    assert img.version == "54"
    names = {nm for nm, _ in img.atoms()}
    assert "LIVING-ROOM" in names and "GLACIER-FLAG" in names
    assert "BLOC" not in names and "BALLO" not in names
    assert img.typevec()[89][0] == "ADV"


def test_era_oblist_hash_against_real_1977_buckets():
    # ch15.2: the per-oblist atom hash (mudsys/atomhk ILOOK: XOR of pname
    # words, sign cleared) -- validated bucket-for-bucket against the REAL
    # oblists inside the 1977 game image
    from pymdl.subrs.oblist import oblist_hash
    img = Image(os.path.join(DATA, "madadv-1977.save"))
    checked = 0
    for base, cnt in img.oblists():
        for i in range(cnt):
            node = img.rd(base + i)
            if node is None:
                continue
            node &= 0o777777
            hops = 0
            while node and hops < 1000:
                w0, w1 = img.rd(node), img.rd(node + 1)
                if w0 is None or (w0 >> 18) & 0o177 != 39:
                    break
                nm = img.pname(w1 & 0o777777)
                if nm:
                    assert oblist_hash(nm) % cnt == i, (nm, cnt, i)
                    checked += 1
                node = w0 & 0o777777
                hops += 1
    assert checked >= 1800


def test_oblist_personalities():
    # ch15.2 era shapes: ITS (,MUDDLE < 100) hash-buckets with MOBLIST's
    # count (default 13); the Tops-20 lineage (105, the boot default)
    # IGNORES the count -- one bucket, atoms consed on (atomhk INSRT8), so
    # enumeration runs in reverse interning order (1984 ZILCH's "reversed"
    # object numbering)
    import io
    import pymdl
    from pymdl.printer import unparse
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ev = lambda s: unparse(pymdl.evaluate_str(s, ip))
    ev('<PROG ((OB <MOBLIST T20 17>)) <INSERT "BOARD" .OB>'
       ' <INSERT "TEETH" .OB> <INSERT "FOREST" .OB>>')
    assert ev("<LENGTH <GET T20 OBLIST>>") == "1"
    assert ev("<1 <GET T20 OBLIST>>") == "(FOREST!-T20 TEETH!-T20 BOARD!-T20)"
    ev("<SETG MUDDLE 55>")
    ev('<PROG ((OB <MOBLIST ITS55 17>)) <INSERT "BOARD" .OB>'
       ' <INSERT "TEETH" .OB> <INSERT "FOREST" .OB>>')
    assert ev("<LENGTH <GET ITS55 OBLIST>>") == "17"
    from pymdl.subrs.oblist import oblist_hash
    got = ev("<MAPF ,LIST <FUNCTION (B) <COND (<NOT <EMPTY? .B>>"
             " <MAPRET !.B>) (<MAPRET>)>> <GET ITS55 OBLIST>>")
    order = sorted(["BOARD", "TEETH", "FOREST"], key=lambda n: oblist_hash(n) % 17)
    assert got == "(%s)" % " ".join("%s!-ITS55" % n for n in order)
    ev("<SETG MUDDLE 105>")


@pytest.mark.skipif(not os.path.isdir(_CORPUS), reason="era corpus not present")
def test_ndem_completes_the_1981_pending_add(tmp_path):
    # §4.2.1: the maintainer demon's add cycle (reimplemented from mudsys/
    # ndem.46 -- the era demon survives only as MIDAS assembly) runs against
    # a copy of the 1981 freeze: MUDTMP still holds the 4EDIT pair the demon
    # never added.  Afterward the authentic DBMAIN sees both databases grown
    # by one 'file', SPEC-FIND lists 4EDIT beside EDIT..3EDIT, GET-FILE
    # round-trips the content exactly, the sources are copied to MUDRST and
    # removed from MUDTMP, and the era-format script log is written.
    import io
    import shutil
    import pymdl
    from pymdl import its36, ndem
    from pymdl.mudbug import load_tool
    D = os.path.join(_CORPUS, "7005458")
    (tmp_path / "mudsav").mkdir()
    (tmp_path / "mudtmp").mkdir()
    for f in ("sav.file", "fixup.file"):
        shutil.copy(os.path.join(D, "mudsav", f), tmp_path / "mudsav" / f)
    for f in ("4edit.sav55", "4edit.fix55"):
        shutil.copy(os.path.join(D, "mudtmp", f), tmp_path / "mudtmp" / f)

    log = ndem.run(str(tmp_path))
    assert "MUDDLE SAV-FIXUP MAINTAINER IN OPERATION" in log
    assert "ADDING FILE\t4EDIT\tSAV55" in log
    assert "ADDING FILE\t4EDIT\tFIX55" in log
    assert "DEMON FINISHED" in log
    assert not (tmp_path / "mudtmp" / "4edit.sav55").exists()
    assert (tmp_path / "mudrst" / "4edit.sav55").is_file()
    assert (tmp_path / "mudtmp" / "added.files").is_file()

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    load_tool(ip, "NEWLF")

    def ev(s):
        ip.out = io.StringIO()
        pymdl.evaluate_str(s, ip)
        return ip.out.getvalue()

    out = ev("<STATUS>")
    assert "TOTAL NUMBER OF FILES= 308" in out       # SAV: was 307
    assert "TOTAL NUMBER OF FILES= 314" in out       # FIXUP: was 313
    assert "4EDIT\tSAV55" in ev('<SPEC-FIND "EDIT">')
    assert "4EDIT\tFIX55" in ev('<SPEC-FIND "EDIT" "FIXUP">')
    for spec, out_f, orig in (("FIXUP;4EDIT FIX55", "c.fix55", "4edit.fix55"),
                              ("SAV;4EDIT SAV55", "c.sav55", "4edit.sav55")):
        ev('<GET-FILE "%s" "%s">' % (spec, out_f))
        got = its36.decode((tmp_path / out_f).read_bytes())
        want = its36.decode(open(os.path.join(D, "mudtmp", orig), "rb").read())
        assert got[:len(want)] == want


@pytest.mark.skipif(not os.path.isdir(_CORPUS), reason="era corpus not present")
def test_interp_pdump_names_the_high_segment():
    # MUDSAV;TS MUD55 -- the release-55 interpreter executable (ITS PDUMP
    # format) -- supplies the shared high segment a SAVE file never
    # contains, so atoms living there read by name instead of ?hiseg.
    # BAD-PNAME is a hiseg atom (0o772104 in the release-55 image):
    # unreadable without the overlay, standard atom layout with it.
    D = os.path.join(_CORPUS, "7005458", "mudsav")
    bare = Image(os.path.join(D, "newmud.save"))
    assert bare.rd(0o772104) is None
    img = Image(os.path.join(D, "newmud.save"),
                interp=os.path.join(D, "ts.mud55"))
    assert img.pname(0o772104) == "BAD-PNAME"
    assert img.typevec()[1][0] == "FIX"   # save-resident names still right
