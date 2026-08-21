;"WOFCH -- the word of a character.

The whole of 9006255/ncompi/wofch.fbin is two lines:

	<PCODE \"WOFCH\">
	<SETG WOFCH  %<RSUBR!- '[ %<PCODE!- \"WOFCH\" 0> WOFCH
				 #DECL (\"VALUE\" WORD CHARACTER)]>>

so there is no MDL source to find on any tape: the file IS a reference into
the pure-code database, and the code it points at is a handful of words.

What it does is legible from the DECL.  A CHARACTER cannot be CHTYPEd to a
WORD -- CHARACTER is its own PRIMTYPE -- so reaching a character's storage
word needs a SUBR, which is why this exists at all.  Going through ASCII
gets there in MDL, because a FIX and a WORD DO share a PRIMTYPE:

	<ASCII !\\A>  =>  65        <CHTYPE 65 WORD>  =>  *101*

The other name in this PCODE block is POPWR2, at offset 39; its MDL source
survives inside cargen.mud and is imported separately."

<DEFINE WOFCH (C)
	#DECL (("VALUE") WORD (C) CHARACTER)
	<CHTYPE <ASCII .C> WORD>>
