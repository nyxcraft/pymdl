;"NOW -- 9006255/mprog/now.ujfh09, verbatim.  Pure MDL: no stand-in needed,
only a decode (the file is itstar-evacuated on the tape).  It reads the
weekday with <+ <IDAY> 1> and indexes a vector whose first element is
\"Sunday\", which is what fixes IDAY's convention.

Its year is the era's own: the string is built as \"19\" then <UNPARSE <1 .DAT>>,
and <1 .DAT> is the ITS word's 7-bit year-minus-1900 field, so 1979 printed
\"1979\" and 2026 prints \"19126\".  That is this file working, not failing --
kept because it IS the era source."

<PACKAGE "NOW">

<ENTRY NOW>

<USE "ITIME">

<DEFINE NOW ("AUX" (L <LTIME>) (DAT <1 .L>) (TIME <2 .L>) (DAY <+ <IDAY> 1>))
	#DECL ((L) <LIST LIST LIST> (DAT TIME) <LIST FIX FIX FIX>
	       (DAY) FIX (VALUE) STRING)
	<STRING <NTH '["Sunday"
		       "Monday"
		       "Tuesday"
		       "Wednesday"
		       "Thursday"
		       "Friday"
		       "Saturday"]
		     .DAY>
		", "
		<UNPARSE <3 .DAT>>
		" "
		<NTH '["Jan"
		       "Feb"
		       "Mar"
		       "Apr"
		       "May"
		       "Jun"
		       "Jul"
		       "Aug"
		       "Sep"
		       "Oct"
		       "Nov"
		       "Dec"]
		     <2 .DAT>>
		" "
		"19"
		<UNPARSE <1 .DAT>>
		" "
		<COND (<L? <1 .TIME> 10> "0") (ELSE "")>
		<UNPARSE <1 .TIME>>
		":"
		<COND (<L? <2 .TIME> 10> "0") (ELSE "")>
		<UNPARSE <2 .TIME>>
		" "
		<3 .L>>>

<ENDPACKAGE>
