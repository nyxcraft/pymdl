"""<REMOVE> takes the atom off the OBLIST, and a bare READ then makes a NEW one.

MDL 55, measured 2026-09-09 on apsim: after <REMOVE "FOO" <ROOT>> a bare FOO is
a fresh atom in INITIAL (GASSIGNED? #FALSE, OBLIST? INITIAL's), and an atom
REMOVEd through an LVAL no longer ==? the bare name.  pymdl gave the removed
atom back (its cells are keyed by PNAME and tag, and INITIAL and ROOT share
the tag), which is how mudbug/coding.mud's <REMOVE "TITLE" <ROOT>> + DEFINE
overwrote the compiler's own TITLE."""

import pymdl
from pymdl import eval as _ev
from pymdl import unparse
from pymdl.reader import Reader


def _ev_all(forms):
    ip = pymdl.new_interpreter()
    return [unparse(_ev.evaluate(ip, Reader(f, ip).read()), ip) for f in forms]


def test_removed_pname_reads_as_a_fresh_unassigned_atom():
    got = _ev_all(
        [
            '<SETG <INSERT "FOO" <ROOT>> 1>',
            '<REMOVE "FOO" <ROOT>>',
            "<GASSIGNED? FOO>",
            "<==? <OBLIST? FOO> <MOBLIST INITIAL>>",
            '<LOOKUP "FOO" <ROOT>>',
        ]
    )
    assert got[2] == "#FALSE ()"
    assert got[3] == "T"
    assert got[4] == "#FALSE ()"


def test_removed_atom_is_a_different_atom_that_keeps_its_values():
    got = _ev_all(
        [
            '<SETG <INSERT "BAR" <ROOT>> 1>',
            "<SET X BAR>",
            "<SET BAR 7>",
            "<REMOVE .X>",
            "<GASSIGNED? BAR>",
            "<==? .X BAR>",
            "<OBLIST? .X>",
            "<GVAL .X>",
            "<LVAL .X>",
            "<ASSIGNED? BAR>",
            # re-homing it brings the values back under the name (15.7.6)
            "<INSERT .X <ROOT>>",
            ",BAR",
        ]
    )
    assert got[4] == "#FALSE ()"
    assert got[5] == "#FALSE ()"
    assert got[6] == "#FALSE ()"
    assert got[7] == "1"
    assert got[8] == "7"
    assert got[9] == "#FALSE ()"
    assert got[11] == "1"
