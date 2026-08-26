"""MDL <SAVE> images read back as live object worlds (mdlsave.py).

Format from mudsys/save.mcr159; object layouts from muddle.mcr324 and
atomhk.  Fixture: tests/data/madadv-1977.save -- MADMAN;MADADV SAVE from
the last MITDDC dump ("This version created December 12." = December
1977: the four surviving save images order as 9006255/9005183 (~960
atoms, ADV-type era) -> 9005143 July 1977 (1,220) -> this one (1,608,
the ROOM-type rework, volcano, balloon)), recovered via
github.com/MITDDC/zork (zork/madman/madadv.save)."""

import os

from eradata import ARCHIVE

from pymdl.mdlsave import Image

DATA = os.path.join(os.path.dirname(__file__), "data")
_CORPUS = ARCHIVE


def test_madadv_save_world():
    img = Image(os.path.join(DATA, "madadv-1977.save"))
    assert img.version == "54"  # the interpreter release
    assert img.purtop == 0o502000  # purified game structure
    obls = img.oblists()
    assert len(obls) == 16  # package-system oblists
    atoms = img.atoms()
    assert len(atoms) >= 1800
    names = {nm for nm, _ in atoms}
    for nm in (
        "LIVING-ROOM",
        "DISPATCH-HACK",
        "UNCONSCIOUS",
        "DIAGNOSE",
        "CAROUSEL-OUT",
        "BLOC",
        "WALL",
    ):
        assert nm in names, nm
    # the game's NEWTYPEs, straight from the live TYPVEC
    tv = img.typevec()
    assert tv[89][0] == "ROOM" and tv[90][0] == "OBJECT"
    assert tv[101][0] == "SYNTAX" and tv[105][0] == "VERB"
    assert tv[11][0] == "LIST" and tv[39][0] == "ATOM"  # calibration
    # a room reads out: BLOC is the Volcano Bottom (December 1976 region)
    a = img.atom("BLOC")
    t0, v = img.val(a)
    txt = img.render(t0, v, width=8)
    assert txt.startswith("#ROOM [VLBOT")
    assert "bottom of a large dormant volcano" in txt
    assert '"Volcano Bottom"' in txt
    # and the world graph is cyclic: exits lead back
    assert "[-> " in txt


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
        pass  # the ref vector reaches the cyclic world graph
    out = buf.getvalue()
    assert "<TITLE OBJ-PRINT>" in out
    assert '<MQUOTE "#OBJECT [">' in out  # the printer's literal
    assert len(out.splitlines()) > 100


def test_second_madadv_specimen_is_an_earlier_world():
    # the corpus's own (9005183) madadv.save survives too -- an older game:
    # no volcano region or balloon yet, and type 89 is still ADV, not ROOM.
    # A save IMAGE is a fixture, not source, so it lives with the other
    # fixtures in tests/data -- which also means tests/zork holds exactly ONE
    # Zork and no version directories.  The full matrix is ~/zork-archive.
    p = os.path.join(DATA, "madadv-9005183.save")
    assert os.path.isfile(p), p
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
    # ch15.2 era shapes: ITS (,MUDDLE < 100, the boot default) hash-buckets
    # with MOBLIST's count (default 13); the Tops-20 lineage (105)
    # IGNORES the count -- one bucket, atoms consed on (atomhk INSRT8), so
    # enumeration runs in reverse interning order (1984 ZILCH's "reversed"
    # object numbering)
    import io

    import pymdl
    from pymdl.printer import unparse

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ev = lambda s: unparse(pymdl.evaluate_str(s, ip))
    ev("<SETG MUDDLE 105>")
    ev(
        '<PROG ((OB <MOBLIST T20 17>)) <INSERT "BOARD" .OB>'
        ' <INSERT "TEETH" .OB> <INSERT "FOREST" .OB>>'
    )
    assert ev("<LENGTH <GET T20 OBLIST>>") == "1"
    assert ev("<1 <GET T20 OBLIST>>") == "(FOREST!-T20 TEETH!-T20 BOARD!-T20)"
    ev("<SETG MUDDLE 55>")
    ev(
        '<PROG ((OB <MOBLIST ITS55 17>)) <INSERT "BOARD" .OB>'
        ' <INSERT "TEETH" .OB> <INSERT "FOREST" .OB>>'
    )
    assert ev("<LENGTH <GET ITS55 OBLIST>>") == "17"
    from pymdl.subrs.oblist import oblist_hash

    got = ev(
        "<MAPF ,LIST <FUNCTION (B) <COND (<NOT <EMPTY? .B>>"
        " <MAPRET !.B>) (<MAPRET>)>> <GET ITS55 OBLIST>>"
    )
    order = sorted(["BOARD", "TEETH", "FOREST"], key=lambda n: oblist_hash(n) % 17)
    assert got == "(%s)" % " ".join("%s!-ITS55" % n for n in order)
    ev("<SETG MUDDLE 105>")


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
    # databases we build, not 50 MB of copied archive to add two blocks to
    for f in ("sav.file", "fixup.file"):
        ndem.create(str(tmp_path / "mudsav" / f))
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
    # one file in each, and it is the one the demon just added: starting
    # from an empty database the count is the whole assertion
    assert out.count("TOTAL NUMBER OF FILES= 1") == 2
    assert "TOTAL FREE SPACE= 0" in out
    assert "4EDIT\tSAV55" in ev('<SPEC-FIND "EDIT">')
    assert "4EDIT\tFIX55" in ev('<SPEC-FIND "EDIT" "FIXUP">')
    for spec, out_f, orig in (
        ("FIXUP;4EDIT FIX55", "c.fix55", "4edit.fix55"),
        ("SAV;4EDIT SAV55", "c.sav55", "4edit.sav55"),
    ):
        ev('<GET-FILE "%s" "%s">' % (spec, out_f))
        got = its36.decode((tmp_path / out_f).read_bytes())
        want = its36.decode(open(os.path.join(D, "mudtmp", orig), "rb").read())
        assert got[: len(want)] == want


def test_interp_pdump_names_the_high_segment():
    # MUDSAV;TS MUD55 -- the release-55 interpreter executable (ITS PDUMP
    # format) -- supplies the shared high segment a SAVE file never
    # contains, so atoms living there read by name instead of ?hiseg.
    # BAD-PNAME is a hiseg atom (0o772104 in the release-55 image):
    # unreadable without the overlay, standard atom layout with it.
    D = os.path.join(_CORPUS, "7005458", "mudsav")
    bare = Image(os.path.join(D, "newmud.save"))
    assert bare.rd(0o772104) is None
    img = Image(os.path.join(D, "newmud.save"), interp=os.path.join(D, "ts.mud55"))
    assert img.pname(0o772104) == "BAD-PNAME"
    assert img.typevec()[1][0] == "FIX"  # save-resident names still right


def test_ndem_delete_pass_and_salvage(tmp_path):
    # §4.2.1: the delete pass -- a "DELETE SAVS" file on the working
    # directory ("filename1 SPACE filename2" per line) removes each named
    # 'file': the directory pair is compacted out and the blocks return to
    # the free map (coalescing, ndem UPDFRE); requests for 'files' not in
    # the data base are ignored.  The salvage pass recomputes the free map
    # from directory truth and is idempotent on a consistent database.
    import io
    import shutil

    import pymdl
    from pymdl import ndem
    from pymdl.mudbug import load_tool
    from pymdl.ndem import SAV_BLOCK, _Db

    D = os.path.join(_CORPUS, "7005458")
    (tmp_path / "mudsav").mkdir()
    (tmp_path / "mudtmp").mkdir()
    # Build the databases and let the demon fill them, so the delete pass is
    # tested against an add we watched happen rather than against a 25 MB
    # copy of the 1976 library: 4EDIT SAV55 is a real era block either way.
    for f in ("sav.file", "fixup.file"):
        ndem.create(str(tmp_path / "mudsav" / f))
    for f in ("4edit.sav55", "4edit.fix55"):
        shutil.copy(os.path.join(D, "mudtmp", f), tmp_path / "mudtmp" / f)
    assert "ADDING FILE\t4EDIT\tSAV55" in ndem.run(str(tmp_path))

    def free_total(path):
        db = _Db(str(path), SAV_BLOCK)
        cnt = db.ws[1024]
        return sum(db.ws[1024 + 1 + k] >> 18 for k in range(cnt))

    def blocks_of(path, name):
        db = _Db(str(path), SAV_BLOCK)
        nm = ndem._sixbit(name)
        for pg in db.dir_pages():
            for n, info in db._pairs(pg * 1024):
                if n == nm:
                    return info >> 28
        raise AssertionError("%s not in %s" % (name, path))

    sav = tmp_path / "mudsav" / "sav.file"
    before = free_total(sav)
    nblocks = blocks_of(sav, "4EDIT")
    assert nblocks > 0
    (tmp_path / "mudtmp" / "delete.savs").write_text("4EDIT SAV55\nNOSUCH SAV99\n")
    log = ndem.run(str(tmp_path))
    assert "DELETING FILE\t4EDIT\tSAV55" in log
    assert "NOSUCH" not in log  # ignored, per the manual
    assert not (tmp_path / "mudtmp" / "delete.savs").exists()

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    load_tool(ip, "NEWLF")

    def ev(s):
        ip.out = io.StringIO()
        pymdl.evaluate_str(s, ip)
        return ip.out.getvalue()

    out = ev("<STATUS>")
    assert "SAV FILE\n\nDIRECTORY #1\t\t0\tFILES" in out  # SAV emptied
    assert "TOTAL NUMBER OF FILES= 1" in out  # FIXUP untouched
    assert "4EDIT" not in ev('<FIND-FILE "SAV;4EDIT SAV55">')
    after = free_total(sav)
    assert after >= before + nblocks  # the blocks came back

    # salvage is idempotent: a second pass changes nothing
    db = _Db(str(tmp_path / "mudsav" / "sav.file"), SAV_BLOCK)
    fm1 = db.ws[1024:2048]
    db.salvage()
    assert db.ws[1024:2048] == fm1


def test_ndem_directory_overflow_rehash(tmp_path):
    # §4.2.1: "If a 'directory' overflows, a new 'directory' is added during
    # this pass, and all the 'directories' are recreated (all the 'files'
    # have to be rehashed)" -- ndem ADDIR.  A synthetic one-directory SAV
    # database overflows at the 512th 'file'; afterward the count is 2, the
    # era reader (newlf/DBMAIN) still finds every 'file', and the salvager
    # reclaims the orphaned old directory page.
    import io

    import pymdl
    from pymdl import its36
    from pymdl.mudbug import load_tool
    from pymdl.ndem import SAV_BLOCK, _Db

    def synth(path, unit_pages_free):
        ws = [0] * (3 * 1024)
        ws[0] = 1  # one directory,
        ws[1] = 2  # at page 2
        ws[1024] = 1  # free map: one area
        ws[1024 + 1] = (unit_pages_free << 18) | 3  # from block 3
        open(path, "wb").write(its36.encode(ws))

    (tmp_path / "mudsav").mkdir()
    synth(tmp_path / "mudsav" / "sav.file", 600)
    synth(tmp_path / "mudsav" / "fixup.file", 600)

    db = _Db(str(tmp_path / "mudsav" / "sav.file"), SAV_BLOCK)
    msgs = []
    for i in range(512):
        block = db.alloc(1)
        db.write_blocks(block, [i + 1])
        db.insert("F%04d" % i, 55, 1, block, log=msgs.append)
    assert "ADDING DIRECTORY" in msgs
    assert db.ndirs == 2
    db.salvage()  # reclaim the old dir page
    db.save()

    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(tmp_path)
    load_tool(ip, "NEWLF")

    def ev(s):
        ip.out = io.StringIO()
        pymdl.evaluate_str(s, ip)
        return ip.out.getvalue()

    assert "TOTAL NUMBER OF FILES= 512" in ev("<STATUS>")
    for nm in ("F0000", "F0007", "F0510", "F0511"):
        assert nm in ev('<FIND-FILE "SAV;%s SAV55">' % nm)
    # the orphaned old directory (page 2 = 1 block) is free again
    db = _Db(str(tmp_path / "mudsav" / "sav.file"), SAV_BLOCK)
    cnt = db.ws[1024]
    frees = [(db.ws[1024 + 1 + k] >> 18, db.ws[1024 + 1 + k] & 0o777777) for k in range(cnt)]
    assert any(start <= 2 < start + ln for ln, start in frees)


def test_val_answers_none_for_an_unassigned_atom():
    """A null value pointer means UNASSIGNED, not "read address 0".

    Image.val follows the LOCI at atom+1 to the real (type, value) pair, which
    is right -- but with no guard a ptr of 0 read addresses 0 and 1 and handed
    that back as a value.  Every unassigned global in an image reported the
    same fictitious pair as a result.  Reported by the zork-player session
    against tape 9006255's MADMAN;MADADV SAVE (GRATE!-WORDS, word 5150, typed
    as DECL); reproduced on this image, which the suite carries.

    The danger was a TOOL and the INTERPRETER disagreeing about the same bytes:
    val() calling an atom assigned while the interpreter correctly answered
    UNASSIGNED-VARIABLE, with nothing to indicate which was confused.
    """
    import os

    from eradata import ARCHIVE

    from pymdl.mdlsave import Image

    img = Image(os.path.join(ARCHIVE, "7005458", "mudsav", "newmud.save"))
    nulls = [
        a for a in range(2, 20000, 2) if (w := img.rd(a + 1)) is not None and (w & 0o777777) == 0
    ]
    assert nulls, "this image should contain unassigned atoms to check"
    assert all(img.val(a) is None for a in nulls)
    # and the guard is specific: a REAL pointer still resolves
    live = next(
        a
        for a in range(2, 20000, 2)
        if (w := img.rd(a + 1)) is not None and (w & 0o777777) and img.val(a) is not None
    )
    assert img.val(live) is not None
