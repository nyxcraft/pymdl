;"WOFCH -- the word of a character.

The whole of 9006255/ncompi/wofch.fbin is two lines:

	<PCODE \"WOFCH\">
	<SETG WOFCH  %<RSUBR!- '[ %<PCODE!- \"WOFCH\" 0> WOFCH
				 #DECL (\"VALUE\" WORD CHARACTER)]>>

so there is no MDL source to find on any tape: the file IS a reference into
the pure-code database, and the code it points at is a handful of words.
The other name in that same block is POPWR2, at offset 39 -- which is why
the two were always listed together.  This file is a stand-in for the block's
first entry, for the source-only configuration; every other configuration
FLOADs the fbin and runs the era's own machine code.

WHAT IT DOES.  Not what the DECL alone suggests.  An earlier reading here
took CHARACTER -> WORD to mean `the character's storage word' and rendered
it <CHTYPE <ASCII .C> WORD>, reasoning that a CHARACTER cannot be CHTYPEd
to a WORD (CHARACTER is its own PRIMTYPE) but a FIX can.  That is wrong.
The era code REPLICATES the character across all five 7-bit bytes of the
word, leaving bit 35 clear -- the name means the word OF that character,
not the word holding it:

	<WOFCH !\\A>  =>  #WORD *406030140602*    five 0101s, not one
	<WOFCH !\\ >  =>  #WORD *201004020100*
	<WOFCH <ASCII 127>>  =>  #WORD *777777777776*

which is the standard PDP-10 idiom for comparing or filling five string
bytes at a time.

VERIFIED against the original, over all 128 characters, with 0 mismatches:
the era pure code is present here (9006255/mudsav/sav.file supplies the
block, staged by tools/era_compiler.py) and runs on the emulator, so the
two can be and were diffed directly.  The reading above is measurement,
not argument from the DECL.  The sibling POPWR2 is the cross-check that
the block really is the era's: its pure code agrees with MIM's independent
MDL source (muddle mim/development/mim/mimc/cargen.mud, imported verbatim
as popwr2.mud) on 29 of 30 inputs.  The 30th is X=0, and it is understood
rather than outstanding -- same algorithm, MIM adding a guard for the one
value the shared power-of-two test admits; popwr2.mud carries the reading
and the disassembly it rests on.

LSH and ORB are what render this in MDL; both answer a WORD already, so
the outer CHTYPE only makes the DECL self-evident."

<DEFINE WOFCH (C)
	#DECL (("VALUE") WORD (C) CHARACTER)
	<CHTYPE <ORB <LSH <ASCII .C> 29>
		     <LSH <ASCII .C> 22>
		     <LSH <ASCII .C> 15>
		     <LSH <ASCII .C> 8>
		     <LSH <ASCII .C> 1>>
		WORD>>
