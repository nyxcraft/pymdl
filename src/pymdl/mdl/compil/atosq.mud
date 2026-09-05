;"ATOSQ -- a SUBR's address to its SQUOZE name word.

A STAND-IN, and the only one in this directory that stands in for surviving
ERA ASSEMBLY rather than for nothing.  7005401/compil/atosq.ucr005 and
muddle <mdl.comp>/atosq.mud.1 are the same 448 bytes (the second carries
four trailing ^C of tape padding and nothing else), and they read:

	<TITLE  ATOSQ>
	<DECLARE (\"VALUE\" ANY <PRIMTYPE WORD>)>
	<DPUSH  TP* (AB)>
	<PUSHJ  P* IATOSQ>
	<JRST   FINIS>
	<INTERNAL-ENTRY IATOSQ 1>
	<SUBM   M* (P)>
	<MOVE   E* (TP)>
	<PUSHJ  P* ATOSQ>     ; the INTERPRETER's ATOSQ -- see mudsqu.mid.28:74
	<JRST   FALS>         ; fail-return: not in the symbol table
	<MOVE   B* E>
	<MOVSI  A* <TYPE-CODE FIX>>

so the file is a shell and the work is the interpreter's own routine: take
a SUBR's ADDRESS, find it in the SQUOZE symbol table BY that address, and
answer the symbol's NAME word.  No match is the fail-return, which is where
the #FALSE comes from.  pymdl serves that routine natively.

WHY THIS IS NOT THE ASSEMBLY ITSELF.  FILE-ASSEMBLE does assemble
atosq.ucr005 here -- it answers (ATOSQ!-ISYMANA) and writes a 365-byte
nbin, and that nbin's ATOSQ was measured against the shipped era
9006255/compil/atosq.nbin on ,NTH ,PUT ,RETURN ,ASCII ,TYPE? and ,+ and
agrees on every one, #FALSE for ATOMs alike.  But ATOSQ is part of the
ASSEMBLER, so assembling it means using the assembler to build a piece of
itself.  assem.fbin opens <PACKAGE \"CODING\" \"IC\"> and ATOSQ interns on
that IC; and 9000697's mdllib/coding.fbin.4 shows the shape outright --

	<SETG ATOSQ %<RSUBR '[%<PCODE \"5ASSEM\" 0> ATOSQ
			      #DECL (\"VALUE\" ANY <PRIMTYPE WORD>)]>>

-- ATOSQ is entry 0 of the assembler's own pure block, carrying exactly
this file's DECLARE, and ASSEMBLE, ASSEMBLE1 and FILE-ASSEMBLE are further
entries of the SAME block.  pcomp.load.13 line 41 FLOADs COMPIL;ATOSQ.NBIN
outright, and the tapes ship that pre-assembled binary beside the assembly
source.  SBRNAM can take the FILE-ASSEMBLE path here because pass1 FLOADs
it long after the assembler is up and it is no part of the assembler; this
one is loaded as the assembler comes up, and cannot.

THE THIRD CLAUSE IS THE ONE THE ROUTINE EXISTS FOR.  A stand-in that knew
only ATOM and STRING answered #FALSE for every SUBR -- measured against the
era binary, #FALSE on all six SUBRs above where the era answers a name word
-- and comcod's unguarded

	<SET ITM <CHTYPE <ATOSQ ,.ITM> MUDREF>>

then CHTYPEs that #FALSE to MUDREF: STORAGE-TYPES-DIFFER, which is what
symana's ASCII-ANA, GVAL-ANA and SETG-ANA died of (`,.ITM' is #SUBR RETURN
there).  Address-to-name is exactly HACK-NAME, which pymdl serves natively
for the same reason this file exists -- SBRNAM was assembly too.

This file is the ONE copy.  era_compiler.py carried a second, four-clause
text of its own; _helper_source prefers the in-tree copy, so that one was
shadowed and never reached, and this one had drifted to three clauses --
the SUBR clause was fixed in the copy that does not load.  The literal is
gone now; _HELPER_SOURCES names this file and nothing else."

<DEFINE ATOSQ (X) #DECL (("VALUE" <OR <PRIMTYPE WORD> FALSE>))
	<COND (<TYPE? .X ATOM> <SQUOZE <SPNAME .X> 0 T>)
	      (<TYPE? .X STRING> <SQUOZE .X 0 T>)
	      (<AND <OR <TYPE? .X SUBR> <TYPE? .X FSUBR>>
		    <SET X <HACK-NAME .X>>>
	       <SQUOZE <SPNAME .X> 0 T>)
	      (T <>)>>
