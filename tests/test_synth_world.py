"""SPELUNK -- the synthetic five-room world that replaced the game corpus.

The 1977 game was a frozen test corpus here; its upkeep belongs to the game
project, not the interpreter's suite.  What its tests EXERCISED of pymdl is
what these keep, in a world written for the purpose: multi-file FLOAD with
NEWTYPEs, DEFMACs and associations (defs/world), a command loop reading a
character at a time and dispatching through vocabulary associations (verbs),
an ASSEMBLED RSUBR on the say path standing where TELL stood (speak.3 through
FILE-ASSEMBLE, the real era assembler), a lamp demon in the CLOCKER shape,
and a deterministic 25-point transcript -- byte-identical run to run without
pinning anything, because the world has no RANDOM in it.

Two things did NOT transfer, on purpose.  The 69.3% compiler-coverage figure
was Zork-specific -- it matched the era compiler's own ceiling on the same
source, a comparison no synthetic corpus can reproduce -- so the number
retired with the corpus; here the compiler must accept EVERY function, which
is a stronger local claim and a weaker historical one.  And the era-binary
certification never lived here at all: tests/data/era and the era-compiler
gates are untouched.

Day one this world found a real engine bug the game had never hit: TYI
dropped a part-consumed line's remaining characters the moment input_lines
emptied (the pipe branch answered end-of-file with characters still
buffered).  The game's scripts always ended with QUIT inside the last line.
A synthetic corpus earns its keep by being SHAPED differently.
"""

import io
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _HERE)

import pytest
from synth.loader import SRC, UNITS, load_world, play

import pymdl
from pymdl import eval as _ev
from pymdl import read
from pymdl import types as T
from pymdl.printer import unparse

WIN = [
    "TAKE KEY",
    "E",
    "TAKE LAMP",
    "LIGHT LAMP",
    "D",
    "D",
    "UNLOCK DOOR",
    "S",
    "OPEN CHEST",
    "TAKE COIN",
    "SCORE",
    "QUIT",
]


# -- phase 1: the sources round-trip through the reader/printer --------------


@pytest.mark.parametrize("unit", UNITS)
def test_sources_read_and_round_trip(unit):
    """Every form in every unit reads, prints, and re-reads to an equal print.

    The game corpus proved the reader on real-world-shaped source; these
    sources keep the shapes that mattered -- DECLs with OR/PRIMTYPE/REST,
    quoted parameters, segments, DEFMACs, strings with escapes -- in files
    small enough that a diff names the failing form.
    """
    from pymdl import read_all

    text = open(os.path.join(SRC, unit)).read()
    forms = read_all(text)
    assert forms, "%s read no forms" % unit
    for f in forms:
        p1 = unparse(f)
        assert unparse(read_all(p1)[0]) == p1, "%s: %s" % (unit, p1[:80])


# -- phases 4+5: the world loads and PLAYS ------------------------------------


def test_the_world_loads_with_decl_check_on():
    """Multi-file FLOAD, NEWTYPE, DEFMAC, GDECL, associations -- checking ON,
    which is stricter than the era game got (it loaded with checking off)."""
    ip = load_world()
    assert unparse(_ev.evaluate(ip, read("<TYPE ,FIELD>"))) == "ROOM"
    assert unparse(_ev.evaluate(ip, read("<TYPE ,LAMP>"))) == "OBJECT"
    assert unparse(_ev.evaluate(ip, read("<RDESC ,VAULT>"))).startswith('"You are in the vault')
    assert unparse(_ev.evaluate(ip, read("<GETPROP TAKE VERB>"))) == "V-TAKE"


def test_the_assembled_rsubr_answers_through_the_glue():
    """speak.3 through FILE-ASSEMBLE (the real assembler) to a real RSUBR,
    run on the in-process PDP-10: no arguments is #FALSE, any argument is T.
    Where the game had TELL, this world has BLESS -- the capability the
    assembled-TELL test proved, kept without the corpus."""
    ip = load_world()
    assert unparse(_ev.evaluate(ip, read("<TYPE ,BLESS>"))) == "RSUBR"
    assert isinstance(_ev.evaluate(ip, read("<BLESS>")), T.False_)
    assert unparse(_ev.evaluate(ip, read("<BLESS T>"))) == "T"
    assert unparse(_ev.evaluate(ip, read('<BLESS "any" 5>'))) == "T"


def test_the_winning_transcript_is_exact():
    """Boot to rank, deterministically: navigation, light, the conditional
    exit spliced in by UNLOCK, the container, treasure scoring, and QUIT."""
    t = play(WIN)
    assert "Welcome to SPELUNK" in t
    assert "(machine code answers)" in t, "START's BLESS call reached the RSUBR"
    assert "The iron door swings open." in t
    assert "A gold coin gleams inside." in t
    assert "Your score is 25 of a possible 25, in 12 moves." in t
    assert "rank of Spelunker First Class" in t
    assert "Do you wish to leave the game?" in t


def test_the_transcript_is_byte_identical_across_runs():
    """No RANDOM in the world, no pinning needed: two boots, one transcript."""
    assert play(WIN) == play(WIN)


def test_darkness_and_the_locked_door_gate_progress():
    t = play(["E", "D", "LOOK", "TAKE LAMP", "D"])
    assert "It is pitch dark. You cannot see a thing." in t
    assert "It is too dark to find anything." in t
    t2 = play(["TAKE KEY", "E", "TAKE LAMP", "LIGHT LAMP", "D", "D", "S"])
    assert "The iron door is locked." in t2


def test_the_lamp_demon_ticks_flickers_and_dies():
    """The CLOCKER shape: a per-turn demon with thresholds.  Fuel is 30; the
    demon ticks only while lit, so light it and wait it out."""
    cmds = ["E", "TAKE LAMP", "LIGHT LAMP"] + ["WAIT"] * 30 + ["LIGHT LAMP"]
    t = play(cmds)
    assert "The lamp is flickering." in t
    assert "The lamp goes out." in t
    assert "The lamp is spent." in t


def test_parser_error_paths_answer_in_character():
    t = play(["FROTZ", "TAKE", "GO", "TAKE SWORD", "N"])
    assert 'I don\'t know the word "FROTZ".' in t
    assert "Take what?" in t
    assert "Go where?" in t
    assert "I see no SWORD here." in t
    assert "You can't go that way." in t


def test_drop_and_retake_round_trips_the_object_lists():
    t = play(["TAKE KEY", "DROP KEY", "LOOK", "TAKE KEY", "I"])
    assert "Dropped." in t
    assert t.count("Taken.") == 2
    assert "a iron key" in t


# -- the compiled world plays the SAME game -----------------------------------


def _uncompiled():
    """A fresh interpreter that compiles nothing behind the caller's back."""
    ip = pymdl.new_interpreter()
    ip.out = io.StringIO()
    ip._no_pycompile_hook = True
    return ip


def test_compiled_world_plays_byte_identically():
    """Every FUNCTION compiled -- no refusals allowed, which is stronger than
    the game's coverage figure ever was -- and the compiled world's transcript
    must equal the interpreted world's, character for character.  The
    playthrough NAVIGATES, so a subtly wrong compiled value does not merely
    print differently, it sends the player somewhere else and the diff
    explodes (the project's differential method, applied to a whole program).
    """
    from pymdl import pycomp

    # BOTH interpreters opt out of the PYMDL_PYCOMPILE_ALL hook -- the same
    # exemption _maybe_pycompile documents for "the COMPILER's own working
    # interpreters", and for the same self-referential reason.  Under that
    # env var the hook compiles each DEFINE before this test sees it, so the
    # baseline transcript would not be INTERPRETED at all (it would compare
    # compiled against compiled), and the sweep below would meet RSUBRs where
    # it asserts FUNCTIONs -- which is exactly how it failed, on an assert
    # about types rather than on any transcript difference.
    t_interp = play(WIN, interp=load_world(_uncompiled()))

    ip = load_world(_uncompiled())
    # the WORLD's functions, by name -- the sweep must not demand the loaded
    # library (CODING, the assembler) compile too; its refusals are its own
    world = [
        "MAKE-ROOM",
        "MAKE-OBJECT",
        "PREPEND",
        "OBJ-HERE?",
        "FLAG?",
        "VOCAB",
        "SAY",
        "DARK?",
        "V-LOOK",
        "V-GO",
        "XFIND",
        "V-TAKE",
        "SPLICE-OUT",
        "V-DROP",
        "V-LIGHT",
        "V-UNLOCK",
        "V-OPEN",
        "V-INV",
        "V-SCORE",
        "V-WAIT",
        "V-QUIT",
        "LAMP-DEMON",
        "READ-LINE",
        "SPLIT",
        "DISPATCH",
        "RDCOM",
        "START",
    ]
    done, refused = 0, []
    for name in world:
        val = ip.gval(name)
        assert isinstance(val, T.Function), name
        try:
            rs = pycomp.compile_function(ip, val, name)
        except pycomp.Unsupported as e:
            refused.append("%s: %s" % (name, e))
            continue
        ip.gvals[name] = rs
        done += 1
    assert not refused, "the compiler refused:\n  " + "\n  ".join(refused)
    assert done == len(world)

    out = io.StringIO()
    t_comp = play(WIN, interp=ip, out=out)
    assert t_comp == t_interp, "compiled and interpreted transcripts differ"


def test_the_brace_read_macro_still_reads():
    """``#TYPE{...}`` -> ``<TYPE ...>``, a reader extension the era used.

    Synthetic since before the corpus left: the June sources never used the
    brace form, so this was already the only coverage.
    """
    from pymdl import read_all

    objs = read_all('#ROOM{"WHOUS" "West of House" 5} #EXIT{"NORTH" "NHOUS"}')
    assert [unparse(o) for o in objs] == [
        '<ROOM "WHOUS" "West of House" 5>',
        '<EXIT "NORTH" "NHOUS">',
    ]
