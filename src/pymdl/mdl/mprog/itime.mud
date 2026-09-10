;"ITIME -- the era package, with its one ASSEMBLY block written in MDL.

9006255's mprog2/itime.udl037 is MDL except for a single <TITLE ITIME> ...
<END> block, which supplies four names: ITIME, QTIME, IZONE and IDAY.
Everything below the banner is that file verbatim -- LTIME, ZONE, ZONELIST
and BTIME are the era's own MDL and are not touched.  The assembly block is
replaced in place, at the end, by MDL over <IDSKDATE>.

The representation is documented by 9006255/mudman/itime.doc (pdl 7/2/79):
a daytime is a FIX whose left half is a day number and whose right half is
a FRACTION of a day in units of 1/262144 -- 'the standard ... described in
the TOPS-20 Monitor Calls Manual, section 2.8.2'.  262144 is 2^18, so one
day is 262144 units and noon is </ 262144 2>.

The day number is NOT quite the TOPS-20 one.  The assembly built it by
anchoring 15020 (the MJD of 1 January 1900) and then counting whole
four-year quads of 1461 days, so it treats 1900 as a leap year and runs one
day ahead of MJD from March 1900 on.  That is reproduced here rather than
corrected, because the era's own LTIME -- kept verbatim above -- inverts
this arithmetic (it subtracts the same 15020 and divides by the same 1461),
and because IDAY's +2 is calibrated to it: the two errors cancel, and the
weekday comes out right.  Checked against real calendars, 1 January 1979
gives 1 (Monday) and 21 August 2026 gives 5 (Friday), which is the
convention itime.doc states and NOW relies on -- 0 = Sunday.
"

<PACKAGE "ITIME">

<ENTRY ITIME QTIME LTIME BTIME IDAY ZONE>

<SETG TIME-LIST ((0 0 0) (0 0 0) "EST")>
<GDECL (TIME-LIST) <LIST LIST LIST STRING>>

<DEFINE LTIME ("OPTIONAL" (FF <ITIME>) (LST ,TIME-LIST)
	       "AUX" F S D LY? Y M L (DATE <1 .LST>) (TIME <2 .LST>))
	#DECL ((F) FIX (VALUE LST) <LIST [2 LIST] STRING> (D S Y M L) FIX
	       (FF) <OR FIX UVECTOR> (LY?) <OR ATOM FALSE>
	       (DATE TIME) <LIST [3 FIX]>)
	<SET F <COND (<TYPE? .FF FIX> .FF) (ELSE <1 .FF>)>>
	<PUT .LST
	     3
	     <COND (<TYPE? .FF FIX> <ZONE <ZONE>>) (ELSE <ZONE <2 .FF>>)>>
	<SET S <CHTYPE <GETBITS <QTIME .F> <BITS 18>> FIX>>
	<PUT .TIME 1 </ .S 3600>>
	<SET S <MOD .S 3600>>
	<PUT .TIME 2 </ .S 60>>
	<PUT .TIME 3 <MOD .S 60>>
	<SET D <CHTYPE <GETBITS .F <BITS 18 18>> FIX>>
	<COND (<AND <G=? .D 0> <L=? .D 28>>
	       <PUT .DATE 1 0>
	       <PUT .DATE 2 0>
	       <PUT .DATE 3 .D>)
	      (<L? <SET D <- .D 15020>> 0>
	       <PUT .DATE 1 0>
	       <PUT .DATE 2 1>
	       <PUT .DATE 3 1>)
	      (ELSE
	       <SET Y <* 4 </ .D <+ 366 365 365 365>>>>
	       <SET D <MOD .D <+ 366 365 365 365>>>
	       <COND (<SET LY? <L? <SET D <- .D 366>> 0>> <SET D <+ .D 366>>)
		     (<AND <SET Y <+ .Y 1>> <L? <SET D <- .D 365>> 0>>
		      <SET D <+ .D 365>>)
		     (<AND <SET Y <+ .Y 1>> <L? <SET D <- .D 365>> 0>>
		      <SET D <+ .D 365>>)
		     (ELSE <SET Y <+ .Y 1>>)>
	       <PUT .DATE 1 .Y>
	       <SET M 1>
	       <MAPF <>
		     <FUNCTION (N) 
			     #DECL ((N) FIX)
			     <COND (<AND .LY? <==? .N 28>> <SET N 29>)>
			     <COND (<L? <- .D .N> 0>
				    <PUT .DATE 2 .M>
				    <PUT .DATE 3 <+ 1 .D>>
				    <MAPLEAVE>)
				   (ELSE <SET D <- .D .N>> <SET M <+ .M 1>>)>>
		     '![31 28 31 30 31 30 31 31 30 31 30 31!]>)>
	.LST>

\

<DEFINE ZONE ("OPTIONAL" Z "AUX" (ZL ,ZONELIST) ZS (IZ <IZONE>))
	#DECL ((Z) <OR FIX STRING> (ZL) VECTOR (IZ) FIX (ZS) <OR FALSE VECTOR>)
	<COND (<NOT <ASSIGNED? Z>> .IZ)
	      (<TYPE? .Z FIX>
	       <COND (<SET ZS <MEMQ .Z .ZL>> <1 <BACK .ZS>>)
		     (ELSE .IZ)>)
	      (<SET ZS <MEMBER .Z .ZL>> <2 .ZS>)
	      (ELSE <ZONE .IZ>)>>

<SETG ZONELIST
      '["EST" 5 "EDT" *1000005*
	"CST" 6 "CDT" *1000006*
	"MST" 7 "MDT" *1000007*
	"PST" 8 "PDT" *1000010*
	"YST" 9 "YDT" *1000011*
	"HST" 10 "HDT" *1000012*
	"BST" 11 "BDT" *1000013*
	"AST" 4 "ADT" *1000004*
	"NST" 3
	"GMT" 0]>

<GDECL (ZONELIST) <VECTOR [REST STRING FIX]>>

<DEFINE BTIME ("OPTIONAL" (Y 0) (M 1) (D 1) (HH 0) (MM 0) (SS 0))
	#DECL ((VALUE Y M D HH MM SS) FIX)
	<SET HH <* 2 <+ .SS <* .MM 60> <* .HH 3600>>>>
	<SET HH <PUTBITS .HH <BITS 5 18> .D>>
	<SET HH <PUTBITS .HH <BITS 4 23> .M>>
	<SET HH <PUTBITS .HH <BITS 7 27> .Y>>
	<ITIME <CHTYPE .HH FIX>>>

\

;"<TITLE ITIME> ... <END>, in MDL.

ITIME with no argument reads the clock; with an argument it converts a word
in ITS internal format, which is the direction BTIME above calls it in.  The
era's IITIME1 is the conversion, and its comments name each field:

	<LDB	A* [<(*330700*) C>]>	;\"YEAR MOD 100\"
	<IMULI	A* %<+ 366 365 365 365>>
	<IMULI	A* 365>		;\"DAYS PER YEAR (NORMALLY)\"
	<CAIE	B*>
	 <ADDI	D* 1>		;\"IF PAST THIS QUAD'S LEAP YEAR, ADD A DAY\"
	 <ADDI	D* 1>		;\"AFTER FEB 29 IN A LEAP YEAR\"
	<HRRZ	A* C>		;\"TIME SINCE MIDNIGHT IN 1/2 SECS.\"
	<LSH	A* -1>		;\"1/2 SECS? BAH!\"
	<MUL	A* [<(1)>]>	;\"[<(1)>] is 1 in the LEFT half: 2^18\"
	<DIVI	A* %<* 24 3600>>
	<CAIL	B* %<* 12 3600>>
	 <ADDI	A* 1>		;\"round the fraction half up\""

<DEFINE ITIME ("OPTIONAL" (C <IDSKDATE>))
	#DECL (("VALUE") FIX (C) <OR FIX <PRIMTYPE WORD>>)
	<PROG ((W <CHTYPE .C WORD>) YY MO DA SEC D F)
	      #DECL ((YY MO DA SEC D F) FIX)
	      <SET YY <CHTYPE <GETBITS .W <BITS 7 27>> FIX>>
	      <SET MO <CHTYPE <GETBITS .W <BITS 4 23>> FIX>>
	      <SET DA <CHTYPE <GETBITS .W <BITS 5 18>> FIX>>
	      <SET SEC </ <CHTYPE <GETBITS .W <BITS 18>> FIX> 2>>
	      <SET D <+ 15020
			<* </ .YY 4> <+ 366 365 365 365>>
			<* <MOD .YY 4> 365>>>
	      <COND (<N==? <MOD .YY 4> 0> <SET D <+ .D 1>>)>
	      <SET D <+ .D
			<NTH '![0 31 59 90 120 151 181 212 243 273 304 334!]
			      .MO>>>
	      <COND (<AND <==? <MOD .YY 4> 0> <G=? .MO 3>> <SET D <+ .D 1>>)>
	      <SET D <+ .D <- .DA 1>>>
	      <SET F </ <* .SEC 262144> 86400>>
	      <COND (<G=? <MOD <* .SEC 262144> 86400> 43200>
		     <SET F <+ .F 1>>)>
	      <CHTYPE <PUTBITS <CHTYPE .F WORD> <BITS 18 18> .D> FIX>>>

;"QTIME turns the fraction back into seconds since midnight, KEEPING the day
in the left half -- the era's <HLL B* (TP)> -- which is why LTIME reads it
with <GETBITS <QTIME .F> <BITS 18>>."

<DEFINE QTIME (TM)
	#DECL (("VALUE") FIX (TM) FIX)
	<PROG ((F <CHTYPE <GETBITS <CHTYPE .TM WORD> <BITS 18>> FIX>) S)
	      #DECL ((F S) FIX)
	      <SET S </ <* .F 86400> 262144>>
	      <COND (<G=? <MOD <* .F 86400> 262144> 131072> <SET S <+ .S 1>>)>
	      <CHTYPE <PUTBITS <CHTYPE .S WORD>
			       <BITS 18 18>
			       <CHTYPE <GETBITS <CHTYPE .TM WORD> <BITS 18 18>>
				       FIX>>
		      FIX>>>

;"IZONE is internal to the package (ZONE above calls it, and ZONELIST maps
its value to a name).  The era asked the monitor: <*RYEAR C*>, then 5, or
1,,5 when the daylight-saving bit was set.  pymdl's clock carries no zone."

<DEFINE IZONE () #DECL (("VALUE") FIX) 5>

;"IDAY: <HLRZ A* (TP)> ;\"GET DAY PART\" / <ADDI A* 2> ;\"JAN 1, 1900 WAS A
TUESDAY\" / <IDIVI A* 7>.  The comment is wrong -- 1 January 1900 was a
Monday -- but the 2 is right, because the day number is one ahead of MJD."

<DEFINE IDAY ("OPTIONAL" (TM <ITIME>))
	#DECL (("VALUE") FIX (TM) FIX)
	<MOD <+ <CHTYPE <GETBITS <CHTYPE .TM WORD> <BITS 18 18>> FIX> 2> 7>>

<ENDPACKAGE>
