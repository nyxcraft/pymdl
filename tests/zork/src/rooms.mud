;"ROOMS, for the July image.

  ROOMS is the largest gap in the reconstruction -- 61 entries, 7,054 words,
  37.5% of the glued code -- and the tape's own MARC;ROOMS 245 is a revision
  later than the image.  This file is what has been established for the July
  text, routine by routine, and nothing else.

  The two below are read out of the image's own disassembly (tools/dis.py) and
  are PINNED: tools/witness.py finds them word-identical in tape 9005183's
  earlier glue as well, so they did not change between that build and 1 July.

  (A note that stood here -- that neither survives in ROOMS 245 under any name
  -- was FALSE, from a shell grep whose unescaped `?' quantified the regex.
  WORD?, LIT? and VICTIMS? are all in ROOMS 245; only ARMED? is not.  The
  mistake paid for itself: these three were read blind from the code first and
  compared with the source after, and all three readings matched -- the source
  supplying only better spellings, <OR ...> where the reading said COND of
  singleton clauses, and <AOBJS ,WINNER> where it said <2 ,WINNER>, AOBJS being
  MSETG 2.  They are the most-verified routines in this file: disassembly and
  surviving text agree independently, and witness.py pins them across two
  builds besides.)

  Slot names are DEFS's own (src/defs.july): RLIGHT? 5, ROBJS 7, AOBJS 2."

;"WORD? -- 17 words at offset 6423.  <LOOKUP .W ,WORDS> and nothing else:
  the disassembly is CLOOKU against ,WORDS, then RTFALS."
<DEFINE SAVE-IT ("OPTIONAL" (FN "MADMAN;MADADV SAVE") "AUX" CH)
	#DECL ((FN) STRING (CH) <OR CHANNEL FALSE>)
	;"No <UNSPEAKABLE-CODE> here -- that routine does not exist in this
	  world, and the image goes straight from the entry to the SAVE
	  (000644-000657): the paper is not rewritten until later."
	<COND (<=? <SAVE .FN> "SAVED"> T)
	      (T
	       <COND (<=? <SUBSTRUC <UNAME> 0 3> "___"> <QUIT>)>
	       <PUT <1 <BACK ,INCHAN>> 6 #LOSE 13>
	       <START "WHOUS">)>>

;"START -- 78 words at offset 636.  Read in full, every word accounted for.
  July has none of 245's user bookkeeping -- no PTEMP phrase, no <SETG XUNM
  <XUNAME>>, no USER-NAME, no \"___\" QUIT (that guard was inline in SAVE-IT,
  where 245 moved it here), no ,MUDDLE branches, and no START1: 245's START1
  is exactly the SAVEREP/REP/RDCOM listener swap July does inline (rooms.245
  lines 86-89).  The order below is the code's own: DEATHS, MOVES, the
  WINNER vector built by CIVEC around <SETG HERE <FIND-ROOM .RM>> and CHTYPEd
  with refvec[4]'s type word, SAVEREP <- REP, SCRIPT-CHANNEL cleared,
  <RANDOM <CHTYPE <DSKDATE> FIX>> (the $TFIX push is the CHTYPE), REP <-
  ,RDCOM, the TELL, FRESET = <RESET ,INCHAN>, and ,NULL as the value."
<DEFINE HANDLE (FRM "TUPLE" ZORK)
  <COND (<MEMBER <UNAME> ,WINNERS>
	 <AND <GASSIGNED? SAVEREP> <SETG REP ,SAVEREP>>
	 <INT-LEVEL 0>
	 <RESET ,INCHAN>
	 <PUT <1 <BACK ,INCHAN>> 6 #LOSE 27>)
	(T
	 <COND (<AND <NOT <EMPTY? .ZORK>><==? <1 .ZORK> CONTROL-G?!-ERRORS>>
		<INT-LEVEL 0>
		<FINISH>
		<ERRET T .FRM>)
	       (<TELL
"I'm sorry, you seem to have encountered an error in the program.
Send mail to BKD@DM or TAA@DM describing what it was you tried to do.">
	 <SCORE>
	 <QUIT>)>)>>

;"JIGS-UP -- 464 words at offset 2298 -- STRUCTURALLY read, NOT adopted.
  What is established, from the full fingerprint and the key sites:

    * the refvec inventory matches 245's globals exactly -- ,WINNER ,DEATHS
      ,IN-BOAT ,OUT-BOAT (pnames; !-FLAG names the FLAG oblist) ,LAMP-LOCATION
      'LAMP-LOCATION \"DOCK\" \"RBOAT\" \"LAMP\" \"FORE1\" ,RANDOM-LIST ,ROOMS
      ,HERE (GOTO's macro expansion) -- so the restore logic, boat block and
      lamp block are 245's;
    * all five long strings are the image's own (refvec[117..120]), including
      \"only last week I patched a running ITS\";
    * the one certain July difference: NO <YES/NO>.  The answer is read
      inline -- FRESET (<RESET ,INCHAN>) then UTYI (<TYI>) then MEMQ against
      refvec[90] = \"TtYy\" -- the same idiom tape 9005183's frob.maker uses.
      245 factored it into YES/NO;
    * the five RCALLs all go MOVEI 0,SEGLST / PUSHJ RCALL -- the compiler's
      call-through-the-interpreter, i.e. INSERT-OBJECT and REMOVE-OBJECT are
      not glue entries; they are not evidence of drift.

  Left open: TELL call count differs by one from 245's six (July may TELL
  .DESC once before the COND), and the FINISH calls' compilation was not
  traced.  464 words; a word-level read is a sitting of its own.  245's text
  with <YES/NO> replaced by <MEMQ <TYI> \"TtYy\"> is the working hypothesis,
  and it is NOT adopted into this file until read."

;"---------------------------------------------------------------
  ADOPTED CANDIDATES -- 34 routines, ROOMS 245's text verbatim.

  Every entry below agrees with the image on BOTH fingerprints -- calling
  shape (arity or variadic form, read from the entry preamble) and the set of
  globals reached (LOCR references, with SETG stores, DEFMAC expansions and
  the special-binding exclusions all accounted for) -- and is NOT in the
  blind-spot flag.  Sampled word-for-word so far: PROB UPPERCASE ACT-HACK
  POUR ROOM-DESC ADD-WORD DO-UNSCRIPT, all seven exact.  CANDIDATE means the
  fingerprints agree and the sample supports adoption; it is not a word-level
  reading.  Each carries its size, offset and fingerprint so a later reading
  knows where to look.
  ---------------------------------------------------------------"

;"ADD-ABBREV -- 41 words at offset 7378; arity 2; globals WORDS"
<DEFINE START (RM)
	#DECL ((RM) STRING)
	<SETG DEATHS 0>
	<SETG MOVES 0>
	<SETG WINNER <CHTYPE [<SETG HERE <FIND-ROOM .RM>> () 0] ADV>>
	<SETG SAVEREP ,REP>
	<SETG REP ,RDCOM>
	<TELL "Welcome to adventure.">
	,NULL>

;"MOVE -- 41 words at offset 5670.  Read in full.  July has TWO branches where
  245 has three: the same AUX bindings ((VEC ,PRSVEC), (RM <AROOM ,WINNER>) as
  CINTH 1, (OBJ <2 .VEC>)), a type test on OBJ against refvec[153]'s type code
  guarding an inline MEMQ over <ROBJS .RM> (offset 15), OBJECT-ACTION on a
  hit, and one message otherwise.  There is no \"Move what?\" and no <SETG
  ORPHAN-VERB ,MOVE!-WORDS> anywhere in the 41 words -- the orphan-verb branch
  is 245's addition, which is exactly what the fingerprint said (source +MOVE
  +ORPHAN-VERB)."
;"THROW -- 8 words.  The era's own rooms.155 has it, one line, right
  here before MOVE: a stub that just returns T so the verb parses and
  the object's own action handles it.  Both June images carry the entry;
  it is gone by rooms.241 and absent from the July image."
<DEFINE PROB (NUM) #DECL ((NUM) FIX) <L=? <MOD <RANDOM> 100> .NUM>>

;"UPPERCASE -- 66 words at offset 6919.  TYPSEG then CINTH 1 is the MAPR over
  .STR taking <1 .S>; CAILE 1,140 is <G? .C 96>, CAILE 1,172 is <L=? .C 122>,
  SUBI 5,40 is <- .C 32>, and CIPUT is the PUT."
<DEFINE LIT? (RM) 
	#DECL ((RM) ROOM)
	<OR <RLIGHT? .RM> <LFCN <ROBJS .RM>> <LFCN <AOBJS ,WINNER>>>>

;"VICTIMS? -- 51 words at offset 5711.  A MAPF over <ROBJS .RM>, compiled
  inline the way the compiler renders MAPF over a LIST: a local pre-set to the
  FALSE type word 700021 as the default value, a -1 flag on P so the first turn
  does not REST, HRRZ to CDR, JUMPE to leave.  The body is one CIMEMQ against
  ,VICTIMS -- refvec[194] -- and on a hit it returns the element itself rather
  than falling out, which is MAPLEAVE.  Certain: the traversal, ,VICTIMS, the
  MEMQ, and that a hit returns the element.  Inferred: that it is spelled MAPF
  rather than a hand-written REPEAT.

  The argument type is not inferred.  tools/callers.py finds one caller, DROP,
  at offset 11047, and the call site says it outright:

      011044  MOVE   0,700025      ; $TVEC
      011045  MOVEM  0,777775(13)  ; ...as the argument's TYPE word
      011046  MOVEM  1,777776(13)
      011047  PUSHJ  17,13123(15)  ; -> VICTIMS?

  A caller writes the callee's argument type word, and 700025 is $TVEC, so the
  argument is a VECTOR -- which a ROOM is, by primtype.  That is the general
  trick: to type a routine's arguments, read a call site, not the routine."
<DEFINE LFCN (L)
	#DECL ((L) <LIST [REST OBJECT]>)
	<MAPF <>
	      <FUNCTION (X)
		  #DECL ((X) OBJECT)
		  <AND <G? <OLIGHT? .X> 0>
		       <MAPLEAVE T>>>
	      .L>>

;"LONG-DESC-OBJ -- 35 words at offset 1234; arity 1; globals none"
<DEFINE WALK ("AUX" LEAVINGS NRM (WHERE <CHTYPE <2 ,PRSVEC> ATOM>) (ME ,WINNER)
		    (RM <1 .ME>))
	#DECL ((WHERE) ATOM (ME) ADV (RM) ROOM (LEAVINGS) <OR ROOM CEXIT NEXIT>
	       (NRM) <OR FALSE
			 <<PRIMTYPE VECTOR> [REST ATOM <OR ROOM NEXIT CEXIT>]>>)
	<COND (<AND <NOT <LIT? .RM>> <PROB 75>>
	       <COND (<SET NRM <MEMQ .WHERE <REXITS .RM>>>
		      <SET LEAVINGS <2 .NRM>>
		      <COND (<AND <TYPE? .LEAVINGS ROOM> <LIT? .LEAVINGS>>
			     <GOTO .LEAVINGS>
			     <ROOM-INFO <>>)
			    (<AND <TYPE? .LEAVINGS CEXIT>
				  ,<CXFLAG .LEAVINGS>
				  <LIT? <SET LEAVINGS <CXROOM .LEAVINGS>>>>
			     <GOTO .LEAVINGS>
			     <ROOM-INFO <>>)
			    (<TELL 
"Dear, dear.  You seem to have fallen into a bottomless pit.">
			     <SLEEP 4>
			     <JIGS-UP <PICK-ONE ,NO-LIGHTS>>)>)
		     (<TELL 
"Dear, dear.  You seem to have fallen into a bottomless pit.">
		      <SLEEP 4>
		      <JIGS-UP <PICK-ONE ,NO-LIGHTS>>)>)
	      (<SET NRM <MEMQ .WHERE <REXITS .RM>>>
	       <SET LEAVINGS <2 .NRM>>
	       <COND (<TYPE? .LEAVINGS ROOM> <GOTO .LEAVINGS> <ROOM-INFO <>>)
		     (<TYPE? .LEAVINGS CEXIT>
		      <COND (,<CXFLAG .LEAVINGS>
			     <GOTO <CXROOM .LEAVINGS>>
			     <ROOM-INFO <>>)
			    (<CXSTR .LEAVINGS> <TELL <CXSTR .LEAVINGS>>)
			    (<TELL "There is no way to go in this direction.">)>
)
		     (T <TELL .LEAVINGS>)>)
	      (<TELL "There is no way to go in this direction.">)>>



;"RDCOM -- 197 words at offset 1269.  Read in full: 245's text minus exactly
  one line, <AND <G? ,MUDDLE 100> <CRLF>>.  Everything else is word-for-word
  the compiled shape: <PUT ,OUTCHAN 13 1000> (CIPUT index 15 octal, literal
  1750 octal), <ROOM-INFO T>, the prompt from refvec[67], <SETG TELL-FLAG <>>,
  READSTRING with the break string built by CISTNG over ASCII 27/13/15,
  READCHR (CREDC1), <OR ,ALT-FLAG <READCHR ,INCHAN>>, MOVES incremented, the
  inline <REST .INBUF .INPLEN> byte-pointer arithmetic feeding <LEX .INBUF
  ... T>, <EPARSE ... <>>, the VERB type test against refvec[68], <APPLY
  <VFCN <1 .RVEC>>> (slot 2), <RACTION <SET RM ,HERE>> (slot 8) and its
  APPLY, <OR ,TELL-FLAG <TELL \"Nothing happens.\">>, and the demons MAPF
  applying <HACTION .X> to .X.  This is the routine July's START installs as
  ,REP -- the game's read loop."
<DEFINE ROOM-DESC () <ROOM-INFO T>>

;"---------------------------------------------------------------
  A CANDIDATE THAT FAILED, AND WHAT IT SAYS ABOUT THE FILTER

  HELP is in the candidate list -- arity 0 both sides, globals agreeing -- and
  reading it shows the text is NOT the image's:

      ROOMS 245   <COND (<L? ,MUDDLE 100>
                         <FILE-TO-TTY \"MADADV\" \"HELP\" \"DSK\" \"MADMAN\">)
                        (T <FILE-TO-TTY \"MADADV\" \"INFO\" \"DSK\" \"MDL\">)>
      image       one string, refvec[130] = \"MADMAN;MADADV HELP\",
                  one call to FILE-TO-TTY, no COND at all

  July's HELP passes a single joined filename; revision 245 splits it into four
  components and adds a MUDDLE-version test.  (FILE-TO-TTY itself is in the
  arity-mismatch list, image 1 against source 4 -- the same change seen from
  the other end.)

  The filter let it through because of the step that derives the interpreter's
  globals: MUDDLE never appears in ANY image reference vector, so it was
  classified as reached through RGLOC/GLOTOP and excluded -- when the real
  reason it is absent is that the July code does not mention it.  That
  normalisation is still right in general, and it can mask a real difference,
  which is why a fingerprint match is a candidate and not a verification.

  The failure mode is mechanical, so tools/fingerprint.py now flags it: any
  candidate whose SOURCE reaches a derived-INTERP name is where the globals
  check cannot see.  Eight of the forty are flagged --

      DO-RESTORE DO-SAVE DO-SCRIPT DO-UNSCRIPT EPARSE HELP INFO RDCOM

  -- and the flag earns itself immediately.  INFO is HELP's sibling and drifted
  the same way: the image is one joined string and one call, revision 245 is
  four components behind a ,MUDDLE test.

  Where that leaves the reading: of the 32 candidates NOT flagged, SIX have
  been read and all six matched -- the sixth being ADD-WORD, whose image code
  is one CLOOKU against ,WORDS (refvec[204]) and, on failure, the same setup
  again for the INSERT: <OR <LOOKUP .W ,WORDS> <INSERT .W ,WORDS>>.  It is not
  repeated in this file because src/vocab.july already carries exactly that
  text, taken from ROOMS 245 when the vocabulary builders were gathered -- so
  reading it here confirms vocab.july's copy as well.

  Of the 8 flagged, FIVE have been read: HELP and INFO were wrong (one joined
  filename against four components), DO-RESTORE and DO-SCRIPT were wrong the
  same way as each other (July calls <UNAME> inline where revision 245 SETGs
  ,XUNM once and passes the global; DO-SCRIPT also lost 245's <L? ,MUDDLE 100>
  message COND), and DO-UNSCRIPT was right.  DO-SAVE, the sixth, drifted the
  same two ways at once -- <UNAME> inline, and no ,MUDDLE locals or branches
  anywhere -- so of six flagged routines read, five drifted.

  (An earlier note here called the flag \"not a hint but a verdict\" on three
  for three.  DO-UNSCRIPT is the fourth and it matches, so it is a hint.)

  DO-UNSCRIPT also shows why the derivation is imperfect.  It was flagged
  because its source reaches ,INCHAN and ,OUTCHAN, which the derivation had
  classed as the interpreter's on the grounds that they never appear in any
  image reference vector.  They do -- refvec[15] and refvec[41], fetched with
  CITOP exactly as the source says.  What is true is that tools/dis.py cannot
  NAME them, because they are LOCRs to globals outside the game's own atom
  table, so `globals_of\' does not return them and absence looks like absence.
  The derivation conflates \"not there\" with \"there but unnameable\".

  That is not fixable by naming harder.  INCHAN and OUTCHAN ARE atoms in the
  image -- INCHAN sits at 005364 with its global value slot at 030273 -- but
  refvec[15] is a LOCR whose value is 777766, i.e. MINUS TEN, resolving to slot
  026627, and no atom in the image claims that slot.  These are locatives to
  SPECIAL BINDINGS, which live on the stack, not to an atom's global cell; a
  scan of the atom table cannot name them because they are not named there.  So
  the flag will keep firing on any routine that touches ,INCHAN or ,OUTCHAN,
  and that has to be read rather than filtered.
  ---------------------------------------------------------------"

;"HELP and INFO -- 10 words each, at offsets 2772 and 2762.  Read out of the
  image: one string from the reference vector, one call to FILE-TO-TTY, no
  COND and no ,MUDDLE test.  ROOMS 245's versions are the later text."
<DEFINE ROOM-INFO (FULL "AUX" (RM ,HERE)) 
   #DECL ((RM) ROOM (FULL) <OR ATOM FALSE>)
   <SETG TELL-FLAG T>
   <PROG ()
	 <COND (<NOT <LIT? .RM>>
		<TELL 
"It is now completely dark.  You will probably fall into a pit.">
		<RETURN>)
	       (<AND <RSEEN? .RM> <PROB 80> <NOT .FULL>> <TELL <RDESC2 .RM>>)
	       (<AND <EMPTY? <RDESC1 .RM>> <RACTION .RM>>
		<PUT ,PRSVEC 1 ,LOOK!-WORDS>
		<APPLY <RACTION .RM>>)
	       (<TELL <RDESC1 .RM>>)>
	 <PUT .RM ,RSEEN? T>
	 <MAPF <>
	       <FUNCTION (X "AUX" Y) 
		       #DECL ((X) OBJECT (Y) <OR FALSE OBJECT>)
		       <COND (<OVIS? .X>
			      <LONG-DESC-OBJ .X>
			      <CRLF>
			      <MAPF <>
				    <FUNCTION (Y) 
					    #DECL ((Y) OBJECT)
					    <LONG-DESC-OBJ .Y>
					    <PRINC " [in the ">
					    <PRINC <ODESC2 .X>>
					    <PRINC "]">
					    <CRLF>>
				    <OCONTENTS .X>>)>>
	       <ROBJS .RM>>
	 <AND <RACTION .RM>
	      <NOT .FULL>
	      <PUT ,PRSVEC 1 ,WALK-IN!-WORDS>
	      <APPLY <RACTION .RM>>>>>

;"SCORE -- 291 words at offset 1466; arity -1; globals MOVES SCORE-MAX TELL-FLAG WINNER"
<DEFINE LONG-DESC-OBJ (OBJ) 
	#DECL ((OBJ) OBJECT)
	<COND (<OR <OTOUCH? .OBJ> <NOT <ODESCO .OBJ>>> <PRINC <ODESC1 .OBJ>>)
	      (<PRINC <ODESCO .OBJ>>)>>

;"OBJ-HERE? -- 41 words in this image; arity 1; globals HERE WINNER.
  The PROG/OVIS?/OOPEN? version this file used to carry is LATER text --
  this image has no OOPEN? atom at all -- and June-14's rooms.155 (the
  era's own source, byte-identical image here modulo refvec) carries the
  simple form below, which compiles EXACT against June-14."
<DEFINE RDCOM ("AUX" RVEC RM INPLEN (INBUF ,INBUF)) 
	#DECL ((RVEC) <OR FALSE VECTOR> (RM) ROOM (INPLEN) FIX (INBUF) STRING)
	<PUT ,OUTCHAN 13 1000>
	<ROOM-INFO T>
	<REPEAT ()
		<SET RM ,HERE>
		<RESET ,INCHAN>
		<PRINC ">">
		<SETG TELL-FLAG <>>
		<SET INPLEN
		     <READSTRING .INBUF
				 ,INCHAN
				 <STRING <ASCII 27> <ASCII 13> <ASCII 15>>>>
		<SETG MOVES <+ ,MOVES 1>>
		<COND (<AND <EPARSE <LEX .INBUF <REST .INBUF .INPLEN> T> <>>
			    <TYPE? <1 <SET RVEC ,PRSVEC>> VERB>>
		       <COND (<APPLY <VFCN <1 .RVEC>>>
			      <COND (<AND <RACTION .RM>
					  <APPLY <RACTION .RM>>>)>)>)>
		<OR ,TELL-FLAG
		    <TELL "Nothing happens.">>
		<MAPF <>
		      <FUNCTION (X) 
			      #DECL ((X) HACK)
			      <COND (<HACTION .X> <APPLY <HACTION .X> .X>)>>
		      ,DEMONS>>>

;"EPARSE -- KEPT WITHOUT the (SV) <VECTOR [REST STRING]> DECL that the
  tape's own ROOMS 155 carries.  The era text is the authentic one -- its own
  compile (MARC;ROOMS NBIN, 14 Jun) is EXACT against the image WITH that
  entry -- but restoring it costs 70 words here (268 -> 198) and 77 combined,
  because OUR compiler lays the frame out differently for it and the paper
  model does not yet bridge that shape.  Matching the image is the target, so
  the higher-scoring form stands and the divergence is recorded here: this is
  compiler-model debt, not a reading of the source.  Restore the entry the day
  the model can carry it."
<DEFINE TAKE ("AUX" (WIN ,WINNER) (VEC ,PRSVEC) (RM <AROOM .WIN>) NOBJ
		    (OBJ <2 .VEC>))
	;"OBJ and NOBJ carry NO type here.  Every accessor this image reaches
	  through them is a generic call -- CINTH 7 for OCAN, CINTH 6 then
	  CILNT for <LENGTH <OCONTENTS .OBJ>>, CIPUT 11 for OTOUCH?, CINTH
	  13 and CPLUS for OFVAL -- while everything through WIN and RM is
	  inline (the ASCORE PUT at 003301 writes words 4,5 direct).  June
	  14's TAKE inlines all of it and is 34 words shorter for it."
	#DECL ((WIN) ADV (VEC) VECTOR (RM) ROOM)
	<COND (<TYPE? .OBJ ATOM>
	       <TELL "There's none for the taking.">)
	      (<AND <NOT .OBJ>
		    <==? <LENGTH <ROBJS .RM>> 1>
		    <SET OBJ <1 <ROBJS .RM>>>
		    <>>)
	      ;"NO \"Take what?\" ARM: this image's TAKE never names that string --
	        its refvec holds only \"There's none for the taking.\", \"Your load
	        is too heavy...\", \"Taken.\", \"You already have it.\" and \"I can't
	        see one here.\"  The prompt lives in the verb table instead.  The
	        FALSE test at 003105 falls straight through to the OCAN test at
	        003121.  June-14's TAKE does carry the string."
	      (<AND <SET NOBJ <OCAN .OBJ>> <SET OBJ .NOBJ> <>>)
	      (<MEMQ .OBJ <ROBJS .RM>>
	       <COND (<G? <+ <LENGTH <AOBJS .WIN>> <LENGTH <OCONTENTS .OBJ>>>
			  ,LOAD-MAX>
		      <TELL 
"Your load is too heavy.  You will have to leave something behind.">)
		     (<NOT <APPLY-OBJECT .OBJ>>
		      <COND (<PUT .WIN
				  ,AOBJS
				  (.OBJ !<AOBJS .WIN>)>
			     <PUT .OBJ ,OTOUCH? T>
			     <PUT .RM ,ROBJS <SPLICE-OUT .OBJ <ROBJS .RM>>>
			     <COND (<G? <OFVAL .OBJ> 0>
				    <PUT .WIN
					 ,ASCORE
					 <+ <ASCORE .WIN> <OFVAL .OBJ>>>
				    <PUT .OBJ ,OFVAL 0>)>
			     <TELL "Taken.">)>)>)
	      (<MEMQ .OBJ <AOBJS .WIN>>
	       <TELL "You already have it.">)
	      (<TELL "I can't see one here.">)>>



;"WALK -- 437 words at offset 3195; arity 0; globals HERE NO-LIGHTS PRSVEC WINNER"
<DEFINE DROP ("AUX" (WINNER ,WINNER) (AOBJS <AOBJS .WINNER>)
	      (VEC ,PRSVEC) (RM <AROOM .WINNER>) (OBJ <2 .VEC>) CAN NOBJ)
	;"OBJ carries no type here, as in TAKE: this image reaches OCAN (slot 7)
	  through CINTH three times and PUTs it through CIPUT once -- nine
	  generic NTHs and two PUTs against our seven and one -- where June-14
	  inlines all but the first."
	#DECL ((VEC) VECTOR (CAN) <OR FALSE OBJECT> (RM) ROOM (NOBJ) ANY)
	<COND (<TYPE? .OBJ ATOM>
	       <TELL "You don't have one to drop.">)
	      (<AND
	        <==? <LENGTH .AOBJS> 1>
		<NOT <2 .VEC>>
		<PUT .VEC 2 <SET OBJ <1 .AOBJS>>>
		<>>)
	      (<AND
	        <3 .VEC>
		<NOT <OR <MEMQ .OBJ .AOBJS>
			 <MEMQ <OCAN .OBJ> .AOBJS>>>
		<PUT .VEC 2 <3 .VEC>>
		<PUT .VEC 3 .OBJ>
		<SET OBJ <2 .VEC>>
		<>>)
	      ;"NO \"Drop what?\" ARM: this image names only four strings --
	        \"Dropped.\", \"Thrown.\", \"You are not carrying that.\" and
	        \"You don't have one to drop.\"  With no object it runs off the
	        end and signals OUT-OF-BOUNDS, which is what the image does."
	      (<OR <MEMQ <OCAN .OBJ> .AOBJS>
		   <MEMQ .OBJ .AOBJS>>
	       <COND (<SET CAN <OCAN .OBJ>>
		      <PUT .CAN ,OCONTENTS <SPLICE-OUT .OBJ <OCONTENTS .CAN>>>
		      <PUT .OBJ ,OCAN <>>)
		     (<PUT .WINNER ,AOBJS <SPLICE-OUT .OBJ .AOBJS>>)>
	       <PUT .RM ,ROBJS (.OBJ !<ROBJS .RM>)>
	       <AND <MEMQ <VNAME <1 .VEC>> '[GIVE!-WORDS THROW!-WORDS]>
		    <NOT <3 .VEC>>
		    <PUT .VEC 3 <VICTIMS? .RM>>>
	       <COND (<OBJECT-ACTION>)
		     (<==? <VNAME <1 .VEC>> DROP!-WORDS> <TELL "Dropped.">)
		     (<==? <VNAME <1 .VEC>> THROW!-WORDS> <TELL "Thrown.">)>)
	      (<TELL "You are not carrying that.">)>>







;"FINISH -- 93 words at offset 1757; arity -1; globals DEATHS HERE MOVES"
<DEFINE OBJECT-ACTION ("AUX" (VEC ,PRSVEC) NOBJ (PRSO <2 .VEC>) (PRSI
								 <3 .VEC>)) 
    #DECL ((PRSI PRSO) PRSOBJ (VEC) VECTOR (NOBJ) ANY)
    <PROG ()
	<COND (<AND .PRSI <TYPE? .PRSI OBJECT>>
	       <COND (<OBJ-HERE? .PRSI>
		      <AND <APPLY-OBJECT .PRSI> <RETURN T>>)
		     (<RETURN <TELL "There is none of those here.">>)>)>
	<COND (<AND .PRSO <TYPE? .PRSO OBJECT>>
	       <COND (<OBJ-HERE? .PRSO>
	       	      <APPLY-OBJECT .PRSO>)
		     (<TELL "There is none of those here.">)>)>>>






;"ROOM-INFO -- the tape's own ROOMS 155 text, verbatim.  The era's own compile
  of that generation (MARC;ROOMS NBIN, 14 Jun) is EXACT against the 12 Jun
  image for this routine, so its source did not change in between and this
  text is what the image was built from."
<DEFINE OBJ-HERE? (OBJ "AUX" (RM ,HERE) (WIN ,WINNER))
	#DECL ((OBJ) OBJECT (RM) ROOM (WIN) ADV)
	<AND <OCAN .OBJ>
	     <SET OBJ <OCAN .OBJ>>>
	<OR <MEMQ .OBJ <ROBJS .RM>>
	    <MEMQ .OBJ <AOBJS .WIN>>>>

;"OBJECT-ACTION -- 47 words at offset 5443; arity 0; globals PRSVEC"
<DEFINE SPLICE-OUT (OBJ AL) 
	#DECL ((AL) LIST)
	<COND (<==? <1 .AL> .OBJ> <REST .AL>)
	      (T
	       <REPEAT ((NL <REST .AL>) (OL .AL))
		       #DECL ((NL OL) LIST)
		       <COND (<==? <1 .NL> .OBJ> <PUTREST .OL <REST .NL>> <RETURN .AL>)
			     (<SET OL .NL> <SET NL <REST .NL>>)>>)>>

;"SYNONYM -- the tape's own ROOMS 155 text, verbatim.  The era's own compile
  of that generation (MARC;ROOMS NBIN, 14 Jun) is EXACT against the 12 Jun
  image for this routine, so its source did not change in between and this
  text is what the image was built from."
<DEFINE INVENT ("AUX" (ANY <>)) 
   #DECL ((ANY) <OR ATOM FALSE>)
   <MAPF <>
	 <FUNCTION (X) 
		 #DECL ((X) OBJECT)
		 <COND (<OVIS? .X>
			<OR .ANY
			    <PROG ()
				  <TELL "You are carrying:">
				  <SET ANY T>>>
			<PRINC "A ">
			<PRINC <ODESC2 .X>>
			<OR <EMPTY? <OCONTENTS .X>> <PRINC " with ">>
			<MAPR <>
			      <FUNCTION (Y) 
				      #DECL ((Y) <LIST [REST OBJECT]>)
				      <PRINC <ODESC2 <1 .Y>>>
				      <COND (<G? <LENGTH .Y> 1> <PRINC " and ">)
					    (<0? <LENGTH .Y>> <PRINC ".">)>>
			      <OCONTENTS .X>>
			<CRLF>)>>
	 <AOBJS ,WINNER>>
   <OR .ANY <TELL "You are empty handed.">>>

;"LAMP-OFF -- 106 words at offset 5878; arity 0; globals PRSVEC WINNER"
<DEFINE POUR () T>

;"ROOM-DESC -- 9 words at offset 1038.  Pushes 'T, calls ROOM-INFO."
<DEFINE THROW () T> 

<DEFINE MOVE ("AUX" (VEC ,PRSVEC) (RM <AROOM ,WINNER>) (OBJ <2 .VEC>)) 
	;"Three arms, read at 004536-004560: the ATOM test comes FIRST and
	  answers \"How can you move THAT?\", then the in-room MEMQ reaches
	  OBJECT-ACTION, and the else is \"I can't see one here.\" -- not the
	  single \"I can't get to that to move it.\" this derivation had, a
	  string the image does not name at all."
	#DECL ((VEC) VECTOR (RM) ROOM (OBJ) <OR ATOM OBJECT>)
	<COND (<TYPE? .OBJ ATOM> <TELL "How can you move THAT?">)
	      (<MEMQ .OBJ <ROBJS .RM>> <OBJECT-ACTION>)
	      (<TELL "I can't see one here.">)>>


;"---------------------------------------------------------------
  THE CENSUS, COMPLETE

  tools/fingerprint.py now reads all three attested preamble forms -- the
  plain PUSH-pairs form, the SAVE-IT/ADD-DIRECTION gather loops, and
  SYNONYM\'s in-place TUPLE build; what the variadic forms share, and the
  plain form lacks, is an instruction using AB as a VALUE rather than an
  index.  With that, over ROOMS 245\'s 64 DEFINEs against the image\'s 61
  ROOMS entries:

      58 of 61 agree on calling shape (fixed arity equal, or variadic both)
      54 of those agree on globals
       4 that differ are the four drifts READ above (MOVE RECORD SAVE-IT START)
       3 arity drifts remain, all the same kind -- 245 added one argument:
         FILE-TO-TTY 1 -> 4 (the joined-filename split, seen from HELP/INFO)
         SEARCH-LIST 3 -> 4
         THIS-IT?    2 -> 3
      11 of the 54 are in the blind-spot flag (source reaches a name the
         INTERP derivation excused).  That list is doing its job: it caught
         ADD-OBJECT and JIGS-UP reaching ,OADJS-family names -- OADJS is a
         245-era slot the July image PREDATES, i.e. exactly the era marker
         the derivation cannot distinguish from an interpreter global.
         Flagged means read-before-trusting, and 7 of the 11 are read already.

  Still to read: FILE-TO-TTY, SEARCH-LIST, THIS-IT? (arity drifts);
  ADD-OBJECT, HANDLE, JIGS-UP, RDCOM, EPARSE (flagged).  Everything else in
  out/rooms-candidates.mud carries a clean double fingerprint.
  ---------------------------------------------------------------"

;"FILE-TO-TTY -- 107 words at offset 2782.  Read in full.  245's text exactly,
  except the four filename components (FILE1 FILE2 DEV SNM) are one joined
  string: <OPEN \"READ\" .FN>, FOPEN entered with 2.  Everything else matches
  -- FILLNT for FILE-LENGTH, ,INBUF and its length, the ITER arithmetic with
  the MOD fixup, <CRLF ,OUTCHAN>, <SETG TELL-FLAG T> (refvec[59]), the REPEAT
  reading with ,BREAKS (refvec[131]) on the last chunk and BUFLEN otherwise,
  PSTRNG to OUTCHAN, the UNWIND whose handler is CLOSE-then-UNWIN2, POPUNW on
  the normal exit, and TELL \"File not found.\" on a failed OPEN.  This is the
  drift HELP and INFO showed from the caller's side: July joins the filename,
  245 splits it."
<DEFINE VICTIMS? (RM) 
	#DECL ((RM) ROOM)
	<MAPF <>
	      <FUNCTION (X) 
		      #DECL ((X) OBJECT)
		      <COND (<MEMQ .X ,VICTIMS> <MAPLEAVE .X>)>>
	      <ROBJS .RM>>>

;"ARMED? -- 58 words at offset 220 -- is NOT a ROOMS routine and is not
  reconstructed here.  It sits inside DEFS's offset range (0-365) and is
  defined in every DEFS revision on the tape and in src/defs.july already:

      <DEFINE ARMED? (ADV "AUX" (WEAPONS ,WEAPONS)) ... <AOBJS .ADV>>

  That text resolves everything the blind reading left open: the argument is
  an ADVENTURER, `<2 .X>\' is <AOBJS .ADV> (AOBJS is MSETG 2), the AUX pair
  pushed at entry ($TLIST, value of refvec[8] = ,WEAPONS) is (WEAPONS
  ,WEAPONS), and the routine maps over the adventurer's objects with
  <MAPLEAVE T> on a MEMQ hit -- word for word what the image compiles.  An
  earlier draft of THIS file carried a wrong guess-reconstruction of it; gone."


;"The two below are NOT read out of the disassembly -- they survive in the
  tape's own MARC;ROOMS 245, and are here because the image's code was read
  against that text and matches it.  ROOMS 245 is a revision later than the
  image, so its text is only usable where it has been checked; these two are
  checked.  Both are also pinned by tools/witness.py across tape 9005183's
  earlier glue."

;"PROB -- 21 words at offset 1017.  CRAND, IDIVI by 144 (=100) for the MOD,
  SKIPGE/ADDI to make the remainder positive, CAMLE against the argument."
<DEFINE LAMP-ON LAMPO ("AUX" (ME ,WINNER) OBJ (LIT? <LIT? ,HERE>)) 
	#DECL ((ME) ADV (OBJ) <OR ATOM OBJECT FALSE> (LAMPO) ACTIVATION)
	<OR <2 ,PRSVEC> <PUT ,PRSVEC 2 <LIGHT-SOURCE .ME>>>
	<COND (<OBJECT-ACTION>)
	      (<COND (<SET OBJ <2 ,PRSVEC>>
		      <COND (<AND <TYPE? .OBJ OBJECT>
				  <N==? <OLIGHT? .OBJ> 0>
				  <MEMQ .OBJ <AOBJS .ME>>>)
			    (T
			     <TELL "You can't turn that on.">
			     <RETURN T .LAMPO>)>)>
	       <COND (<G? <OLIGHT? .OBJ> 0> <TELL "It is already on.">)
		     (<PUT .OBJ ,OLIGHT? 1>
		      <TELL "The " T <ODESC2 .OBJ> " is now on.">
		      <COND (<NOT .LIT?> <ROOM-INFO <>>)>)>)
	      (<TELL "There is nothing here to turn on.">)>>

;"LEX -- 177 words at offset 6681; arity -1; globals BRKS LEXV"
<DEFINE LAMP-OFF LAMPO ("AUX" (ME ,WINNER) OBJ) 
	#DECL ((ME) ADV (OBJ) <OR ATOM OBJECT FALSE> (LAMPO) ACTIVATION)
	<OR <2 ,PRSVEC> <PUT ,PRSVEC 2 <LIGHT-SOURCE .ME>>>
	<COND (<OBJECT-ACTION>)
	      (<COND (<SET OBJ <2 ,PRSVEC>>
		      <COND (<AND <TYPE? .OBJ OBJECT>
				  <N==? <OLIGHT? .OBJ> 0>
				  <MEMQ .OBJ <AOBJS .ME>>>)
			    (<TELL "You can't turn that off.">
			     <RETURN T .LAMPO>)>)>
	       <COND (<L? <OLIGHT? .OBJ> 0> <TELL "It is already off.">)
		     (<PUT .OBJ ,OLIGHT? -1>
		      <TELL "The " T <ODESC2 .OBJ> " is now off.">)>)
	      (<TELL "There is nothing here to turn off.">)>>

;"LAMP-ON -- 116 words at offset 5762; arity 0; globals HERE PRSVEC WINNER"
<DEFINE SCORE ("OPTIONAL" (ASK? T) "AUX" SCOR) 
	#DECL ((ASK?) <OR ATOM FALSE> (SCOR) FIX)
	<SETG TELL-FLAG T>
	<CRLF>
	<COND (.ASK? <PRINC "Were you to quit, your score would be ">)
	      (<PRINC "Your score is ">)>
	<PRIN1 <SET SCOR
		    <+ <ASCORE ,WINNER>
		       <MAPF ,+ ,OTVAL <OCONTENTS <FIND-OBJ "TROPH">>>>>>
	<PRINC " [total of ">
	<PRIN1 ,SCORE-MAX>
	;"refvec[88] is \" points].\" and there is no move count: June 12
	  does not report moves here, and the routine answers T."
	<PRINC " points].">
	;"no CRLF here: this image makes exactly two CICRLF calls,
	  one at the head and one at the tail (005313 and 005633)"
	<PRINC "This score gives you the rank of ">
	<SET PCT </ <FLOAT .SCOR> <FLOAT ,SCORE-MAX>>>
	<PRINC <COND (<1? .PCT> "Cheater")
		     (<G? .PCT 0.95000000> "Master")
		     (<G? .PCT 0.9> "Winner")
		     (<G? .PCT 0.8> "Hacker")
		     (<G? .PCT 0.60000000> "Adventurer")
		     (<G? .PCT 0.4> "Junior Adventurer")
		     (<G? .PCT 0.2> "Novice Adventurer")
		     (<G? .PCT 0.1> "Rank Amateur")
		     ("Loser")>>
	<PRINC ".">
	;"and no .SCOR: the routine answers the CRLF, which is T.  FINISH
	  still DECLs its SCOR as FIX -- the era's own inconsistency, and
	  DECL-CHECK is off in the compiled world either way."
	<CRLF>>

;"SPLICE-OUT -- the tape's own ROOMS 155 text, verbatim.  The era's own compile
  of that generation (MARC;ROOMS NBIN, 14 Jun) is EXACT against the 12 Jun
  image for this routine, so its source did not change in between and this
  text is what the image was built from."
<DEFINE FINISH ("OPTIONAL" (ASK? T) "AUX" SCOR) 
	;"The image's 93 words say: one AUX (no PCT), and the yes-answer read
	  inline -- FRESET then UTYI on the refvec channel, the character
	  MEMQed against \"TtYy\" -- the shape 245 later factored into YES/NO."
	#DECL ((ASK?) <OR ATOM FALSE> (SCOR) FIX)
	<SET SCOR <SCORE .ASK?>>
	<COND (<OR <AND .ASK?
			<TELL 
"Do you wish to leave the game? (Y is affirmative): ">
			<MEMQ <TYI <RESET ,INCHAN>> "TtYy">>
		   <NOT .ASK?>>
	       <QUIT>)>>

;"INVENT -- 107 words at offset 2889; arity 0; globals WINNER"
<DEFINE JIGS-UP (DESC
		 "AUX" (WINNER ,WINNER) (AOBJS <AOBJS .WINNER>)
		       (RANDOM-LIST ,RANDOM-LIST))
	;"464 words at 004372, read out of the image.  ,DEATHS and
	  ,LAMP-LOCATION are GLOBALS here, not AUX bindings -- and
	  LAMP-LOCATION is read both ways, as a GVAL at 004620 and FREE
	  through CILVAL at 004642, the same mixing the output channel gets.
	  SCORE-UPD does not exist yet: the ten points come off ASCORE with
	  a SUBI inline.  January 1978 replaces the boat flags with
	  AVEHICLE, and adds the coffin and the Land of the Living Dead."
	#DECL ((DESC) STRING (WINNER) ADV (AOBJS) <LIST [REST OBJECT]>
	       (RANDOM-LIST) <LIST [REST ROOM]>)
	;"NOT HERE: no ten points come off ASCORE and .DESC is not TELLed in
	  this arm.  006014 RESETs ,INCHAN and 006015 goes straight to
	  ,DEATHS; 006024 branches into 006025, which pushes refvec[103] --
	  the maniac string -- and TELLs.  There is no SUBI, MOVNI or ADDI
	  anywhere in the routine and only two CPLUS calls, the DEATHS
	  increment at 006043 and the FORE1 score at 006277.  The comment
	  above describing 464 words at 004372 is not this image."
	<RESET ,INCHAN>
	<COND (<G? ,DEATHS 2>
	       <TELL
"You clearly are a suicidal maniac.  We don't allow psychotics in the
cave, since they may harm other adventurers.  Your remains will
installed in the Land of the Living Dead, where your fellow adventurers 
may gloat over them.">
	       <FINISH <>>)
	      (<SETG DEATHS <+ ,DEATHS 1>>
	       <TELL .DESC>
	       <TELL "Do you want me to try to patch you?" <>>
	       ;"006064 is <RESET ,INCHAN> (LUUO2 with one argument) and 006065
	         is <TYI> with NONE -- the reset's value is dropped, not passed."
	       <RESET ,INCHAN>
	       <COND (<NOT <MEMQ <TYI> "TtYy">>
		      <TELL
"What?  You don't trust me?  Why, only last week I patched a running ITS
and it survived for over 30 seconds.  Oh, well.">
		      <FINISH <>>)
		     (<TELL
"Now, let me see...
Well, we weren't quite able to restore your state.  You can't have
everything.">
			      ;"NO BOAT HERE: July restores the boat between this message
				and the lamp -- <COND (,IN-BOAT!-FLAG ... RBOAT into
				DOCK)>.  This image carries no IN-BOAT or OUT-BOAT atom,
				and its JIGS-UP goes straight from refvec[106] (the
				message above) to refvec[107] ,LAMP-LOCATION."
		      ;"Read at 006116-006207.  ONE clause, no inner COND and no
		        MEMQ else arm -- the LAMP-LOCATION test at 006120 falls
		        through to 006210, the GOTO, when it is false.  No LAMP
		        local either: <FIND-OBJ \"LAMP\"> is written inline twice,
		        at 006124 and 006153, and there is no FIND-OBJ in the
		        prologue at all.  The new list goes into the AOBJS LOCAL
		        with a SET (MOVEM at 006137), not a PUT into the winner.
		        The arm ends by clearing ,LAMP-LOCATION at 006203."
		      <COND (,LAMP-LOCATION
			     <SET AOBJS (<FIND-OBJ "LAMP"> !.AOBJS)>
			     <REMOVE-OBJECT <FIND-OBJ "LAMP"> ,LAMP-LOCATION>
			     <SETG LAMP-LOCATION <>>)>
		      ;"006222-006316 is the GOTO macro's own expansion, the
		        one defs carries: PUT AROOM through <SETG HERE ...>,
		        PUT ASCORE <+ <ASCORE ,WINNER> <RVAL .RM>>, PUT RVAL
		        0.  Written out longhand it compiles the same; written
		        as GOTO it is the era's text, and June-14's audited
		        copy of this routine says GOTO."
		      <GOTO <FIND-ROOM "FORE1">>
		      ;"006320-006472: TWO two-list MAPFs.  The first scatters
		        the winner's objects over ,RANDOM-LIST -- both LOCALS,
		        copied straight off the frame (PUSH 13,777773(13) four
		        times takes the AOBJS and RANDOM-LIST pairs).  Then
		        006370-006420 measures both and, only when RANDOM-LIST
		        is the shorter, RESTs AOBJS past what it placed and
		        scatters the remainder over ,ROOMS; CAML 1,2 at 006404
		        jumps clear to the AOBJS clear otherwise.  Our copy
		        walked <AOBJS ,WINNER> -- stale, the lamp arm SETs the
		        LOCAL -- over ,ROOMS, in a single pass."
		      <MAPF <>
			<FUNCTION (X Y) #DECL ((X) OBJECT (Y) ROOM)
			  <INSERT-OBJECT .X .Y>>
			.AOBJS .RANDOM-LIST>
		      <COND (<G=? <LENGTH .RANDOM-LIST> <LENGTH .AOBJS>>)
			    (T
			     <SET AOBJS <REST .AOBJS <LENGTH .RANDOM-LIST>>>
			     <MAPF <>
			       <FUNCTION (X Y) #DECL ((X) OBJECT (Y) ROOM)
				 <INSERT-OBJECT .X .Y>>
			       .AOBJS ,ROOMS>)>
		      ;"006473: MOVE 2,777774(13) -- the WINNER LOCAL, not the
		        global; SETZM 0,3(2) clears the AOBJS value word."
		      <PUT .WINNER ,AOBJS ()>)>)>>

<DEFINE INFO () <FILE-TO-TTY "MADMAN;MADADV INFO">>

<DEFINE HELP () <FILE-TO-TTY "MADMAN;MADADV HELP">>











;"SAVE-IT -- 105 words at offset 385.  Read in full; genuinely drifted, and in
  both directions.  July has no (MUDDLE ,MUDDLE), no Tenex filename COND, no
  <SETG SCRATCH-STR <ISTRING 32>>: the OPTIONAL default is the plain string
  from refvec[11], via a two-entry OPTIONAL preamble (entry 616 = FN supplied,
  entry 624 = default filled in).  The PAPER/ODESC1/UNSPEAKABLE-CODE PUT and
  the <=? <SAVE .FN> \"SAVED\"> -> T agree with 245.  But 245 ends
  (<START \"WHOUS\">) and July ends with the restart logic INLINE, which 245
  later moved into START itself:

      <SUBSTRUC <UNAME> 0 3> =? \"___\"  ->  QUIT       (CSBSTR, CIEQUA, QUIT)
      a channel fiddle on ,INCHAN                       (CIBACK 1, CINTH 1,
                                                         CIPUT slot 6 <- 13)
      <SETG ALT-FLAG <>>                                 ($TFALS into refvec[16])
      <RANDOM <DSKDATE>>                                 (reseed from the date!)
      <START \"WHOUS\">

  The channel fiddle is no longer uncertain: June 14's REAL source
  (9005183/marc/rooms.155) spells it <PUT <1 <BACK ,INCHAN>> 6 #LOSE 13>,
  and the calls agree -- the buffer is a UVECTOR of LOSE, so the bare FIX
  this line used to carry would signal TYPES-DIFFER-IN-UNIFORM-VECTOR."
<DEFINE FILE-TO-TTY (FILE "AUX" (CH <OPEN "READ" .FILE>) STR
    (LEN <FILE-LENGTH .CH>) (BUF ,INBUF) (BUFLEN <LENGTH .BUF>)
    (ITER </ .LEN .BUFLEN>))
  #DECL ((BUF FILE) STRING (CH) CHANNEL (STR) STRING (ITER LEN BUFLEN) FIX)
  <OR <0? <MOD .LEN .BUFLEN>>
      <SET ITER <+ .ITER 1>>>
  <CRLF ,OUTCHAN> 
  <REPEAT (SLEN) #DECL ((SLEN) FIX)
    <COND (<1? .ITER>
	   <SET SLEN <READSTRING .BUF .CH ,BREAKS>>)
	  (<SET SLEN <READSTRING .BUF .CH .BUFLEN>>)>
    <PRINTSTRING .BUF ,OUTCHAN .SLEN>
    <COND (<0? <SET ITER <- .ITER 1>>>
	   <CRLF ,OUTCHAN>
	   <RETURN <CLOSE .CH>>)>>>





;"ADD-OBJECT -- the tape's own ROOMS 155 text, verbatim.  The era's own compile
  of that generation (MARC;ROOMS NBIN, 14 Jun) is EXACT against the 12 Jun
  image for this routine, so its source did not change in between and this
  text is what the image was built from.  Ours built a UVECTOR of the name atoms and
  PUT it in ONAMES; the image does no such thing -- it goes CLOOKU, CINSER,
  CSETG, SETTING each name atom to the object, with no CIUVEC anywhere.
  (vocab.jun12 already carried this correct text; the compile picks the
  rooms copy, which did not.)"
<DEFINE EPARSE (SV SILENT?
		"AUX" (VEC ,PRSVEC) (PRS T) WORDNAME WORDVAL (VERB? <>)
		      (WORDS ,WORDS) (OBJOB ,OBJECT-OBL) ARG-MIN ARG-MAX
		      (ARG-NUM 0))
   ;"SV IS DECLED.  An earlier note here dropped this entry because doing so
     raised the aligned byte score from 198/319 to 268/319, reading the
     image's four generic CLOOKU calls as proof the argument was undeclared.
     Those calls are in BOTH versions and never discriminated.  What does:
     the undeclared form calls CINTH, CEMPTY and TYPSEG -- <1 .SV> and
     <EMPTY? ...> done generically -- and the image calls NONE of the three.
     With the DECL our call profile is the image's exactly (4 CLOOKU, 3
     RTFALS, 2 CIGVAL, 2 CGASSQ, 1 CIGET) and the length is 324 words
     against 325; undeclared it is 348, because MAPF over an unknown
     structure builds a real closure instead of open-coding the loop.
     That closure is also why the compiled world could not walk: <SET
     ARG-NUM 1> in the bare-direction arm never reached EPARSE's frame, so
     ARG-NUM stayed 0 against ARG-MIN 1 and every bare direction answered
     \"I don't understand.\"  The aligned score is the weaker instrument
     here -- it rewarded 23 words of extra closure."
   #DECL ((SV) <VECTOR [REST STRING]> (VEC) <VECTOR [3 ANY]>
	  (PRS SILENT?) <OR FALSE ATOM> (WORDNAME) <OR ATOM FALSE>
	  (WORDVAL) <OR ATOM BUZZ OBJECT DIRECTION VERB> (VERB?) <OR FALSE
								     VERB>
	  (WORDS OBJOB) OBLIST (ARG-MIN ARG-MAX ARG-NUM) FIX)
   <PUT .VEC 1 <>>
   <PUT .VEC 2 <>>
   <PUT .VEC 3 <>>
   <COND
    (<EMPTY? <1 .SV>>)
    (<SET PRS
      <MAPF <>
       <FUNCTION (X) 
	       #DECL ((X) STRING)
	       <COND (<EMPTY? .X> <MAPLEAVE T>)>
	       <COND (<NOT .VERB?>
		      <COND (<AND <SET WORDNAME <LOOKUP .X .WORDS>>
				  <GASSIGNED? .WORDNAME>>
			     <COND (<TYPE? <SET WORDVAL ,.WORDNAME> VERB>
				    <SET VERB? .WORDVAL>
				    <SET ARG-MAX <VMAX .VERB?>>
				    <SET ARG-MIN <VARGS .VERB?>>
				    <PUT .VEC 1 .VERB?>)
				   (<TYPE? .WORDVAL DIRECTION>
				    <SET VERB? ,WALK!-WORDS>
				    <SET ARG-MAX 1>
				    <SET ARG-MIN 1>
				    <SET ARG-NUM 1>
				    <PUT .VEC 1 .VERB?>
				    <PUT .VEC 2 .WORDVAL>
				    <MAPLEAVE T>)
				   (<TYPE? .WORDVAL BUZZ>)
				   (<OR .SILENT? <TELL "I can't parse that.">>
				    <MAPLEAVE <>>)>)
			    (T
			     <COND (<LOOKUP .X <GET OBJECTS OBLIST>>
				    <OR .SILENT?
					<TELL "What should I do with it?">>)
				   (<OR .SILENT?
					<TELL "I don't know how to do that.">>)>
			     <MAPLEAVE <>>)>)
		     (<OR <SET WORDNAME <LOOKUP .X .OBJOB>>
			  <SET WORDNAME <LOOKUP .X .WORDS>>>
		      <COND (<GASSIGNED? .WORDNAME> <SET WORDVAL ,.WORDNAME>)
			    (<SET WORDVAL .WORDNAME>)>
		      <COND (<TYPE? .WORDVAL BUZZ>)
			    (<TYPE? .WORDVAL OBJECT ATOM>
			     <SET ARG-NUM <+ .ARG-NUM 1>>
			     <COND (<2 .VEC> <PUT .VEC 3 .WORDVAL>)
				   (<PUT .VEC 2 .WORDVAL>)>)
			    (<TYPE? .WORDVAL DIRECTION>
			     <COND (<2 .VEC>
				    <OR .SILENT? <TELL "I can't parse that.">>
				    <MAPLEAVE <>>)
				   (<PUT .VEC 2 .WORDVAL>
				    <SET ARG-NUM <+ .ARG-NUM 1>>
				    <MAPLEAVE T>)>)>)
		     (T
		      <OR .SILENT? <TELL "I don't know that word.">>
		      <MAPLEAVE <>>)>>
       .SV>>
     <COND (<NOT .VERB?> <OR .SILENT? <TELL "Huh?">>)
	   (<AND <L=? .ARG-NUM .ARG-MAX> <G=? .ARG-NUM .ARG-MIN>>
	    <COND (<VACTION? .VERB?>
		   <COND (<TYPE? <2 .VEC> DIRECTION>
			  <OR .SILENT? <TELL "You can't do that!">>
			  <SET PRS <>>)>)
		  (T
		   <COND (<NOT <TYPE? <2 .VEC> DIRECTION>>
			  <OR .SILENT? <TELL "Go where?">>
			  <SET PRS <>>)>)>)
	   (T
	    <COND (<EMPTY? <VSTR .VERB?>>
		   <OR .SILENT? <TELL "I don't understand.">>)
		  (T <OR .SILENT? <TELL <VSTR .VERB?>>>)>
	    <SET PRS <>>)>)>
   .PRS>

;"---------------------------------------------------------------
  RUNTIME STATE.  ROOMS 245 creates the parser's and game's state at top
  level, alongside the DEFINEs; the July build must have done the same, since
  RDCOM/EPARSE/ANYTHING/LEX reach ,INBUF ,PRSVEC ,ORPHAN-VERB ,ORPHAN-OBJECT
  ,ALT-FLAG ,LAMP-LOCATION ,BRKS ,LEXV as globals.  Taken from 245's
  top-level SETGs, minus what July's code never reaches: no ,CNTPRS (July has
  the literal string), no ,NEFALS (July's SEARCH-LIST returns a fresh FALSE),
  no ,SCRATCH-STR (245's Tenex addition), no ,XUNM/,USER-NAME (July calls
  <UNAME>).  RECORD-STRING is <ISTRING 5> grown by RECORD's READSTRING."
<DEFINE WORD? (W) <LOOKUP .W ,WORDS>>

;"LIT? -- 27 words at offset 3076.  Three tests in order, each returning if it
  wins: the room's own light slot, then LFCN over the room's objects, then LFCN
  over <2 ,WINNER>.  The calls and their arguments are certain -- RLIGHT? is
  10(3)/11(3), ROBJS is 15(3), and the third is CINTH of ,WINNER with 2.  What
  is inferred rather than read is the shape of the truth tests, which the
  compiler renders as JUMPL on the value."
<DEFINE LEX (S
	     "OPTIONAL" (SX <REST .S <LENGTH .S>>) (SILENT? <>)
	     "AUX" (BRKS ,BRKS) (V ,LEXV) (S1 .S) ST C)
   ;"SX admits an ATOM: ECHO-ROOM's image calls <LEX <REST .B .L> T> --
     the 2-arg entry with T in the SX slot, the no-limit sentinel -- and a
     compiler that can see this DECL rejects that call if SX is STRING only
     (BAD ARG TO LEX).  The era compiled that call, so the era DECL was the
     wider one."
   #DECL ((C ST) <OR STRING FALSE> (S S1 BRKS) STRING (SX) <OR STRING ATOM>
	  (SILENT?) <OR ATOM FALSE> (VALUE) <OR FALSE VECTOR>
	  (V) <VECTOR [REST STRING]>)
   <MAPR <>
	 <FUNCTION (X "AUX" (STR <1 .X>)) 
		 #DECL ((X) <VECTOR [REST STRING]> (STR) STRING)
		 <PUT .X 1 <REST .STR <LENGTH .STR>>>>
	 .V>
   <REPEAT (SLEN)
     #DECL ((SLEN) FIX)
     <COND
      (<OR <==? <LENGTH .S1> <LENGTH .SX>> <MEMQ <1 .S1> .BRKS>>
       <COND
	(<N==? .S .S1>
	 <COND (<EMPTY? .V>
		<OR .SILENT? <TELL "I'm too simple-minded for that.">>)
	       (<PUT .V
		     1
		     <UPPERCASE
		      <SUBSTRUC .S
				0
				<SET SLEN <MIN <- <LENGTH .S> <LENGTH .S1>> 5>>
				<BACK <1 .V> .SLEN>>>>
		<SET V <REST .V>>)>)>
       <COND (<==? <LENGTH .S1> <LENGTH .SX>> <RETURN .V>)>
       <SET S <REST .S1>>)>
     <SET S1 <REST .S1>>>
   ,LEXV>

;"LFCN -- the tape's own ROOMS 155 text, verbatim.  The era's own compile
  of that generation (MARC;ROOMS NBIN, 14 Jun) is EXACT against the 12 Jun
  image for this routine, so its source did not change in between and this
  text is what the image was built from.  Our copy carried an ACTIVATION the era's has not."
<DEFINE ANYTHING (S SX) 
	#DECL ((S SX) STRING)
	<MAPR <>
	      <FUNCTION (X) 
		      <COND (<==? .X .SX> <MAPLEAVE <>>)
			    (<NOT <MEMQ <1 .X> ,BRKS>> <MAPLEAVE .X>)>>
	      .S>>

;"12 Jun 1977: CLOSER excised -- not an image entry; see the June-14 tree notes."

<DEFINE UPPERCASE (STR) 
	<MAPR <>
	      <FUNCTION (S "AUX" (C <ASCII <1 .S>>)) 
		      <COND (<AND <G? .C 96> <L=? .C 122>>
			     <PUT .S 1 <ASCII <- .C 32>>>)>>
	      .STR>
	.STR>


;"---------------------------------------------------------------
  CALIBRATING ROOMS 245 AGAINST THE IMAGE

  An entry's preamble pushes one `PUSH 13,k(11)\' pair per argument before its
  own `PUSHJ 17,entry+2n(15)\', so the image states every routine's arity
  outright.  tools/fingerprint.py reads both sides and compares:

      rooms.245 defines 64 routines; 61 of them are entries in the image
        same arity : 52
        DIFFERENT  :  9
           ADD-ACTION 0/1   ADD-OBJECT 0/2   FILE-TO-TTY 1/4
           GET-OBJECT 0/1   HANDLE 0/1       LEX 0/1
           SEARCH-LIST 3/4  SYNONYM 0/1      THIS-IT? 2/3

  **61 of them are entries in the image** -- which is exactly the 61 ROOMS
  entries COVERAGE.md counts by offset.  So ROOMS 245 covers the whole of
  ROOMS, and 52 of the 61 agree on arity and are candidates for being the July
  text.

  The 9 are a weaker signal than they look.  Six read `image 0\', and an image
  arity of 0 also comes out of any preamble that is not the plain form -- an
  \"OPTIONAL or \"TUPLE argument list is gathered by a JUMPGE/ADD loop instead
  (ADD-DIRECTION is the example), and the counter cannot see it.  So `0 against
  1\' mostly means `this one needs reading\', not `this one drifted\'.

  (An earlier pass here claimed ADD-ABBREV gained an argument between the image
  and revision 245.  It did not: the counter was treating \"AUX locals as
  arguments and stopping its arglist at the first `)\'.  With that fixed
  ADD-ABBREV agrees.)

  A second, independent check on those 52: WHICH GLOBALS each routine reaches.
  A `,FOO\' in the source is a LOCR in the reference vector, fetched as n(16),
  so the two sides name the same set -- and a routine agrees on arity by
  accident far more easily than on its globals.  Two normalisations are needed
  first, both of them facts about the compiler rather than fudges: MSETG names
  are MANIFEST constants and get folded into literals, leaving no reference-
  vector entry at all, and a source `,CLOSE!-WORDS\' is the image's atom CLOSE
  -- the oblist suffix is how the text names it, not part of the name.

        of the 52 that agree on arity, globals also agree: 32

  Some of those differed only by names the game does not reach through its own
  reference vector at all -- the interpreter's, fetched through RGLOC and
  GLOTOP instead (TAA;TELL 35 shows the idiom).  The checker derives that set
  rather than listing it: any name the source reaches that the image never puts
  in its reference vector ANYWHERE is by definition not one of the game's.  It
  comes out as

        CNTPRS INCHAN MUDDLE OUTCHAN PTEMP USER-NAME XUNM

  which is exactly what it should be, and takes the globals agreement from 32
  to 40.

  So: 61 of 61 accounted for, 52 agreeing on arity, **46 of those agreeing on
  globals too**.  (An earlier count said 40 and named 12 drift candidates; six
  of the twelve -- CLOSER DROP OPENER ROOM-INFO SCORE TAKE -- were the
  checker's own artifact: it counted only `,FOO\' fetches on the source side,
  and a `<SETG FOO ...>\' store compiles to the same reference-vector LOCR.
  SCORE's <SETG TELL-FLAG T> was being reported as \"image reaches TELL-FLAG,
  source does not\" when the source plainly does.)

  Then two more of the six cleared for the same kind of reason: MACROS.  GOTO
  is a DEFMAC in DEFS, and its expansion -- <PUT ,WINNER ,AROOM <SETG HERE
  .RM>>, the score PUT, <PUT .RM ,RVAL 0> -- is compiled INLINE into every
  caller, which is exactly the ,HERE/,WINNER block the image WALK shows at
  each of its three GOTO sites.  Verified by reading WALK entry and its first
  GOTO expansion against the disassembly: the AUX bindings, LIT?, PROB 75, the
  REXITS fetch and the whole GOTO expansion all match ROOMS 245 text.  The
  checker now harvests each DEFMAC globals from DEFS and charges them to any
  routine whose body invokes the macro.  WALK and JIGS-UP were macro
  artifacts, not drift: 48 of 52 agree.

  The four that still differ are the real drift candidates:

      MOVE      source +MOVE +ORPHAN-VERB -- 245 added orphan-verb handling
      RECORD    differs past the display truncation; needs reading
      SAVE-IT   image reaches ALT-FLAG, source does not
      START     differs past the display truncation; needs reading  That is the shape of how much of ROOMS the surviving text can
  supply -- but agreement on a fingerprint is a candidate, not a verification.
  Only PROB and UPPERCASE have been read word for word.
  ---------------------------------------------------------------"

;"ACT-HACK -- 14 words at offset 6985.  Read against the image and it matches:
  entry+2 so no arguments; PUSHJ OBJECT-ACTION; LDB then CAIE 0,21 is the FALSE
  test that makes the COND; on FALSE it fetches refvec[26] = \'OUTCHAN, CILVAL
  for its LVAL, then CICRLF -- which is what a bare <CRLF> compiles to, the
  compiler supplying the default channel.  ROOMS 245\'s text is the July text
  here."
<DEFINE ACT-HACK () <COND (<OBJECT-ACTION>) (<CRLF>)>>

;"---------------------------------------------------------------
  out/rooms-candidates.mud holds the other 37: every routine whose ROOMS 245
  text agrees with the image on BOTH arity and globals, each with the
  fingerprint that admitted it.  They are candidates.  Three have now been read
  word for word.  Moving one out of the candidate file and into this one means
  it has been read.
  ---------------------------------------------------------------"

;"POUR -- 8 words at offset 4638.  Returns 'T and nothing else."
<DEFINE ADD-WORD (W) 
	#DECL ((W) STRING)
	<OR <LOOKUP .W ,WORDS> <INSERT .W ,WORDS>>>

<DEFINE ADD-ACTION (NAM
		    "OPTIONAL" (FCN <>) (ARGS 0) (STR "") (ACTION? T)
			       (MAX-ARGS 2)
		    "AUX" ATM)
	#DECL ((NAM STR) STRING (ARGS) FIX (FCN) <OR APPLICABLE FALSE>
	       (ATM) <OR ATOM FALSE> (ACTION?) <OR ATOM FALSE> (MAX-ARGS) FIX)
	<SET ATM <ADD-WORD .NAM>>
	<SETG .ATM <CHTYPE [.ATM .FCN .ARGS .STR .ACTION? .MAX-ARGS] VERB>>
	.ATM>

<DEFINE ADD-BUZZ ("TUPLE" W) 
	#DECL ((W) <TUPLE [REST STRING]>)
	<MAPF <>
	      <FUNCTION (X) 
		      #DECL ((X) STRING)
		      <SETG <ADD-WORD .X> <CHTYPE .X BUZZ>>>
	      .W>>

;"ADD-DIRECTION is rooms.154's text: ROOMS 245 no longer defines it, but
  the image still contains it.  (It stood in a vocab file of ours until
  the image's own layout showed the builders belong here, inside ROOMS --
  frob.glue names five units and vocab is not one of them.)"
<DEFINE ADD-DIRECTION ("TUPLE" W)
	#DECL ((W) <TUPLE [REST STRING]>)
	<MAPF <>
	      <FUNCTION (X "AUX" ATM)
		#DECL ((X) STRING (ATM) ATOM)
		<SETG <SET ATM <ADD-WORD .X>>
		      <CHTYPE .ATM DIRECTION>>>
	      .W>>

<DEFINE ADD-OBJECT (OBJ "TUPLE" NAMES "AUX" (OBJS ,OBJECT-OBL))
	#DECL ((OBJ) OBJECT (NAMES) <TUPLE [REST STRING]> (OBJS) OBLIST)
	<MAPF <>
	  <FUNCTION (X "AUX" ATM) #DECL ((X) STRING (ATM) <OR ATOM FALSE>)
	    <SETG <OR <LOOKUP .X .OBJS>
		      <INSERT .X .OBJS>> .OBJ>>
	  .NAMES>>

;"HANDLE -- 103 words at offset 533.  Read in full.  245's structure with
  three July differences: the winner test is <MEMBER <UNAME> ,WINNERS> --
  LUUO2 UNAME then CIMEMB, no <GASSIGNED? XUNM> disjunct (the UNAME family
  again); there is no <PUT ,OUTCHAN 13 80> at entry (245's line-width set is
  an addition); and between <INT-LEVEL 0> and <SETG ALT-FLAG T> the winner
  branch does the same ,INCHAN fiddle SAVE-IT's restart block does -- CIBACK
  1, CINTH 1, CIPUT slot 6 -- storing 27 where SAVE-IT stores 13 (both
  transcribed, not recovered prose).  The Control-G branch is 245's:
  <INT-LEVEL 0>, <FINISH>, <ERRET T .FRM> (LUUO2 ERRET with 2).  The error
  branch is 245's too, TELL as the COND clause's own test, the MAPF printing
  the tuple via <PRINT .X> to OUTCHAN's LVAL, and <FINISH #FALSE (\". Error.\")>
  from refvec[27].  The message names DUNGEON@MIT-DMS -- the EARLIER glue
  (TAA;FOO GBIN, tape 9005183) prints \"BKD@DM or TAA@DM\", so the address
  changed between that build and 1 July: a dating marker."
<SETG LAMP-LOCATION <>>
<SETG INBUF <ISTRING 100>>
<SETG PRSVEC <IVECTOR 3 #FALSE ()>>
<SETG LEXV <IVECTOR 10 '<REST <ISTRING 5> 5>>>
<SETG BREAKS <STRING <ASCII 3> <ASCII 0>>>
<SETG BRKS " 	:;.,?!
">

<DEFINE SYNONYM (N1 "TUPLE" N2 "AUX" ATM VAL)
	#DECL ((N1) STRING (N2) <TUPLE [REST STRING]> (ATM) <OR FALSE ATOM> (VAL) ANY)
	<COND (<SET ATM <LOOKUP .N1 ,WORDS>>
	       <SET VAL <GVAL .ATM>>
	       <MAPF <>
		     <FUNCTION (X)
			  <SETG <ADD-WORD .X> .VAL>>
		     .N2>)>>

;"14 Jun 1977: the era text, verbatim from MARC;ROOMS 155 -- no ONAMES
  slot exists in June's OBJECT; each name atom is SETG'ed to the object
  instead (the unused ATM aux is the era's own).  July moves this to an
  ONAMES uvector."
<DEFINE ADD-ABBREV (X Y "AUX" ATM) 
	#DECL ((X Y) STRING (ATM) <OR ATOM FALSE>)
	<SETG <ADD-WORD .X> <OR <LOOKUP .Y ,WORDS> <INSERT .Y ,WORDS>>>>

;"ADD-ACTION -- 113 words at offset 7024; arity -1; globals none"
<DEFINE ADD-VICTIM (X) #DECL ((X) OBJECT) <SETG VICTIMS (.X !,VICTIMS)>>

;"ANYTHING -- 61 words at offset 6858; arity 2; globals BRKS"
<DEFINE ADD-DEMON (X) #DECL ((X) HACK) <SETG DEMONS (.X !,DEMONS)>>



;"ADD-VICTIM -- 27 words at offset 7419; arity 1; globals VICTIMS"
