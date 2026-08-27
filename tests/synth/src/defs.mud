;"SPELUNK definitions -- the synthetic test world's structure layer.

  Written FOR this suite (2026-08-28): no era provenance, no manifest.  The
  shapes deliberately mirror what the 1977 game sources exercised of the
  engine -- NEWTYPEs over vectors, slot accessors with DECLs, DEFMAC macros,
  GDECL, associations as vocabulary -- so removing the game corpus did not
  remove the coverage.  DECL-CHECK stays ON for these, which is STRICTER than
  the era game got (it loaded with checking off, being its own inconsistency)."

<GDECL (SCORE MOVES) FIX (HERE) ATOM (LIT) <OR ATOM FALSE>>

<NEWTYPE ROOM VECTOR>
<NEWTYPE OBJECT VECTOR>

;"slots: ROOM = [name desc exits objects]  OBJECT = [name desc home flags]"

<DEFINE MAKE-ROOM (NAME DESC "TUPLE" EXITS)
	#DECL ((NAME) ATOM (DESC) STRING (EXITS) TUPLE)
	<SETG .NAME <CHTYPE <VECTOR .NAME .DESC <LIST !.EXITS> <LIST>> ROOM>>
	<PUTPROP .NAME ROOM T>
	.NAME>

<DEFINE MAKE-OBJECT (NAME DESC HOME "TUPLE" FLAGS)
	#DECL ((NAME HOME) ATOM (DESC) STRING (FLAGS) TUPLE)
	<SETG .NAME <CHTYPE <VECTOR .NAME .DESC .HOME <LIST !.FLAGS>> OBJECT>>
	<PUTPROP .NAME OBJ T>
	<AND <GASSIGNED? .HOME>
	     <PUT <GVAL .HOME> 4 <PREPEND <GVAL .NAME> <4 <GVAL .HOME>>>>>
	.NAME>

<DEFMAC RNAME ('R) <FORM 1 .R>>
<DEFMAC RDESC ('R) <FORM 2 .R>>
<DEFMAC REXITS ('R) <FORM 3 .R>>
<DEFMAC ROBJS ('R) <FORM 4 .R>>
<DEFMAC ONAME ('O) <FORM 1 .O>>
<DEFMAC ODESC ('O) <FORM 2 .O>>
<DEFMAC OHOME ('O) <FORM 3 .O>>
<DEFMAC OFLAGS ('O) <FORM 4 .O>>

<DEFINE PREPEND (X L) #DECL ((L) LIST) (.X !.L)>

<DEFINE OBJ-HERE? (NAME)
	#DECL ((NAME) ATOM)
	<COND (<NOT <GASSIGNED? .NAME>> <>)
	      (T <SET O <GVAL .NAME>>
		 <OR <==? <OHOME .O> ,HERE>
		     <==? <OHOME .O> WINNER>>)>>

<DEFINE FLAG? (O F)
	#DECL ((O) OBJECT (F) ATOM)
	<MEMQ .F <OFLAGS .O>>>

<DEFINE VOCAB (W KIND V)
	#DECL ((W V) ATOM (KIND) ATOM)
	<PUTPROP .W .KIND .V>
	.W>
