;"WOFCH -- the word of a character: five copies of it, one per 7-bit byte.

A RECONSTRUCTION.  No source for this exists on any tape: the shipped
wofch.fbin is two lines, <PCODE \"WOFCH\"> and a SETG of an RSUBR whose code
slot is %<PCODE \"WOFCH\" 0> -- a pointer into the pure-code database.  What
is written here is the block's code read back into the MDL assembler's own
language, in the style of the one assembler source that does survive beside
it (atosq.ucr005), and it is checked by ASSEMBLING IT: era_compiler builds
this file with CODING's FILE-ASSEMBLE under EC_SOURCE, and
tests/test_assembler_reconstructions.py compares the words against the block
in 9006255/mudsav/sav.file.

THE BLOCK.  Disassembled 2026-09-09, it holds three routines, each followed
by its literals and by the assembler's global-symbol record --

	  0-6	WOFCH    MOVE B,1(AB) / IMUL B,[2010040201] / LSH B,1 /
			 MOVSI A,<TYPE-CODE WORD> / JRST FINIS; the literal; 0
	 7-38	SNAMES   an ITS routine (ILDB/IDPB loop folding a STRING to
			 SIXBIT, then .CALL) that nothing in the compiler names
	39-54	POPWR2   see popwr2.mud

so the fbins' offsets 0 and 39 are the first and third entries of one
GROUP-GLUEd block.  SNAMES is left as it is: no fbin points at it, no load
file mentions it, and its .CALL block is ITS-only.

WHAT IS VERIFIED AND WHAT IS NOT.  The five instructions and the literal are
word-identical to the block (6/6).  The trailer is not: the block's WOFCH
entry ends in ONE zero word, an assembler output with no global symbol at
all, while every <TITLE> this assembler (and every revision of it we hold)
emits records the name -- squoze, address, count -- as POPWR2's entry in the
same block does.  So the block's WOFCH came out of an assembler we do not
have, and this file reproduces its CODE, not its record.  Nothing executes
the record; GLUE reads it, and the fbins bypass GLUE." 

	<TITLE	WOFCH>

	<DECLARE ("VALUE" WORD CHARACTER)>
	<MOVE	B* 1(AB)>
	<IMUL	B* [<(*2010*) *40201*>]>
	<LSH	B* 1>
	<MOVSI	A* <TYPE-CODE WORD>>
	<JRST	FINIS>
