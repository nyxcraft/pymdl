"""The M-code machine, round 1: load MIMC's output, run HASH.

The corpus is MIMC's own -- mimc/hash.mima is what the MIM compiler emitted
for mimc/hash.mud, and boot.mima is MUM's hand-written bootstrap.  Both are
vendored under tests/data/era/muddle/... from PDP-10/muddle (~/muddle), as the
era binaries are from the tape.

The oracle for HASH is a transcription of hash.mud into Python, over the same
type codes the machine assigns.  What that tests is the INSTRUCTION SEMANTICS
-- LOOP and its branches, the NTH/REST/EMPTY families, DISPATCH on the
primtype code, OPT-DISPATCH binding a default, FRAME/CALL/RETURN recursion,
XOR/ROT/ADD in 32 bits -- not the codes themselves, which are ours.  Once
pymdl reads MIM's dialect (ADECL, CASE, ROT32, GBIND) the interpreted hash.mud
replaces the transcription and the comparison becomes pymdl's usual one,
interpreted against compiled.
"""

from __future__ import annotations

import os

import pytest

import pymdl
from pymdl import types as T
from pymdl.mim import Machine, MimError, MSubr, load_file
from pymdl.mim.machine import rot32, s32
from pymdl.reader import Reader

HERE = os.path.dirname(os.path.abspath(__file__))
MIM = os.path.join(HERE, "data", "era", "muddle", "mim", "development", "mim")
HASH_MIMA = os.path.join(MIM, "mimc", "hash.mima")
BOOT_MIMA = os.path.join(MIM, "boot", "boot.mima")


def machine_with_hash():
    ip = pymdl.new_interpreter()
    m = Machine(ip)
    mod = load_file(ip, HASH_MIMA)
    m.load(mod)
    return ip, m, mod


def rd(ip, text):
    return Reader(text, ip).read()


# ---------------------------------------------------------------------- loader


def test_hash_module_loads_as_mdl():
    ip, m, mod = machine_with_hash()
    assert mod.name == "HASH"
    assert list(mod.functions) == [
        "HASH",
        "HASH-ATOM",
        "HASH-STRING",
        "HASH-LIST",
        "HASH-VECTOR",
        "HASH-UVECTOR",
        "HASH-BYTES",
        "NEWTYPE?",
    ]
    h = mod.functions["HASH"]
    assert h.params == ["OBJ6", "POS7"]
    assert "HASH8" in h.temps and h.temps["HASH8"] is None
    assert h.word is not None and h.word.type_name == "WORD"
    # the module's own top level ran: its MANIFEST globals are in the interpreter,
    # on the PACKAGE's own OBLIST -- so look them up through the SETG forms' atoms
    setgs = {f.items[1].name: f.items[1] for f in mod.toplevel if f.items[0].name == "SETG"}
    assert ip.gval(setgs["PSTRING"].name, setgs["PSTRING"].oblist).value == 5
    assert ip.gval(setgs["ONE-IN-LH"].name, setgs["ONE-IN-LH"].oblist).value == 65536
    assert all(fn.kind == "GFCN" for fn in mod.functions.values())
    # DEAD notes are dropped, the other system's arms are dropped
    assert mod.dead_dropped > 50
    assert mod.arms_dropped > 0
    hs = mod.functions["HASH-STRING"]
    ops = [i.op for i in hs.code]
    assert "ROT" in ops and "LSH" not in ops  # the UNIX arm, not the TOPS-20 emulation
    assert hs.labels["MAP8"] < hs.labels["MAPAP11"]


def test_functions_install_as_gvals():
    ip, m, mod = machine_with_hash()
    for fn in mod.functions.values():
        assert isinstance(ip.gval(fn.atom.name, fn.atom.oblist), MSubr)
    m.load(mod)  # reloading over an MSUBR is fine
    # but a function whose ATOM already has a non-MSUBR GVAL -- a builtin -- is
    # refused unless the caller says override=True; nothing is clobbered silently
    fn = mod.functions["HASH"]
    fn.atom = rd(ip, "LENGTH")
    with pytest.raises(MimError) as ei:
        m.load(mod)
    assert "LENGTH" in str(ei.value)
    assert ip.gval("LENGTH").type_name == "SUBR"


def test_boot_module_reads_mums_own_types():
    ip = pymdl.new_interpreter()
    mod = load_file(ip, BOOT_MIMA)
    kinds = {fn.kind for fn in mod.functions.values()}
    assert kinds == {"GFCN", "FCN"}  # boot carries both function headers
    assert len(mod.functions) >= 27
    assert "T$UNBOUND" in ip.newtypes
    assert "T$READ" in mod.function_refs  # the ^Z marks were lifted, not lost
    fn = mod.functions["T$READ"]
    assert fn.params == ["T$INCHAN4"]
    assert "TEMP3" in fn.temps  # declared TEMP3:LBIND -- the :TYPE is stripped


# --------------------------------------------------------------- the oracle


def py_hash_string(s, pos):
    h = 0
    for ch in s:
        h = rot32(h, 17) ^ pos ^ ord(ch)
        pos += 1
    return h


def py_hash_words(ints, pos):
    h = 0
    for v in ints:
        h = rot32(h, 17) ^ v ^ pos
        pos += 1
    return h


class Oracle:
    """hash.mud, transcribed, with EXPAND-FLAG false (the default)."""

    def __init__(self, ip, m):
        self.ip, self.m = ip, m
        self.root = rd(ip, "ROOT")

    def code(self, obj):
        return self.m.types.code(obj.type_name)

    def hash(self, obj, pos=0):
        ftyp = self.code(obj) & 7
        if ftyp == 0:
            h = obj.value
        elif ftyp == 5:
            h = py_hash_string(obj.value, pos + 65536)
        elif ftyp == 1:
            h = self.hash_seq(obj.items, pos + 65536)
        elif ftyp == 2:
            h = self.hash_atom(obj, pos + 65536)
        elif ftyp == 4 or ftyp == 6:
            h = py_hash_words([x.value for x in obj.items], pos + 65536)
        elif ftyp == 7:
            h = self.hash_seq(obj.items, pos + 65536)
        else:
            raise AssertionError(ftyp)
        h = rot32(h, 17) ^ self.code(obj)  # not a NEWTYPE, in these tests
        return h ^ pos

    def hash_seq(self, items, pos):
        h = 0
        for e in items:
            h = rot32(h, 17) ^ self.hash(e, pos + 65536) ^ pos
            pos += 1
        return h

    def hash_atom(self, atm, pos):
        if atm == self.root:
            return 82 ^ pos
        h = rot32(py_hash_string(atm.name, pos + 65536), 17)
        ob = self.m._oblist_of(atm)
        return h ^ self.hash(ob, pos + 65536)


CASES = [
    "5",
    "-3",
    "0",
    '"A"',
    '"HELLO WORLD"',
    '""',
    "(1 2 3)",
    "()",
    "<>",
    '[1 "A" (2 3)]',
    "![1 2 3!]",
    "T",
    "FOO",
    "ROOT",
    '(T "x" [FOO 7])',
]


@pytest.mark.parametrize("text", CASES)
def test_hash_matches_the_transcription(text):
    ip, m, mod = machine_with_hash()
    obj = rd(ip, text)
    want = Oracle(ip, m).hash(obj, 0)
    got = m.call("HASH", obj, T.Fix(0))
    assert isinstance(got, T.Fix)
    assert got.value == want, text
    assert got.value == s32(got.value)  # a 32-bit word came back


def test_hash_default_position_via_opt_dispatch():
    ip, m, mod = machine_with_hash()
    obj = rd(ip, '"MDL"')
    assert m.call("HASH", obj).value == m.call("HASH", obj, T.Fix(0)).value
    assert m.call("HASH", obj, T.Fix(3)).value != m.call("HASH", obj).value


def test_anchors_read_off_the_code():
    ip, m, mod = machine_with_hash()
    # HASH-STRING "A" at 0: rot32(0,17) ^ 0 ^ 65
    assert m.call("HASH-STRING", rd(ip, '"A"'), T.Fix(0)).value == 65
    # HASH-ATOM of ROOT itself: <XOR POS5 #WORD *122*>, and *122* is 82
    assert m.call("HASH-ATOM", rd(ip, "ROOT"), T.Fix(0)).value == 82
    assert m.call("HASH-ATOM", rd(ip, "ROOT"), T.Fix(1)).value == 83
    # a BYTES goes through HASH-BYTES: EMPUB?/NTHUB/RESTUB over pymdl's BYTES
    b = T.Bytes([T.Fix(1), T.Fix(2), T.Fix(3)], 8)
    assert m.call("HASH-BYTES", b, T.Fix(0)).value == py_hash_words([1, 2, 3], 0)


def test_stack_is_balanced_after_a_call_tree():
    ip, m, mod = machine_with_hash()
    m.call("HASH", rd(ip, '(T "x" [FOO 7] (1 (2 (3))))'), T.Fix(0))
    assert m.stack == []


def test_the_machine_names_what_it_lacks():
    ip, m, mod = machine_with_hash()
    fn = mod.functions["NEWTYPE?"]
    from pymdl.mim.loader import Instr

    fn.code.insert(1, Instr("SYSOP", [rd(ip, "'GTSTS")]))
    with pytest.raises(MimError) as ei:
        m.call("NEWTYPE?", T.Fix(1))
    assert "SYSOP" in str(ei.value) and "NEWTYPE?" in str(ei.value)
