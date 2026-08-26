
<MOBLIST FLAG 17>

<SETG NULL-DESC "">

<SETG NULL-EXIT <CHTYPE [] EXIT>>


<DEFINE CEXIT (FLID RMID "OPTIONAL" (STR <>) (FLAG <>))
	#DECL ((STR) <OR FALSE STRING> (FLID RMID) <OR ATOM STRING>
	       (ATM) <OR ATOM FALSE> (FLAG) <OR ATOM FALSE>)
	<COND (<TYPE? .FLID ATOM> <SET FLID <SPNAME .FLID>>)>
	<SET ATM <OR <LOOKUP .FLID <GET FLAG OBLIST>>
		     <INSERT .FLID <GET FLAG OBLIST>>>>
	<SETG .ATM .FLAG>
	<CHTYPE <VECTOR .ATM <FIND-ROOM .RMID> .STR> CEXIT>>

<DEFINE EXIT ("TUPLE" PAIRS "AUX" (WOBL ,WORDS)
	      (FROB <IVECTOR <LENGTH .PAIRS>>))
	#DECL ((PAIRS) <TUPLE [REST STRING <OR NEXIT CEXIT STRING ATOM>]>
	       (DIR) <LIST [REST ATOM]> (FROB) VECTOR)
	<REPEAT (ATM RM (F .FROB))
	  #DECL ((ATM) <OR ATOM FALSE> (RM) <OR ROOM FALSE> (F) VECTOR)
	  <COND (<OR
		  <AND <SET ATM <LOOKUP <1 .PAIRS> .WOBL>>
		       <GASSIGNED? .ATM>
		       <TYPE? ,.ATM DIRECTION>>>
		 <PUT .F 1 .ATM>
		 <COND (<TYPE? <2 .PAIRS> STRING>
			<PUT .F 2 <FIND-ROOM <2 .PAIRS>>>)
		       (<PUT .F 2 <2 .PAIRS>>)>
		 <SET F <REST .F 2>>)
		(T
		 <PUT .PAIRS 1 <ERROR ILLEGAL-DIRECTION <1 .PAIRS>>>)>
	  <COND (<EMPTY? <SET PAIRS <REST .PAIRS 2>>>
		 <RETURN>)>>
	<CHTYPE .FROB EXIT>>

<DEFINE ROOM (ID D1 D2 LIT? EX "OPTIONAL" (OBJS ()) (APP <>) (VAL 0))
	#DECL ((ID) <OR STRING ATOM> (D1 D2) STRING (LIT?) <OR ATOM FORM FALSE>
	       (EX) EXIT (APP) <OR FORM FALSE ATOM> (VAL) FIX)
        <SETG SCORE-MAX <+ ,SCORE-MAX .VAL>>
	<PUT
	 <PUT
	  <PUT
	   <PUT
	    <PUT
	     <PUT
	      <PUT <FIND-ROOM .ID>
		   ,RLIGHT?
		   <COND (<TYPE? .LIT? FORM> <>)
			 (T .LIT?)>>
	      ,RVAL .VAL>
	     ,ROBJS .OBJS>
	    ,RDESC1 .D1>
	   ,RDESC2 .D2>
	  ,REXITS .EX>
	 ,RACTION
	 <COND (<TYPE? .APP FALSE FORM> <>)
	       (T <COND (<GASSIGNED? .APP> ,.APP)
			(T ,TERPRI)>)>>>

;"June gives SOBJECT a THREE-entry dispatch table (@1(1), arities 1..3) -- 1 required and
  two optional, each defaulting to "" -- and passes FIX 0 for FLAGS with
  no <+ ...> anywhere.  July's is 33 words and EXACT with a TUPLE it
  sums; June's is 56 and does not.  SOBJECT's APP is the constant atom
  OBJECT-ZORK (refvec[143]), not <>."
<DEFINE SOBJECT (ID "OPTIONAL" (D1 "") (D2 ""))
	#DECL ((ID D1 D2) STRING)
	;"ODESCO -- the untouched-description slot -- is D1, not "".  The
	  behavioural suite caught it: build with one description and the
	  image answers do="a first description" where our copy answered
	  do=""."
	<OBJECT .ID .D1 .D2 .D1 OBJECT-ZORK () <> 0>>

;"June gives AOBJECT a THREE-entry dispatch table (@2(1), arities 2..4) -- 2 required and
  two optional, each defaulting to "" -- and passes FIX 0 for FLAGS with
  no <+ ...> anywhere.  July's is 33 words and EXACT with a TUPLE it
  sums; June's is 56 and does not.  SOBJECT's APP is the constant atom
  OBJECT-ZORK (refvec[143]), not <>."
<DEFINE AOBJECT (ID APP "OPTIONAL" (D1 "") (D2 ""))
	#DECL ((ID D1 D2) STRING (APP) ATOM)
	<OBJECT .ID .D1 .D2 .D1 .APP () <> 0>>

;"14 Jun 1977: read out of the image's own OBJECT routine (153 words at
  offset 5658): three optionals (LIGHT? S1 S2, all FIX 0 defaults), ten
  PUTs in exactly July's nesting minus OCAPAC/OSIZE, and NO RAND
  argument -- readable texts were set by separate PUTs in FOO.  The
  image PUTs via generic CIPUT: FIND-OBJ sits later in the era group,
  so its DECL was invisible when this compiled -- the incremental world
  again."
<DEFINE OBJECT-ZORK ()
	<COND (<MEMQ <2 ,PRSVEC> <ROBJS ,HERE>>)
	      (<TELL "There is none for the taking.">)>>

<DEFINE OBJECT (ID DESC1 DESC2 DESCO APP CONTS CAN FLAGS
		"OPTIONAL" (LIGHT? 0) (S1 0) (S2 0))
	#DECL ((ID) <OR ATOM STRING> (DESC1 DESC2) STRING (APP) <OR FALSE FORM ATOM>
	       (CONTS) <LIST [REST OBJECT]> (CAN) <OR FALSE OBJECT>
	       (FLAGS) <PRIMTYPE WORD>
	       (LIGHT? S1 S2) FIX (DESCO) <OR STRING FALSE>)
	<SETG SCORE-MAX <+ ,SCORE-MAX .S1 .S2>>
	<PUT
	 <PUT
	  <PUT
	   <PUT
	    <PUT
	     <PUT
	      <PUT
	       <PUT
	        <PUT
		 <PUT <FIND-OBJ .ID>
		      ,ODESC1
		      .DESC1>
		 ,ODESCO
		 .DESCO>
		,OLIGHT?
		.LIGHT?>
	       ,OFLAGS
	       .FLAGS>
	      ,OFVAL
	      .S1>
	     ,OTVAL
	     .S2>
	    ,OCAN
	    .CAN>
	   ,OCONTENTS
	   .CONTS>
	  ,ODESC2
	  .DESC2>
	 ,OACTION
	 <COND (<TYPE? .APP FALSE FORM> <>)
	       (<GASSIGNED? .APP> ,.APP)
	       (T ,TERPRI)>>>

;"OBJECT-ZORK -- 35 words, in the image of BOTH June builds and in the glued
  group's MAZER block (foo.gbin, offset 5188), where July's mazer has OBJECT.
  July drops it: the atom is not on any oblist in the 1 July image.  NO routine
  calls it -- like the constructors, it is reached from the dungeon.  Read off
  the image: two RGLOC'd globals, slot 2 of one and slot 7 of the other, MEMQ'd;
  the MEMQ's FAILURE path is the one that pushes a string pair and calls, the
  success path falls straight to the return."
<DEFINE FIND-ROOM (ID "AUX" ATM ROOM)
	#DECL ((ID) <OR ATOM STRING>
	       (ROOM) ROOM (ATM) <OR ATOM FALSE>)
	<COND (<TYPE? .ID ATOM> <SET ID <SPNAME .ID>>)>
	<COND (<AND <SET ATM <LOOKUP .ID ,ROOM-OBL>>
		    <GASSIGNED? .ATM>>
		    ,.ATM)
	      (<OR .ATM
		   <SET ATM <INSERT .ID ,ROOM-OBL>>>
	       <SETG .ATM
		     <SET ROOM
			  <CHTYPE <VECTOR .ATM ,NULL-DESC ,NULL-DESC
					  <> <> ,NULL-EXIT () <> 0 0>
				 ROOM>>>
	       <SETG ROOMS (.ROOM !,ROOMS)>
	       .ROOM)>>

<DEFINE FIND-OBJ (ID "AUX" OBJ ATM)
	#DECL ((ID) <OR ATOM STRING> (OBJ) OBJECT (ATM) <OR ATOM FALSE>)
	<COND (<TYPE? .ID ATOM> <SET ID <SPNAME .ID>>)>
	<COND (<AND <SET ATM <LOOKUP .ID ,OBJECT-OBL>>
		    <GASSIGNED? .ATM>>
	       ,.ATM)
	      (<OR .ATM
		   <SET ATM <INSERT .ID ,OBJECT-OBL>>>
	       <SETG .ATM
		     <SET OBJ
			  <CHTYPE [.ATM ,NULL-DESC ,NULL-DESC <>
				   <> () <> 0 <> 0 0 0 <>]
				  OBJECT>>>
	       <SETG OBJECTS (.OBJ !,OBJECTS)>
	       .OBJ)>>

<DEFINE ROOM-PRINT (ROOM)
  #DECL ((ROOM) ROOM)
  <PRINC "#ROOM [">
  <PRINC <RID .ROOM>>
  <PRINC " ">
  <PRIN1 <RDESC2 .ROOM>>
  <COND (<EMPTY? <REXITS .ROOM>>)
	(<PRINC " ">
	 <REPEAT ((EX <REXITS .ROOM>))
	   <PRINC <1 .EX>>
	   <COND (<EMPTY? <SET EX <REST .EX 2>>>
		  <RETURN>)
		 (<PRINC " ">)>>)>
  <COND (<EMPTY? <ROBJS .ROOM>>)
	(<PRINC " ">
	 <MAPF <>
	   <FUNCTION (X)
	     <PRINC <OID .X>>
	     <PRINC " ">>
	   <ROBJS .ROOM>>)>
  <PRINC "]">>

<PRINTTYPE ROOM ,ROOM-PRINT>

<DEFINE OBJ-PRINT (OBJ)
  #DECL ((OBJ) OBJECT)
  <PRINC "#OBJECT [">
  <PRINC <OID .OBJ>>
  <PRINC " ">
  <PRINC <ODESC2 .OBJ>>
  <COND (<NOT <EMPTY? <OCONTENTS .OBJ>>>
	 <PRINC " ">
	 <MAPF <>
	   <FUNCTION (X)
	     <PRINC <OID .X>>
	     <PRINC " ">>
	   <OCONTENTS .OBJ>>)
	(<OCAN .OBJ>
	 <PRINC " in ">
	 <PRINC <OID <OCAN .OBJ>>>)>
  <PRINC "]">>

<PRINTTYPE OBJECT ,OBJ-PRINT>

<DEFINE VERB-PRINT (VERB)
  #DECL ((VERB) VERB)
  <PRINC "#VERB [">
  <PRIN1 <VNAME .VERB>>
  <PRINC !\ >
  <COND (<TYPE? <VFCN .VERB> RSUBR RSUBR-ENTRY>
	 <PRIN1 <2 <VFCN .VERB>>>)
	(<VFCN .VERB>
	 <PRINC "#FUNCTION (&)">)
	(<PRINC "<>">)>
  <PRINC !\ >
  <COND (<VACTION? .VERB> <PRIN1 T>)
	(<PRINC "<>">)>
  <PRINC !\]>>
  
<PRINTTYPE VERB ,VERB-PRINT>

<DEFINE HACK-PRINT (HACK)
  #DECL ((HACK) HACK)
  <PRINC "#HACK [">
  <PRIN1 <HROOM .HACK>>
  <PRINC " #OBJECT [&] ">
  <PRIN1 <HOBJS .HACK>>
  <PRINC !\ >
  <COND (<HACTION .HACK>
	 <COND (<TYPE? <HACTION .HACK> RSUBR RSUBR-ENTRY>
		<PRIN1 <2 <HACTION .HACK>>>)
	       (<PRINC "#FUNCTION (&)">)>)
	(<PRINC "<>">)>
  <PRINC !\ >
  <PRIN1 <HFLAG .HACK>>
  <PRINC !\]>>

<PRINTTYPE HACK ,HACK-PRINT>

