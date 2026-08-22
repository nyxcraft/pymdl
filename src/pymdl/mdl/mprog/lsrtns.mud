;"LSRTNS -- the MIT LSR name/address routines.

Zork asks for these.  Every version's defs opens

	<COND (<NOT <OR <LOOKUP \"COMPILE\" <ROOT>>
			<LOOKUP \"GROUP-GLUE\" <GET INITIAL OBLIST>>>>
	       <USE \"LSRTNS\">)>

and rooms.395's ITS-GET-NAME uses it to find out who is playing:

	<DEFINE ITS-GET-NAME (UNAME \"AUX\" (NM <LSR-ENTRY .UNAME>) ...)
		<COND (.NM
		       <SETG AFFILIATION <STRING <LSR-EXTRACT .NM ,$GRP>>>
		       <SET NM <STRING <LSR-EXTRACT .NM ,$NAME>>>
		       ...

LSR was MIT's personnel database -- the file that knew each user's name,
nickname, group, project, supervisor, home address and so on.  This package
read it.

WHY THIS IS A STAND-IN.  21 revisions of LSRTNS survive across the archive and
not one of them is this vintage: every full-sized revision is 170-180 assembly
markers (it walks a packed database file with byte pointers), and, more to the
point, they are all the OTHER generation of the schema -- they name their
fields $DNAME $HNAME $NNAME $WADDR $WPHON $HADDR ..., where Zork wants $NAME
and $GRP.  The generation Zork was written against survives in exactly one
place: the library's own data file, which records for every package its
ENTRYs, its MANIFEST GVALs and its RSUBR DECLs (ch4.1.6).  So the contract
below -- every field's index, and every entry's DECL -- is transcribed from
libmud/libmud.dat, not guessed.

WHAT IT ANSWERS.  There is no LSR database here and there never will be: it
was one file on one machine at MIT, holding real people's addresses and
telephone numbers.  So LSR-INIT truthfully reports that it cannot open the
database, and every lookup truthfully reports that it found nobody.  That is
not a degraded mode -- it is the answer the era gave for any user not in the
file, which is why every one of these entries is DECLed <OR FALSE ...>.  Zork
handles it: <LSR-ENTRY .UNAME> comes back FALSE, ITS-GET-NAME's COND falls
through, and the game gets on without knowing your supervisor's name.

Making it real would need the LSR file itself and its record format, which no
tape in the archive preserves."

<PACKAGE "LSRTNS">

<ENTRY $MACH $ALTR $NETA $REM $BRTH $REL $GRP $AUTH $DIR $PROJ $SUPR $HOMT
       $HOMA $MITT $MITA $SSN $NICK $NAME $UNAM
       LSR-EXTRACT LSR-ENTRY LAST-NAME FIELD LSR-INIT LSR-FLUSH>

;"The field indices, from the data file's record.  A record's fields in order:
user name, name, nickname, social security number, MIT address and telephone,
home address and telephone, supervisor, project, directory, authorizer, group,
relation, birthday, remark, net address, alternate, machine."

<SETG $UNAM 0>
<SETG $NAME 1>
<SETG $NICK 2>
<SETG $SSN 3>
<SETG $MITA 4>
<SETG $MITT 5>
<SETG $HOMA 6>
<SETG $HOMT 7>
<SETG $SUPR 8>
<SETG $PROJ 9>
<SETG $DIR 10>
<SETG $AUTH 11>
<SETG $GRP 12>
<SETG $REL 13>
<SETG $BRTH 14>
<SETG $REM 15>
<SETG $NETA 16>
<SETG $ALTR 17>
<SETG $MACH 18>

<MANIFEST $UNAM $NAME $NICK $SSN $MITA $MITT $HOMA $HOMT $SUPR $PROJ $DIR
	  $AUTH $GRP $REL $BRTH $REM $NETA $ALTR $MACH>

;"LSR-INIT opened the database and returned its CHANNEL; there is none to
open, so it returns FALSE -- the value its own DECL provides for."

<DEFINE LSR-INIT () #DECL (("VALUE") <OR CHANNEL FALSE>) <>>

<DEFINE LSR-FLUSH () #DECL (("VALUE") ATOM) T>

;"LSR-ENTRY: a user name (or a WORD -- the SIXBIT form) to that user's whole
record.  Nobody is in the file."

<DEFINE LSR-ENTRY (U "OPTIONAL" (OB <>))
	#DECL (("VALUE") <OR FALSE STRING>
	       (U) <OR STRING <PRIMTYPE WORD>> (OB) <OR ATOM FALSE>)
	<>>

;"FIELD: one field of one user's record, by index."

<DEFINE FIELD (U N "OPTIONAL" (OB <>))
	#DECL (("VALUE") <OR FALSE STRING>
	       (U) <OR STRING <PRIMTYPE WORD>> (N) FIX (OB) <OR ATOM FALSE>)
	<>>

;"LSR-EXTRACT: one field of a record already fetched.  Reachable only with an
entry in hand, and LSR-ENTRY never returns one."

<DEFINE LSR-EXTRACT (E N)
	#DECL (("VALUE") <OR FALSE STRING> (E) <OR FALSE STRING> (N) FIX)
	<>>

;"LAST-NAME: every record whose surname matches, as a VECTOR."

<DEFINE LAST-NAME (S "OPTIONAL" (OB <>))
	#DECL (("VALUE") <OR FALSE <VECTOR [REST STRING]>>
	       (S) STRING (OB) <OR ATOM FALSE>)
	<>>

<ENDPACKAGE>
