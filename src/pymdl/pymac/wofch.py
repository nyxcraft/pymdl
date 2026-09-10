"""The pure-code block "WOFCH" -- WOFCH and POPWR2, this machine's code for it.

Two of the compiler's helpers ship as pointers into one pure-code block:
wofch.fbin is %<PCODE "WOFCH" 0> and popwr2.fbin is %<PCODE "WOFCH" 39>.  The
block is hand-written assembler whose source is lost; compil/wofch.mud and
popwr2.mud are it read back into assembler source (see compil/CHANGES.md),
and this module is the same code in Python -- the pymac peer, so the compiler
runs with the PDP-10 emulator switched off (PYMDL_NO_PDP10).  era_compiler
registers both as apply-boundary overrides on the RSUBR names, the way
PRIM-CODE and CONVERT-SAT are (see pymac/primhk.py).

Both follow the block's WORDS, not a reading of the DECLs, and the test
tests/test_assembler_reconstructions.py holds them against the era code
running on the emulator -- WOFCH on all 128 characters, POPWR2 on thirty
inputs including the one the block answers nonsense for.

  WOFCH   CHARACTER -> WORD.   MOVE B,1(AB) / IMUL B,[2010040201] / LSH B,1:
          the character replicated into all five 7-bit bytes, bit 0 clear --
          the PDP-10 idiom for comparing or filling five string bytes at once.
  POPWR2  FIX -> <OR FIX FALSE>.  (-X) AND X is X only for a power of two --
          and for 0; JFFO then counts the leading zeros of the one bit and the
          answer is 35 minus the count.  So 1 -> 0, 1024 -> 10, 6 -> #FALSE,
          and 0 -> 35: JFFO on zero leaves the count 0 and does not jump.  The
          block's answer, kept (MIM's later MDL rewrite added a <==? .X 0>
          guard; nothing in the compiler asks about 0).
"""

from .. import types as T

_W36 = (1 << 36) - 1
_REPLICATE = 0o2010040201  # 1 + 2^7 + 2^14 + 2^21 + 2^28


def wofch(interp, args):
    c = args[0]
    code = ord(c.ch) if isinstance(c, T.Character) else int(getattr(c, "value", 0))
    return T.Fix(((code & 0o177) * _REPLICATE << 1) & _W36).chtype("WORD")


def popwr2(interp, args):
    x = int(args[0].value) & _W36
    a = (-x) & _W36 & x
    if a != x:
        return T.False_()
    if a == 0:
        return T.Fix(35)  # JFFO's zero case
    return T.Fix(a.bit_length() - 1)  # 35 - leading zeros
