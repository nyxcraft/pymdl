;"UPPERCASE, kept OUT of the compiled units DELIBERATELY -- see CHANGES.md.

  The text below is the era's own, verbatim from MARC;ROOMS 154 and
  byte-identical in 155 and 245.  It belongs in rooms.mud and the era
  compiled it there.  We cannot: NNPCOM 54SAVE, the only compiler that
  survives this file, miscompiles an \"AUX\" initialiser inside a FUNCTION
  passed to MAPR -- the variable binds to an internal compiler object
  instead of the value, so .C is never a FIX, the range guard never fires,
  no PUT runs, and UPPERCASE returns its argument unchanged.  LEX upcases
  every word it splits, so that makes the whole game upper-case only.

  Loaded from here the routine is INTERPRETED and correct, and every
  compiled unit keeps the era's text unaltered.  The cost is in the built
  world, not the source: LEX reaches it through the reference vector
  (LUUO2) where the image has an in-group PUSHJ, and it is a FUNCTION where
  the image has an RSUBR-ENTRY.

  Delete this file and put the routine back in rooms.mud the day a compiler
  that handles the idiom exists."

<DEFINE UPPERCASE (STR) 
	<MAPR <>
	      <FUNCTION (S "AUX" (C <ASCII <1 .S>>)) 
		      <COND (<AND <G? .C 96> <L=? .C 122>>
			     <PUT .S 1 <ASCII <- .C 32>>>)>>
	      .STR>
	.STR>
