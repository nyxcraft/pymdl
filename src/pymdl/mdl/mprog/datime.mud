;"DATIME -- date and time, for pymdl.

The era DATIME is ASSEMBLY on every tape that carries it.  9006255's
datime.udl006 is itstar-evacuated (and its leading '<' fools a content
sniff, which is why it looks like text); decoded it opens

	<RPACKAGE \"DATIME\">
	<ENTRY DATE RTIME RTIME:SEC GETTIMEZONE FIX-DATE>
	<TITLE DATE>
		<DECLARE (\"VALUE\" <LIST FIX FIX FIX> \"OPTIONAL\" <LIST FIX FIX FIX>)>
		<JUMPL	AB* RDARG>
		<PUSHJ	P* IDATE>

being a wrapper on the clock system call.  So this is a STAND-IN, not a
source substitution -- but the decoded original supplies both halves that
have to be right: the package's own shape (RPACKAGE, and all five entries
advertised) and each entry's DECL, transcribed here.

Everything comes out of <IDSKDATE>, whose ITS word pymdl encodes with the
era's own field layout -- the layout ITIME's BTIME writes:

	bits 7@27  year - 1900        bits 4@23  month
	bits 5@18  day of month       bits 18@0  half-seconds since midnight

The compiler uses only DATE and RTIME, and only to print \"Job done in:\"."

<RPACKAGE "DATIME">

<ENTRY DATE RTIME RTIME:SEC GETTIMEZONE FIX-DATE>

<DEFINE DATE ("OPTIONAL" (D <>))
	#DECL (("VALUE") <LIST FIX FIX FIX>)
	<COND (<AND .D <TYPE? .D LIST>> .D)
	      (T <PROG ((W <CHTYPE <IDSKDATE> WORD>))
			(<+ 1900 <CHTYPE <GETBITS .W <BITS 7 27>> FIX>>
			 <CHTYPE <GETBITS .W <BITS 4 23>> FIX>
			 <CHTYPE <GETBITS .W <BITS 5 18>> FIX>)>)>>

<DEFINE RTIME ("OPTIONAL" (D <>))
	#DECL (("VALUE") <LIST FIX FIX FIX>)
	<COND (<AND .D <TYPE? .D LIST>> .D)
	      (T <PROG ((S <RTIME:SEC>))
			#DECL ((S) FIX)
			(</ .S 3600> </ <MOD .S 3600> 60> <MOD .S 60>)>)>>

<DEFINE RTIME:SEC ()
	#DECL (("VALUE") FIX)
	</ <CHTYPE <GETBITS <CHTYPE <IDSKDATE> WORD> <BITS 18>> FIX> 2>>

;"The era read the zone from the monitor (ITIME's IZONE does <*RYEAR C*> and
returns 5, or 1,,5 when the daylight-saving bit is set).  pymdl's clock
carries no zone, so both packages name the era default."

<DEFINE GETTIMEZONE () #DECL (("VALUE") STRING) "EST">

<DEFINE FIX-DATE () #DECL (("VALUE") FIX) <CHTYPE <IDSKDATE> FIX>>

<ENDPACKAGE>
