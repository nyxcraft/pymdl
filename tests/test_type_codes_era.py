"""Built-in TYPE codes pinned to what MDL 55 itself answers.

`<CHTYPE <TYPE-C x> FIX>` is the census number the compiler assembles into
instructions and the marshaller writes on type words.  spec_subrs._TYPMAK_CODE
carries it for each built-in; a TYPE missing from that table is allocated a
fresh code past NUMPRI (82), where coding.mud's TYPE-WORD treats it as a
NEWTYPE -- PQUOTEd into the reference vector -- instead of the absolute
$TLOSE+code address a built-in gets.

That is how UNBOUND went wrong.  It was not in the table, so it drew 83, and
every "OPTIONAL" argument WITHOUT a default -- whose unsupplied slot is the
UNBOUND type word -- compiled to PUSH TP,7(R) where MDL 55 emits
PUSH TP,-77771 (tools/era_oracle.py cases GHOA, GHAOA, GHAOBA and twins: same
word count, one word different, correct answer, invisible to every size check).

The anchors were measured on ecomp.55save via apsim, 2026-09-08.
"""

import os
import sys

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "src"))

import pymdl
from pymdl import eval as _ev
from pymdl import unparse
from pymdl.reader import Reader

# (type, code MDL 55 answers for <CHTYPE <TYPE-C type> FIX>) -- the COMPLETE
# built-in census, every type <ALLTYPES> listed on ecomp.55save with a code at
# or below NUMPRI; codes above it in that image are environment NEWTYPEs.
MEASURED = [
    ("LOSE", 0),
    ("FIX", 1),
    ("FLOAT", 2),
    ("CHARACTER", 3),
    ("SUBR", 5),
    ("FSUBR", 6),
    ("UNBOUND", 7),
    ("ILLEGAL", 9),
    ("TIME", 10),
    ("LIST", 11),
    ("FORM", 12),
    ("SEGMENT", 13),
    ("FUNCTION", 14),
    ("CLOSURE", 15),
    ("LOCL", 16),
    ("FALSE", 17),
    ("UVECTOR", 19),
    ("OBLIST", 20),
    ("VECTOR", 21),
    ("CHANNEL", 22),
    ("LOCV", 23),
    ("TAG", 26),
    ("PROCESS", 27),
    ("MACRO", 32),
    ("TUPLE", 34),
    ("FRAME", 37),
    ("STRING", 38),
    ("ATOM", 39),
    ("LOCD", 40),
    ("BYTES", 41),
    ("ENVIRONMENT", 42),
    ("ACTIVATION", 43),
    ("ASOC", 44),
    ("LOCU", 45),
    ("LOCS", 46),
    ("LOCA", 47),
    ("TEMPLATE", 49),
    ("LOCT", 50),
    ("LOCR", 51),
    ("QUICK-RSUBR", 53),
    ("QUICK-ENTRY", 54),
    ("WORD", 56),
    ("RSUBR", 57),
    ("CODE", 58),
    ("PRIMTYPE-C", 59),
    ("BITS", 60),
    ("STORAGE", 61),
    ("PICTURE", 62),
    ("LINK", 64),
    ("IHEADER", 65),
    ("HANDLER", 66),
    ("LOCAS", 67),
    ("DECL", 68),
    ("DISMISS", 69),
    ("RSUBR-ENTRY", 71),
    ("SPLICE", 72),
    ("PCODE", 73),
    ("TYPE-W", 74),
    ("TYPE-C", 75),
    ("READA", 77),
    ("LOCB", 80),
    ("INTERNAL", 81),
    ("OFFSET", 82),
]

NUMPRI = 82  # spec_subrs._type_code allocates NEWTYPEs above this


@pytest.fixture(scope="module")
def ip():
    return pymdl.new_interpreter()


@pytest.mark.parametrize("name,code", MEASURED)
def test_builtin_type_code_matches_mdl_55(ip, name, code):
    got = unparse(_ev.evaluate(ip, Reader("<CHTYPE <TYPE-C %s> FIX>" % name, ip).read()), ip)
    assert got == str(code), "<TYPE-C %s> is %s here, %d on MDL 55" % (name, got, code)


def test_no_builtin_is_numbered_like_a_newtype(ip):
    """Anything in the census must sit below NUMPRI, or coding.mud's
    TYPE-WORD sends it through the reference vector instead of emitting the
    absolute type-word address -- which is exactly the UNBOUND fault."""
    from pymdl.subrs.spec_subrs import _TYPMAK_CODE

    high = {k: v for k, v in _TYPMAK_CODE.items() if v > NUMPRI}
    assert not high, "census codes above NUMPRI: %s" % high
