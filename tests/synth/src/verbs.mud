;"SPELUNK's verbs and the command loop.

  The loop reads a LINE one CHARACTER at a time (READCHR, as the era editor
  path does), splits it on spaces, and PARSEs each word to an ATOM whose
  associations say what it is -- verb, direction, or object.  Two-word
  grammar: VERB [NOUN].  A turn ends with the lamp demon tick, the era
  CLOCKER shape: a counter the world decrements, with consequences at
  thresholds.  <BLESS> is the ASSEMBLED RSUBR (speak.3), standing where
  TELL stood: machine code on the output path, called every SAY."

<DEFINE SAY ("TUPLE" STRS)
	#DECL ((STRS) TUPLE)
	<BLESS>
	<MAPF <> <FUNCTION (S) <PRINC .S>> .STRS>
	<CRLF>>

<DEFINE DARK? ()
	<AND <MEMQ ,HERE '(CELLAR GROTTO VAULT)> <NOT ,LIT>>>

<DEFINE V-LOOK ("OPTIONAL" (OBJ <>))
	<COND (<DARK?> <SAY "It is pitch dark. You cannot see a thing.">)
	      (T <SAY <RDESC <GVAL ,HERE>>>
		 <MAPF <> <FUNCTION (O) #DECL ((O) OBJECT)
			<SAY "There is a " <ODESC .O> " here.">>
		       <ROBJS <GVAL ,HERE>>>)>>

<DEFINE V-GO ("OPTIONAL" (DIR <>))
	<COND (<NOT .DIR> <SAY "Go where?">)
	      (<SET X <XFIND .DIR <REXITS <GVAL ,HERE>>>>
	       <COND (<AND <==? .X VAULT> ,DOOR-LOCKED>
		      <SAY "The iron door is locked.">)
		     (T <SETG HERE .X> <V-LOOK>)>)
	      (T <SAY "You can't go that way.">)>>

<DEFINE XFIND (DIR EXITS)
	#DECL ((DIR) ATOM (EXITS) LIST)
	<REPEAT ((L .EXITS))
		<COND (<EMPTY? .L> <RETURN <>>)
		      (<==? <1 <1 .L>> .DIR> <RETURN <2 <1 .L>>>)>
		<SET L <REST .L>>>>

<DEFINE V-TAKE ("OPTIONAL" (NAME <>))
	<COND (<NOT .NAME> <SAY "Take what?">)
	      (<DARK?> <SAY "It is too dark to find anything.">)
	      (<NOT <OBJ-HERE? .NAME>> <SAY "I see no " <SPNAME .NAME> " here.">)
	      (T <SET O <GVAL .NAME>>
		 <COND (<==? <OHOME .O> WINNER> <SAY "You already have it.">)
		       (<NOT <FLAG? .O TAKEABLE>> <SAY "You can't take that.">)
		       (T <PUT <GVAL <OHOME .O>> 4
			       <SPLICE-OUT .O <ROBJS <GVAL <OHOME .O>>>>>
			  <PUT .O 3 WINNER>
			  <AND <FLAG? .O TREASURE>
			       <SETG SCORE <+ ,SCORE 15>>>
			  <SAY "Taken.">)>)>>

<DEFINE SPLICE-OUT (O L)
	#DECL ((O) OBJECT (L) LIST)
	<COND (<EMPTY? .L> .L)
	      (<==? <1 .L> .O> <REST .L>)
	      (T (<1 .L> !<SPLICE-OUT .O <REST .L>>))>>

<DEFINE V-DROP ("OPTIONAL" (NAME <>))
	<COND (<NOT .NAME> <SAY "Drop what?">)
	      (<OR <NOT <GASSIGNED? .NAME>>
		   <N==? <OHOME <GVAL .NAME>> WINNER>>
	       <SAY "You aren't carrying that.">)
	      (T <SET O <GVAL .NAME>>
		 <PUT .O 3 ,HERE>
		 <PUT <GVAL ,HERE> 4 <PREPEND .O <ROBJS <GVAL ,HERE>>>>
		 <SAY "Dropped.">)>>

<DEFINE V-LIGHT ("OPTIONAL" (NAME <>))
	<COND (<OR <NOT <GASSIGNED? LAMP>>
		   <N==? <OHOME ,LAMP> WINNER>>
	       <SAY "You have no light to light.">)
	      (<0? ,LAMP-FUEL> <SAY "The lamp is spent.">)
	      (T <SETG LIT T> <SAY "The lamp glows warmly.">)>>

<DEFINE V-UNLOCK ("OPTIONAL" (NAME <>))
	<COND (<N==? ,HERE GROTTO> <SAY "There is nothing to unlock here.">)
	      (<OR <NOT <GASSIGNED? KEY>> <N==? <OHOME ,KEY> WINNER>>
	       <SAY "You need the key.">)
	      (<NOT ,DOOR-LOCKED> <SAY "It is already unlocked.">)
	      (T <SETG DOOR-LOCKED <>>
		 <SETG SCORE <+ ,SCORE 10>>
		 <SAY "The iron door swings open.">)>>

<DEFINE V-OPEN ("OPTIONAL" (NAME <>))
	<COND (<OR <N==? ,HERE VAULT> <N==? .NAME CHEST>>
	       <SAY "You can't open that.">)
	      (,CHEST-OPEN <SAY "It is already open.">)
	      (T <SETG CHEST-OPEN T>
		 <PUT ,COIN 3 VAULT>
		 <PUT <GVAL VAULT> 4 <PREPEND ,COIN <ROBJS <GVAL VAULT>>>>
		 <SAY "The chest creaks open. A gold coin gleams inside.">)>>

<DEFINE V-INV ("OPTIONAL" (X <>))
	<SAY "You are carrying:">
	<MAPF <> <FUNCTION (NAME) #DECL ((NAME) ATOM)
		<AND <GASSIGNED? .NAME>
		     <==? <OHOME <GVAL .NAME>> WINNER>
		     <SAY "  a " <ODESC <GVAL .NAME>>>>>
	      (LAMP KEY COIN)>>

<DEFINE V-SCORE ("OPTIONAL" (X <>))
	<SAY "Your score is " <UNPARSE ,SCORE> " of a possible "
	     <UNPARSE ,SCORE-MAX> ", in " <UNPARSE ,MOVES> " moves.">>

<DEFINE V-WAIT ("OPTIONAL" (X <>)) <SAY "Time passes.">>

<DEFINE V-QUIT ("OPTIONAL" (X <>))
	<V-SCORE>
	<SAY <COND (<==? ,SCORE ,SCORE-MAX> "That gives you the rank of Spelunker First Class.")
		   (T "That gives you the rank of Tourist.")>>
	<SAY "Do you wish to leave the game?">
	<QUIT>>

<DEFINE LAMP-DEMON ()
	<COND (<AND ,LIT <G? ,LAMP-FUEL 0>>
	       <SETG LAMP-FUEL <- ,LAMP-FUEL 1>>
	       <COND (<==? ,LAMP-FUEL 5> <SAY "The lamp is flickering.">)
		     (<0? ,LAMP-FUEL> <SETG LIT <>>
				      <SAY "The lamp goes out.">)>)>>

<DEFINE READ-LINE ()
	;"a line, one TYI at a time -- the immediate-character read (ch11.8.3),
	  which is the path scripted input arrives on; end of input is <> so
	  RDCOM can stop instead of spinning on empty lines forever"
	<REPEAT ((BUF "") C)
		#DECL ((BUF) STRING)
		<SET C <TYI .INCHAN>>
		<COND (<NOT <TYPE? .C CHARACTER>> <RETURN <>>)
		      (<==? <ASCII .C> 10> <RETURN .BUF>)
		      (T <SET BUF <STRING .BUF <STRING .C>>>)>>>

<DEFINE SPLIT (LINE)
	#DECL ((LINE) STRING)
	<REPEAT ((WORDS ()) (W "") (S .LINE))
		#DECL ((WORDS) LIST (W S) STRING)
		<COND (<EMPTY? .S>
		       <AND <NOT <EMPTY? .W>> <SET WORDS (!.WORDS <PARSE .W>)>>
		       <RETURN .WORDS>)>
		<COND (<==? <1 .S> !\ >
		       <AND <NOT <EMPTY? .W>> <SET WORDS (!.WORDS <PARSE .W>)>>
		       <SET W "">)
		      (T <SET W <STRING .W <STRING <1 .S>>>>)>
		<SET S <REST .S>>>>

<DEFINE DISPATCH (WORDS)
	#DECL ((WORDS) LIST)
	<COND (<EMPTY? .WORDS> <SAY "I beg your pardon?">)
	      (T <SET W <1 .WORDS>>
		 <AND <SET SYN <GETPROP .W DIRSYN>> <SET W .SYN>>
		 <COND (<GETPROP .W DIR>
			<V-GO .W>)
		       (<SET V <GETPROP .W VERB>>
			<SET ARG <COND (<G? <LENGTH .WORDS> 1>
					<SET A2 <2 .WORDS>>
					<AND <SET SYN <GETPROP .A2 DIRSYN>>
					     <SET A2 .SYN>>
					.A2)
				       (T <>)>>
			<APPLY <GVAL .V> .ARG>)
		       (T <SAY "I don't know the word \"" <SPNAME .W> "\".">)>)>>

<DEFINE RDCOM ()
	<REPEAT ()
		<PRINC ">">
		<SET LINE <READ-LINE>>
		<COND (<NOT .LINE> <RETURN T>)>
		<SETG MOVES <+ ,MOVES 1>>
		<DISPATCH <SPLIT .LINE>>
		<LAMP-DEMON>>>

<DEFINE START ()
	<SAY "Welcome to SPELUNK, the five-room proving ground.">
	<AND <TYPE? <BLESS T> ATOM> <SAY "(machine code answers)">>
	<V-LOOK>>
