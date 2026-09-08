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

# (type, code MDL 55 answers for <CHTYPE <TYPE-C type> FIX>)
MEASURED = [
    ("LOSE", 0),
    ("FIX", 1),
    ("UNBOUND", 7),  # TUNBOU -- "type given to unbound or unassigned atom"
    ("LIST", 11),
    ("FALSE", 17),
    ("VECTOR", 21),
    ("ATOM", 39),
    ("TEMPLATE", 49),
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
