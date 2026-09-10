;"ATOSQ -- a SUBR's address to its SQUOZE name word.

SINCE 2026-09-09, THE BOOTSTRAP ONLY.  The era's assembly source is vendored
beside this file, verbatim, as atosq.ucr005 (448 bytes, byte-identical to
7005401/compil/atosq.ucr005), and CODING's FILE-ASSEMBLE turns it into the
same twenty words as EVERY shipped binary -- 9006260/clr/atosq.nbin and
natosq.nbin, mdl55's clr-60/natosq.nbin and atosqx.nbin, all four identical
to the assembled source (measured; tests/test_assembler_reconstructions.py).
Under EC_SOURCE era_compiler stages THIS text where coding.mud's line 96
<FLOAD "CLR;ATOSQ NBIN">s -- the assembler needs an ATOSQ to assemble
anything, this one included -- and once CODING is loaded it assembles
atosq.ucr005 and puts the era's own code in its place.  Every other
configuration FLOADs the shipped binary.  So what follows describes the
scaffolding, and the "STILL WRONG" below is the scaffolding's, in force only
for the few forms CODING's load itself evaluates.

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
gone now; _HELPER_SOURCES names this file and nothing else.

DOES IT COMPILE?  Being shipped as a binary means the SOURCE IS LOST, not
that compiling is nonsensical -- so a stand-in that cannot be compiled is a
defect, not a fact about the era.  Two stopped this one:

  * the DECL was malformed.  <(\"VALUE\" <OR ...>)> is a list with no decl
    following it, which is the compiler's DECL LIST AT END OF DECL; the
    form is alternating, as wofch.mud's ((\"VALUE\") WORD (C) CHARACTER) is.
  * past that, ANY function calling HACK-NAME failed STORAGE-TYPES-DIFFER.
    Measured with one-line controls: <HACK-NAME .X> would not compile while
    <SPNAME .X> (six characters) and <NTH .X 1> (three) both did.  pymdl
    served HACK-NAME natively as a SUBR, so coding.mud:847's <TYPE? ,.FCN
    FSUBR SUBR> passed and sent the compiler down the ATOSQ path, where the
    name is nine characters and SQUOZE packs six.  On the era SBRNAM was an
    RSUBR and failed that test.  era_compiler now assembles the vendored
    sbrnam.mud at the END of its load, where the assemble actually succeeds.

It COMPILES now, and it RUNS compiled.  (An earlier note here said it did
not, blaming the OP-oblist linkage for an unassigned SQUOZE.  That was the
measurement's fault, not the tree's: it re-read this DEFINE at TOP LEVEL,
where SQUOZE interns off the module's own path.  Compiled in situ -- the
FUNCTION the load leaves on IC -- it answers the same words interpreted and
compiled.  A stand-in has to be measured where it lives.)

WHAT IS STILL WRONG WITH IT is narrower and real: this squozes the MDL NAME,
and the era's symbol table is keyed by the ASSEMBLY LABEL.  Against the era
binary on six SUBRs, only NTH and PUT agree -- those are the two whose label
IS their name.  RETURN is MRETUR there and ASCII is GASCII, so the words
differ; TYPE? and + answer #FALSE outright, because `?' and `+' are not
radix-40 characters while %TYPEQ and PLUS are perfectly squozable.  108 SUBRs
have a label that differs from their name.

That is not cosmetic.  The compiler CHTYPEs this answer to MUDREF and emits
it as a fixup for the assembler to resolve against the interpreter's symbol
table, so a word spelling RETURN names a symbol that is not there.  pymdl
already keeps the table -- SUBR_LABELS in subrs/squoze.py, harvested from the
era's own MFUNCTION lines -- and both the pdp10 ATOSQ service and nlibdb's
ISUBRAD ask under the label first.  Only MDL could not, so this asks through
SUBR-LABEL, which exposes that same table and nothing else."

<DEFINE ATOSQ (X) #DECL (("VALUE") <OR <PRIMTYPE WORD> FALSE> (X) ANY)
	<COND (<TYPE? .X ATOM> <SQUOZE <SPNAME .X> 0 T>)
	      (<TYPE? .X STRING> <SQUOZE .X 0 T>)
	      (<AND <OR <TYPE? .X SUBR> <TYPE? .X FSUBR>>
		    <SET X <HACK-NAME .X>>>
	       <SQUOZE <SPNAME <SUBR-LABEL .X>> 0 T>)
	      (T <>)>>
