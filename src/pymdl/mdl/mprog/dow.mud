;"DOW -- day of the week.

Assembly on both sides of the house, so this is a stand-in; but the two era
versions between them fix the answer exactly, so nothing here is a guess.

ITS (9006255/mprog/dow.undr02) reads a 3-bit field out of the long-print-date
word:

	<INTERNAL-ENTRY IDOW 0>
		<SUBM	M* (P)>
		<*RLPDT>
		<LDB	B* [<(*320300*) A>]>
		<MOVSI	A* <TYPE-CODE FIX>>

which says the width but not the origin.  Tenex (9006255/libtnx/dow.xdl001)
says the origin, because it has to correct it:

	<INTERNAL-ENTRY IDOW 0>
		<SUBM	M* (P)>
		<MOVNI	B* 1>
		<SETZ	D*>
		<ODCNV>
		<HRRZ	B* C>
		<ADDI	B* 1>
		<CAIN	B* 7>
		 <SETZ	B*>

ODCNV hands back TOPS-20's day of week, 0 = Monday; the +1 and the 7 -> 0
turn that into 0 = Sunday .. 6 = Saturday.  That is ITIME's IDAY convention
(itime.doc: \"0 = Sunday, 1 = Monday\"), so DOW is IDAY, and asking ITIME for
it is the same move both era versions made -- go to the system rather than
recompute the calendar."

<RPACKAGE "DOW">

<ENTRY DOW>

<USE "ITIME">

<DEFINE DOW () #DECL (("VALUE") FIX) <IDAY>>

<ENDPACKAGE>
