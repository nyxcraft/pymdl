;"POPWR2 -- the base-2 logarithm of a power of two, FALSE for anything else.

A RECONSTRUCTION, checked by assembly.  The shipped popwr2.fbin is a
pointer, %<PCODE \"WOFCH\" 39>, into the pure-code block described in
wofch.mud; no assembler source for it survives.  This file is that block's
words 39-54 read back into the MDL assembler's language, and FILE-ASSEMBLE
turns it back into those sixteen words exactly -- code, the literal -35,
and the global-symbol record (squoze POPWR2, 0, 2) -- measured 2026-09-09
and pinned in tests/test_assembler_reconstructions.py.

HOW IT WORKS.  (-X) AND X is X only for a power of two (and for 0); JFFO
then counts the leading zeros of that one bit, and 35 minus the count is
the logarithm.  Zero passes the test -- JFFO on 0 leaves the count 0 and
does not jump -- so the era answers 35 for 0, which is nonsense nothing in
the compiler ever asks for (cargen passes a QUOTE-CODE multiplier, bitsgen
a mask + 1).

THE OTHER SOURCE.  MIM's later compiler (muddle mim/development/mim/mimc/
cargen.mud, line 1070) defines POPWR2 in MDL -- a shift loop behind the same
two's-complement test, with a <==? .X 0> guard added in front -- and until
2026-09-09 this file was that text verbatim.  It agrees with the block on 29
of 30 measured inputs and differs on 0.  It is kept in that file, where it
is era source; this one reproduces the era's CODE.

ON THE LABELS.  The block records no local labels, so GOTBIT and FALS are
ours.  Not FOO, though atosq.ucr005 uses it: FOO is an interpreter symbol
in the compiler image's table (4633 names; 702061 on the 55), and this
assembler resolves a FORWARD reference to an undefined label against that
table at once -- so <JFFO A* FOO> before FOO's definition assembled to the
interpreter's FOO and the compile of anything calling POPWR2 died on a zero
word there (measured 2026-09-09).  atosq's FOO is a backward reference and
never asks the table." 

	<TITLE	POPWR2>

	<DECLARE ("VALUE" <OR FIX FALSE> FIX)>
	<MOVN	A* 1(AB)>
	<AND	A* 1(AB)>
	<CAME	A* 1(AB)>
	<JRST	FALS>
	<JFFO	A* GOTBIT>
GOTBIT	<ADD	B* [-35]>
	<MOVNS	B>
	<MOVSI	A* <TYPE-CODE FIX>>
	<JRST	FINIS>

FALS	<MOVEI	B* 0>
	<MOVSI	A* <TYPE-CODE FALSE>>
	<JRST	FINIS>
