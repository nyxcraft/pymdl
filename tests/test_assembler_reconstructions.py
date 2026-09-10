"""The assembler sources in compil/ that stand for era binaries, assembled and
compared word for word with the era's own machine code.

Three helpers of the compiler ship as binaries.  atosq.ucr005 is the era's
own assembly source, vendored verbatim; wofch.mud and popwr2.mud are
RECONSTRUCTIONS read back from the pure-code block their fbins point into
(no source survives).  A reconstruction earns the word only by measurement:
CODING's FILE-ASSEMBLE, interpreted, turns each file into an RSUBR, and the
code words are compared with the era's -- the four shipped atosq/natosq
binaries (all identical), and the WOFCH block in 9006255/mudsav/sav.file.

WOFCH's residual is recorded rather than hidden: the block's WOFCH entry
ends in one zero word where every <TITLE> this assembler emits records the
global symbol (squoze, address, count), so the five instructions and the
literal are checked (6/6) and the trailer is asserted to be exactly that
difference and nothing else.  POPWR2's sixteen words match entire."""

import io
import os
import shutil

import pytest

import pymdl
from pymdl import types as T
from pymdl import unparse

_CORPUS = os.environ.get("PYMDL_ERA_CORPUS", os.path.expanduser("~/mdl-1971-1987/mdl"))
_COMPIL = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src", "pymdl", "mdl", "compil"
)
_NEED = (
    os.path.join(_CORPUS, "7005458", "mudsav", "squoze.tab55"),
    os.path.join(_CORPUS, "9006255", "mudsav", "sav.file"),
    os.path.join(_CORPUS, "9006260", "clr", "atosq.nbin"),
    os.path.join(_CORPUS, "9006260", "clr", "natosq.nbin"),
)

pytestmark = pytest.mark.skipif(
    not all(os.path.isfile(p) for p in _NEED), reason="era corpus (PYMDL_ERA_CORPUS) not present"
)


def _words(ip, name):
    r = ip.gvals.get((name, None))
    assert getattr(r, "type_name", None) == "RSUBR", "%s is %s" % (
        name,
        getattr(r, "type_name", None),
    )
    return [x.value & ((1 << 36) - 1) for x in list(list(r.items)[0].items)]


@pytest.fixture(scope="module")
def coding(tmp_path_factory):
    from pymdl.mudbug import load_tool

    root = tmp_path_factory.mktemp("recon")
    for d in ("compil", "mudsav"):
        (root / d).mkdir()
    shutil.copy(_NEED[0], root / "mudsav" / "squoze.tab55")
    shutil.copy(_NEED[1], root / "mudsav" / "sav.file")
    shutil.copy(_NEED[2], root / "compil" / "eraatq.nbin")
    shutil.copy(_NEED[3], root / "compil" / "natosq.nbin")
    for leaf in ("atosq.ucr005", "wofch.mud", "popwr2.mud"):
        shutil.copy(os.path.join(_COMPIL, leaf), root / "compil" / leaf)
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._file_root = str(root)
    load_tool(ip, "CODING")

    def ev(s):
        ip.out = io.StringIO()
        return unparse(pymdl.evaluate_str(s, ip), ip)

    ev('<USE "CODING">')
    ev("<SET MESSAGE-CHANNEL <>>")
    return ip, ev


def test_the_era_atosq_source_assembles_to_every_shipped_atosq_binary(coding):
    ip, ev = coding
    shipped = {}
    for leaf in ("ERAATQ", "NATOSQ"):
        ip.gvals.pop(("ATOSQ", None), None)
        ev('<FLOAD "COMPIL;%s NBIN">' % leaf)
        shipped[leaf] = _words(ip, "ATOSQ")
    assert shipped["ERAATQ"] == shipped["NATOSQ"], "atosq.nbin and natosq.nbin differ"
    ev('<FILE-ASSEMBLE "COMPIL;ATOSQ UCR005" "COMPIL;ATOSQ NBIN" T>')
    ours = _words(ip, "ATOSQ")
    assert len(ours) == 20
    assert ours == shipped["ERAATQ"]


def test_popwr2_reconstruction_reproduces_its_block_words_entire(coding):
    from pymdl.subrs.nlibdb import s_sav_block

    ip, ev = coding
    blk = s_sav_block(ip, [T.String("WOFCH"), T.String("MUDSAV;SAV FILE")])
    era = [x.value & ((1 << 36) - 1) for x in blk.items]
    ev('<FILE-ASSEMBLE "COMPIL;POPWR2 MUD" "COMPIL;POPWR2 NBIN" T>')
    ours = _words(ip, "POPWR2")
    assert len(ours) == 16
    assert ours == era[39:55]
    # and the code does what the block's does, X=0 included (35, the era's own answer)
    assert [unparse(pymdl.evaluate_str("<POPWR2 %d>" % x, ip), ip) for x in (0, 1, 2, 1024, 6)] == [
        "35",
        "0",
        "1",
        "10",
        "#FALSE ()",
    ]


def test_wofch_reconstruction_reproduces_the_block_code_and_only_the_record_differs(coding):
    from pymdl.subrs.nlibdb import s_sav_block

    ip, ev = coding
    blk = s_sav_block(ip, [T.String("WOFCH"), T.String("MUDSAV;SAV FILE")])
    era = [x.value & ((1 << 36) - 1) for x in blk.items]
    ev('<FILE-ASSEMBLE "COMPIL;WOFCH MUD" "COMPIL;WOFCH NBIN" T>')
    ours = _words(ip, "WOFCH")
    assert ours[:6] == era[:6]  # five instructions and the replication literal
    # the residual, exactly: the block's entry ends in a single zero word; ours
    # carries the assembler's symbol record (squoze WOFCH, address 0, count)
    assert era[6] == 0 and era[7] != 0
    assert len(ours) == 9 and ours[7] == 0 and ours[8] == 2
    assert unparse(pymdl.evaluate_str("<WOFCH !\\A>", ip), ip) == "#WORD *406030140602*"
