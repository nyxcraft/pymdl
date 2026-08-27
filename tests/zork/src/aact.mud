

<DEFINE EAST-HOUSE ("AUX" (WIN ,WINNER) (RM <AROOM .WIN>) (PRSVEC ,PRSVEC)
		    	  (PRSACT <1 .PRSVEC>))
    ;"Every channel reference in the image is a CILVAL of 'OUTCHAN --
      the free variable, as in LIVING-ROOM -- and there is no CH binding.
      14 Jun image (104 words at 14455): binds RM = <AROOM .WIN> (ROOM
      typeword pair off WIN slot 1 in the preamble), and the second arm
      is <SYNTAX OPEN!-WORDS WINDO!-OBJECTS> -> TELL -> the COND-OPEN WEST expansion
      (CSETG on <1 <2 <MEMQ WEST <REXITS .RM>>>>, the inline atom-MEMQ
      walk at 14562-14570).  Trailing (T) clause: the epilogue forces
      the return type to ATOM, so every path returns an atom."
    #DECL ((PRSVEC) VECTOR (WIN) ADV (RM) ROOM (PRSACT) VERB)
    <COND (<==? .PRSACT ,LOOK!-WORDS>
	   <PRINC 
"
You are behind the white house.  In one corner of the house there
is a small window which is " .OUTCHAN>
	   <COND (,KITCHEN-WINDOW!-FLAG <PRINC "open." .OUTCHAN>)
		 (<PRINC "slightly ajar." .OUTCHAN>)>
	   <CRLF .OUTCHAN>)
	  (<SYNTAX OPEN!-WORDS WINDO!-OBJECTS>
	   <TELL "After great effort, the window opens enough for you to enter.">
	   <COND-OPEN WEST!-WORDS .RM>)
	  (T)>>

;"Same again: three CPCSTR and a CICRLF to ,OUTCHAN, not TELL.  December
  rewrapped the lines; July's is the wrapping the image carries."
<DEFINE KITCHEN ("AUX" (WIN ,WINNER) (PRSVEC ,PRSVEC)
		    	  (PRSACT <1 .PRSVEC>))
    ;"Every channel reference in the image is a CILVAL of 'OUTCHAN --
      the free variable, as in LIVING-ROOM -- and there is no CH binding."
    #DECL ((PRSVEC) VECTOR (WIN) ADV (PRSACT) VERB)
    <COND (<==? .PRSACT ,LOOK!-WORDS>
	   <PRINC
"You are in the kitchen of the white house.  A table seems to have been
used recently for the preparation of food.  A passage leads to the west
and a dark staircase can be seen leading upward.  To the east is a small
window  which is " .OUTCHAN>
	   <COND (,KITCHEN-WINDOW!-FLAG <PRINC "open." .OUTCHAN>)
		 (<PRINC "slightly ajar." .OUTCHAN>)>
	   <CRLF .OUTCHAN>)
	  (T)>>

;"December says the trap door `crashes shut, and'; July says `crashes shut
  behind you, and'.  December also has an OTOUCH? guard July's references do
  not reach for."
<DEFINE GLACIER-ROOM ("AUX" (PRSACT <1 ,PRSVEC>))
    #DECL ((PRSACT) VERB)
    <COND (<==? .PRSACT ,LOOK!-WORDS>
	   <COND (,GLACIER-FLAG!-FLAG
		  <TELL ,GLADESC>
		  <TELL "There is a large passageway leading westward." <>>)
		 (<TELL ,GLADESC>)>)>>

;"December says `destroy it'; July says `destroy the mirror'."
<DEFINE TROPHY-CASE ("AUX" (PRSACT <1 ,PRSVEC>))
    #DECL ((PRSACT) VERB)
    <COND (<==? .PRSACT ,TAKE!-WORDS>
	   <TELL
"The trophy case is securely fastened to the wall (perhaps to foil any
attempt by robbers to remove it).">)>>

<DEFINE GLACIER ("AUX" TR)
    ;"The image binds nothing but TR (a typed OBJECT prefill pair in the
      prologue, plus two untyped compiler temp pairs): ,PRSVEC is read
      inline at each use, and <1 ,PRSVEC> is recomputed for the TAKE
      test rather than held."
    #DECL ((TR) OBJECT)
    <COND (<==? <VNAME <1 ,PRSVEC>> THROW!-WORDS>
	   <COND (<==? <2 ,PRSVEC> <SET TR <FIND-OBJ "TORCH">>>
		  <TELL 
"The torch hits the glacier and explodes into a great ball of flame,
devouring the glacier.  The water from the melting glacier rushes
downstream, carrying the torch with it.  In the place of the glacier,
there is a passageway leading west.">
		  <REMOVE-OBJECT <FIND-OBJ "GLACI"> ,HERE>
		  <REMOVE-OBJECT .TR ,HERE>
		  ;"The image stops here: no ODESC2, no ODESC1, no OLIGHT?
		    put.  The draft had the torch burn out as it washed
		    downstream; the era simply moved it, still burning."
		  <INSERT-OBJECT .TR <FIND-ROOM "STREA">>
		  <SETG GLACIER-FLAG!-FLAG T>)
		 ;"The else returns FALSE via AND -- the image LDB/CAIN-tests
		   TELL's result (short-circuit) rather than just building a
		   FALSE, which is <AND <TELL ...> <>>, not (<TELL ...> <>)."
		 (<AND <TELL
"The glacier is unmoved by your ridiculous attempt."> <>>)>)
	  ;"Second arm is TAKE (full-verb compare against ,TAKE, unlike the
	    VNAME-atom compare THROW uses), answering with a random yuk --
	    the inlined RANDOM/MOD/NTH with ,YUKS read twice is PICK-ONE's
	    DEFMAC expansion.  No MELT arm in the 14 Jun image (no melt
	    string in the pool)."
	  (<==? <1 ,PRSVEC> ,TAKE!-WORDS>
	   <TELL <PICK-ONE ,YUKS>>)>>

;"By December the troll fights, is disarmed, cowers, and survives the knife.
  July's verbs are THROW, TAKE, MOVE and MUNG only, and its knife kills him --
  `develops an internal hemorrhage'.  The PROB is the coin-toss between eating
  the knife and throwing it back."
<DEFINE RESERVOIR-SOUTH ("AUX" (PRSACT <1 ,PRSVEC>)) 
	#DECL ((PRSACT) VERB)
	<COND (<==? .PRSACT ,LOOK!-WORDS>
	       <COND (,LOW-TIDE!-FLAG
		      <TELL 
"You are in the south end of a large cavernous room which was formerly
a reservoir.">
		      <TELL ,RESDESC <>>)
		     (<TELL "You are at the south end of a large reservoir.">)>
	       <TELL 
"There is a western exit, a passageway south, and a steep pathway
climbing up along the edge of a cliff." <>>)>>

<DEFINE RESERVOIR-NORTH ("AUX" (PRSACT <1 ,PRSVEC>)) 
	#DECL ((PRSACT) VERB)
	<COND (<==? .PRSACT ,LOOK!-WORDS>
	       <COND (,LOW-TIDE!-FLAG
		      <TELL 
"You are in the north end of a large cavernous room which was formerly
a reservoir.">
		      <TELL ,RESDESC <>>)
		     (<TELL "You are at the north end of a large reservoir.">)>
	       <TELL "There is a tunnel leaving the room to the north." <>>)>>

;"July does not call TELL here at all: its operations are three CPCSTR and one
  CICRLF, straight to ,OUTCHAN -- which is why OUTCHAN is among its references.
  December had moved it to TELL.  July's description also opens with a newline."
<DEFINE LIVING-ROOM ("AUX" TC (WIN ,WINNER) (RM <AROOM .WIN>)
			   (PRSVEC ,PRSVEC)
			   (PRSACT <1 .PRSVEC>) (PRSO <2 .PRSVEC>))
	;"The image's preamble: two unassigned zero pairs (TC plus one
	  compiler temp), WIN, then (RM <AROOM .WIN>) pushed with the ROOM
	  typeword, PRSVEC, PRSACT, PRSO -- and NO CH binding: the .OUTCHAN
	  reads compile to CILVAL, a free variable found dynamically in the
	  caller.  The rug state is the RUG object's ORAND slot (read once,
	  kept in a register across the era's merged re-dispatch at 15644 --
	  no RUG? variable is ever stored); the trap-door state machine
	  lives in LROOM's RVARS slot: 0 = rug in place, 1 = rug moved.
	  (12 Jun image: 252 words at 14713.)  The OPEN DOOR guard is <1? <RVARS .RM>>: the pool constant
	  201400000000 is the PDP-10 float 1.0 and the CAIE 2/CAIN 1 pair
	  is 1?'s FIX-or-FLOAT typecheck, NOT a ==2-or-==1 disjunction.
	  The DROP arm sets no OCAN: the image goes straight from the
	  OCONTENTS store to the TELL."
	#DECL ((PRSVEC) VECTOR (WIN) ADV (RM) ROOM
	       (PRSACT) VERB (PRSO) ANY)
	<COND (<==? .PRSACT ,LOOK!-WORDS>
	       <COND (,MAGIC-FLAG!-FLAG
		      <PRINC 
"
You are in the living room.  There is a door to the east.  To the west
is a cyclops-shaped hole in an old wooden door, above which is some
strange gothic lettering " .OUTCHAN>)
		     (<PRINC 
"
You are in the living room.  There is a door to the east, a wooden door
with strange gothic lettering to the west, which appears to be nailed
shut, " .OUTCHAN>)>
	       <COND (<ORAND <FIND-OBJ "RUG">>
		      <COND (,TRAP-DOOR!-FLAG
			     <PRINC
"and a rug lying on the floor beside an open trap-door." .OUTCHAN>)
			    (<PRINC
"and what appears to be a closed trap-door at your feet." .OUTCHAN>)>)
		     (,TRAP-DOOR!-FLAG
		      <PRINC "and an open trap-door at your feet." .OUTCHAN>)
		     (<PRINC 
"and a large oriental rug in the center of the room." .OUTCHAN>)>
	       <CRLF .OUTCHAN>)
	      (<SYNTAX MOVE!-WORDS RUG!-OBJECTS>
	       <COND (<0? <RVARS .RM>>
		      <TELL
"With the rug removed, the dusty cover of a closed trap-door appears.">
		      <PUT .RM ,RVARS 1>)>)
	      (<AND <1? <RVARS .RM>> <SYNTAX OPEN!-WORDS DOOR!-OBJECTS>>
	       <TELL
"The door reluctantly opens to reveal a rickety staircase descending
into darkness.">
	       <COND-OPEN DOWN!-WORDS .RM>)
	      ;"12 Jun: the DROP guard has no MEMQ-in-room conjunct -- the
		16-word spill+CIMEMQ block is a 12->14 Jun insertion."
	      (<==? .PRSACT ,DROP!-WORDS>
	       <COND (<AND <TYPE? .PRSO OBJECT>
			   <G? <OTVAL .PRSO> 0>>
		      <REMOVE-OBJECT .PRSO ,HERE>
		      <PUT <SET TC <FIND-OBJ "TROPH">> ,OCONTENTS
			   (.PRSO !<OCONTENTS .TC>)>
		      <TELL "The trophy case accepts another contribution.">)>)>>

;"---- thirteenth batch ----"

;"Exact: two GOTOs is six PUTs and two PLUSes, which is what its operations
  show, and the four FIND-ROOMs each appear twice through the macro."
<DEFINE CLEARING ("AUX" (PRSACT <1 ,PRSVEC>) (RM ,HERE))
  ;"14 Jun image (94 words at 16153) -- NOT the July structure the
    earlier comment here described (that read was of July's 104 words
    at 23215, which works on the grating's OVIS bit).  June tracks the
    reveal in the room's RVARS counter: LOOK's second remark fires on
    <NOT <0? <RVARS .RM>>>, and TAKE-with-leaves-in-hand prints the
    grating-appears line and does <PUT .RM ,RVARS 1> (typed FIX store
    into slot 9 at 16275-16301).  No GRATE binding, no OVIS/TRO.  Both
    grating remarks are two-argument TELLs sharing one join.  The
    leaves are tested by possession: <MEMQ <FIND-OBJ \"LEAVE\">
    <AOBJS ,WINNER>>, the FIND-OBJ result spilled to the compiler temp
    pair across the AOBJS fetch."
  #DECL ((PRSACT) VERB (RM) ROOM)
  <COND (<==? .PRSACT ,LOOK!-WORDS>
	 <TELL 
"You are in a clearing, with a forest surrounding you on the west
and south.">
	 <COND (,KEY-FLAG!-FLAG
		<TELL "There is an open grating, descending into darkness."
		      <>>)
	       (<NOT <0? <RVARS .RM>>>
		<TELL "There is a grating securely fastened into the ground."
		      <>>)>)
	(<==? .PRSACT ,TAKE!-WORDS>
	 <COND (<MEMQ <FIND-OBJ "LEAVE"> <AOBJS ,WINNER>>
		<COND (<0? <RVARS .RM>>
		       <TELL "A grating appears on the ground.">
		       <PUT .RM ,RVARS 1>)>)>)>>

<DEFINE CELLAR ("AUX" (WIN ,WINNER) (PRSACT <1 ,PRSVEC>))
  #DECL ((WIN) ADV (PRSACT) VERB)
  <COND (<==? .PRSACT ,LOOK!-WORDS>
	 <TELL 
"You are in a dark and damp cellar with a narrow passageway leading
east, and a crawlway to the south.  On the west is the bottom of a steep
metal ramp which is unclimbable.">)
	(<AND <==? <VNAME .PRSACT> WALK-IN!-WORDS>
	      ,TRAP-DOOR!-FLAG>
	 <SETG TRAP-DOOR!-FLAG <>>
	 <TELL 
"The trap door crashes shut behind you, and you hear someone barring it." <>>)>>

;"One of the two the name search called lost.  December calls it
  CHIMNEY-FUNCTION, under the same comment June's foo.gbin puts over
  STUDIO-FUNCTION.  July is 44 words with one FIND-OBJ, ,WINNER and
  ,LIGHT-LOAD -- December's first clause and nothing after it."
<DEFINE STUDIO-FUNCTION ("AUX" (WINNER ,WINNER) (AOBJS <AOBJS .WINNER>))
  #DECL ((WINNER) ADV (AOBJS) <LIST [REST OBJECT]>)
  <COND (<AND <L=? <LENGTH .AOBJS> 2>
	      <MEMQ <FIND-OBJ "LAMP"> .AOBJS>>
	 <SETG LIGHT-LOAD!-FLAG T>)>>

;"---- fourth batch ----"

;"December's dam has paths north, SOUTH, east and down, a `control panel' and
  five TELL sites.  July has four TELLs for five strings -- so the tide branch
  chooses a string rather than choosing a TELL -- no south path, and a panel
  that is `below you'."
<DEFINE RUG ("AUX" OBJ (PRSVEC ,PRSVEC))
   ;"Word-level read of the image's 87 words (023532): PRSVEC is the only
     binding -- <1 .PRSVEC> is fetched directly at each verb test and the
     rug is FIND-OBJed where it is needed -- and the moving arm TELLs
     first, then reveals the door and marks the rug's ORAND."
   #DECL ((PRSVEC) VECTOR (OBJ) OBJECT)
   <COND (<==? <1 .PRSVEC> ,MOVE!-WORDS>
	  <COND (<ORAND <SET OBJ <FIND-OBJ "RUG">>>
		 <TELL
"Having lifted the carpet previously, you find it impossible to move
it again.">)
		;"015654-015670, read again: refvec[215] is ONE line -- the
		  'dusty cover of a closed trap-door' sentence is July's --
		  there is no DOOR reference anywhere in this routine, so no
		  TRO reveals it, and the TELL is the clause's PREDICATE: its
		  value is truth-tested at 015657 (LDB, CAIN 0,21, JRST past
		  the PUT) before the ORAND mark is written."
		(<TELL
"With a great effort, the carpet is moved to one side of the room.">
		 <PUT .OBJ ,ORAND T>)>)
	 (<==? <1 .PRSVEC> ,TAKE!-WORDS>
	  <TELL
"The carpet is extremely heavy and cannot be carried.">)>>



;"December's lamp is on the CLOCK system and its broken twin is BLAMP; July's
  is BROKE, and July tracks ,LAMP-LOCATION across DROP and TAKE, which December
  no longer does."
<DEFINE SKELETON ("AUX" (RM <AROOM ,WINNER>) (LLD <FIND-ROOM "LLD2">))
   ;"Word-level read of the image's 172 words (023662): there is no L
     accumulator and no WIN binding -- each cursed object is spliced out
     and consed straight onto the Land of the Living Dead's ROBJS as it is
     found -- and the room is swept BEFORE the inventory.  The guard is
     <NOT <0? <OTVAL .X>>> (SKIPE on the slot) with <NOT <OCAN .X>>: a
     valuable already inside a container is spared.  The room loop's X is
     DECLed OBJECT (direct slot fetches); the inventory loop's is not
     (generic CINTH)."
   #DECL ((RM LLD) ROOM)
   <TELL 
"A ghost appears in the room and is appalled at your having desecrated
the remains of the skeleton.  He casts a curse on all of your valuables
and orders them banished to the Land of the Living Dead.  The ghost
leaves, muttering obscenities.">
   <MAPF <>
	 <FUNCTION (X) #DECL ((X) OBJECT)
	   <COND (<AND <NOT <0? <OTVAL .X>>> <NOT <OCAN .X>>>
		  <PUT .RM ,ROBJS <SPLICE-OUT .X <ROBJS .RM>>>
		  <PUT .LLD ,ROBJS (.X !<ROBJS .LLD>)>)>>
	 <ROBJS .RM>>
   <MAPF <>
	 <FUNCTION (X)
	   <COND (<AND <NOT <0? <OTVAL .X>>> <NOT <OCAN .X>>>
		  <PUT ,WINNER ,AOBJS <SPLICE-OUT .X <AOBJS ,WINNER>>>
		  <PUT .LLD ,ROBJS (.X !<ROBJS .LLD>)>)>>
	 <AOBJS ,WINNER>>
   T>

;"December also checks whether the room is still lit afterwards and clears a
  FLAMEBIT; July does neither -- it has no LIT? among its calls."
<DEFINE TROLL ("AUX" X TR (PV ,PRSVEC) (WIN ,WINNER)
		     (RM <AROOM .WIN>))
	;"Word-level read: the guard is throwing AT the troll -- <==? <3 .PV>
	  <SET TR <FIND-OBJ \"TROLL\">>>.  The knife kills outright if the
	  troll fails <PROB 80> -- the literal is 0o120, and there is no
	  sated flag in THIS image -- and the kill REMOVEs him from
	  <AROOM .WIN>; anything else thrown is eaten and REMOVEd from the
	  room, where the throw left it."
	#DECL ((PV) VECTOR (WIN) ADV (RM) ROOM (X) ANY
	       (TR) OBJECT)
	;"No PA local: the image pushes five pairs, not six, and <1 .PV>
	  is never stored -- 016374 loads it once into AC3/4/5 and every
	  later arm compares against AC3 (CAMN 3,...), so the verb is a
	  common subexpression the compiler kept in registers, not a
	  binding.  June-14 pushes the extra pair; June-12 does not."
	<COND (<AND <==? <1 .PV> ,THROW!-WORDS>
		    <==? <3 .PV> <SET TR <FIND-OBJ "TROLL">>>>
	       <COND (<==? <2 .PV> <FIND-OBJ "KNIFE">>
		      ;"No ORAND here: 016272 goes straight into <PROB 80> (the
		        literal at 016444 is 0o120) with nothing loaded or tested
		        before it.  June-14 DOES have the flag -- its 017136-017141
		        loads a slot, tests it for FALSE and skips the PROB -- so
		        the troll only starts remembering between the 12th and the
		        14th.  The PUT that set it is gone from the arm below for
		        the same reason."
		      <COND (<PROB 80>
			     <TELL
"The troll eats the knife and develops an internal hemorrhage.  He
disappears along with his axe, and the way is clear.  The bloody knife
remains behind.">
			     <SETG TROLL-FLAG!-FLAG T>
			     <REMOVE-OBJECT .TR .RM>)
			    (ELSE
			     <TELL
"The troll catches the knife, and being for the moment sated, throws it
back. Fortunately, the troll has poor control, and the knife falls to
the floor.">
			     )>)
		     (ELSE
		      <TELL
"The troll, whose tastes are not the most discriminating, gleefully
eats it.">
		      ;"016435-016437: LDB of the type field, CAIN 0,21
		        (type 21 = FALSE), JRST past the REMOVE -- a TRUTH
		        TEST of an already-frame-resident <2 .PV>, not a
		        type guard.  Neither <AND <2 .PV> ...> (165) nor
		        binding X at the KNIFE test (163) reproduces the
		        register/frame shape under November; the bare
		        REMOVE scores 166/169 and the three words stay
		        with the paper model."
		      <REMOVE-OBJECT <2 .PV> .RM>)>)
	      (<OR <==? <1 .PV> ,TAKE!-WORDS> <==? <1 .PV> ,MOVE!-WORDS>>
	       <TELL 
"The troll spits in your face, saying \"Better luck next time.\"">)
	      ;"DEAD ARM, faithfully.  016421 compares AC3 -- <1 .PV> from the one
	        load at 016374, never reloaded -- against the ATOM 'MUNG, with
	        016422 requiring type 47.  A VERB is never an ATOM, so the
	        laugh cannot happen: the era wrote the test against the verb
	        rather than its VNAME."
	      (<==? <1 .PV> MUNG!-WORDS>
	       <TELL
"The troll laughs at your puny gesture.">)>>

;"---- twelfth batch ----"

<DEFINE LANTERN ("AUX" (PV ,PRSVEC) (VERB <1 .PV>))
	;"14 Jun image (61 words at 17333): the smash string is
	  shattered-into-many-little-pieces -- the light-has-gone-out
	  line is later -- and the THROW arm does NOT swap in a BROKE
	  object: it zeroes the lamp's OLIGHT? fuel counter (CIPUT slot
	  12 octal = OLIGHT? 10, FIX 0).  No HERE binding: the DROP arm
	  copies the ,HERE global pair straight into ,LAMP-LOCATION
	  (global-to-global typed copy at 17400-17407)."
	#DECL ((PV) VECTOR (VERB) VERB)
	<COND (<==? .VERB ,THROW!-WORDS>
	       <TELL 
"The lamp has smashed into the floor and shattered
into many little pieces.">
	       <PUT <FIND-OBJ "LAMP"> ,OLIGHT? 0>)
	      (<==? <VNAME .VERB> DROP!-WORDS>
	       ;"Both of these end by returning FALSE in the image (MOVE
		 1,700021), not T: the lamp's action only RECORDS where the
		 lamp is, and must let TAKE and DROP get on with the move.
		 Returning T here made <APPLY-OBJECT> in TAKE claim the verb
		 was handled, so 'take lamp' silently did nothing."
	       <SETG LAMP-LOCATION ,HERE>
	       <>)
	      (<==? <VNAME .VERB> TAKE!-WORDS>
	       <SETG LAMP-LOCATION <>>)>>



;"---- seventh batch ----"

;"Exact: December's text, and July's three PUTs and one PLUS are precisely
  what the GOTO macro expands to."
<DEFINE MIRROR-ROOM ("AUX" (PRSACT <1 ,PRSVEC>))
	#DECL ((PRSACT) VERB)
	;"No <LIT? ,HERE> here: the image's MIRROR-ROOM never fetches ,HERE at
	  all (imgstr lists only ,PRSVEC, ,LOOK, ,MIRROR-MUNG and the two
	  strings), and the test costs ten words nothing in the image answers
	  for.  The lit check is the caller's business in this build."
	<COND (<==? .PRSACT ,LOOK!-WORDS>
	       <TELL 
"You are in a large square room with tall ceilings.  On the south wall
is an enormous mirror which fills the entire wall.  There are exits
on the other three sides of the room.">
	       <COND (,MIRROR-MUNG!-FLAG
		      <TELL
"Unfortunately, you have managed to destroy the mirror by your reckless
actions." <>>)>)>>

;"December's DOME-ROOM only looks; July's also catches the jump -- JIGS-UP and
  the atom JUMP are in its references, and the death message is its own."
<DEFINE MIRROR-MIRROR ("AUX" (PRSACT <1 ,PRSVEC>) RM1 RM2 L1)
	#DECL ((PRSACT) VERB (RM1 RM2) ROOM (L1) <LIST [REST OBJECT]>)
	<COND (<AND <NOT ,MIRROR-MUNG!-FLAG>
		    <==? <VNAME .PRSACT> RUB!-WORDS>>
	       <SET RM1 ,HERE>
	       <SET RM2
		 <COND (<==? .RM1 <FIND-ROOM "MIRR1">>
			<FIND-ROOM "MIRR2">)
		       (<FIND-ROOM "MIRR1">)>>
	       <SET L1 <ROBJS .RM1>>
	       <PUT .RM1 ,ROBJS <ROBJS .RM2>>
	       <PUT .RM2 ,ROBJS .L1>
	       <GOTO .RM2>
	       <TELL 
"There is a rumble from deep within the earth and the room shakes.">)
	      (<==? .PRSACT ,TAKE!-WORDS>
	       <TELL
"Nobody but a greedy surgeon would allow you to attempt that trick.">)
	      (<OR <==? <VNAME .PRSACT> MUNG!-WORDS>
		   <==? <VNAME .PRSACT> THROW!-WORDS>>
	       <COND (,MIRROR-MUNG!-FLAG <TELL "Haven't you done enough already.">)
	  (<SETG MIRROR-MUNG!-FLAG T>
	   <TELL "You have broken the mirror.  I hope you have a seven years supply of
good luck handy.">)>)>>

;"December kills you for trying the exorcism without the ghosts present;
  July has no JIGS-UP at all, and its gateway inscription is wrapped its own
  way."
<DEFINE CAROUSEL-ROOM ("AUX" (X 0) (PV ,PRSVEC) (W <2 .PV>)
			     (EX <REXITS ,HERE>))
	;"Word-level read: UP/DOWN/IN return T early; anything else WALKs
	  to a random exit -- <ANDB <RANDOM> 7>, not MOD -- through the
	  GOTO macro, whose three PUTs re-index the exit vector each time;
	  the 'Unfortunately' message is skipped for no-direction and for
	  OUT; ROOM-DESC always follows."
	#DECL ((X) FIX (PV) VECTOR (W) <OR ATOM FALSE OBJECT>
	       (EX) <VECTOR [REST ANY]>)
	<COND (<==? <1 .PV> ,WALK!-WORDS>
	       <COND (<OR <==? .W ,UP!-WORDS>
			  <==? .W ,DOWN!-WORDS>
			  <==? .W ,IN!-WORDS>>
		      T)
		     (ELSE
		      <SET X <* 2 <+ 1 <CHTYPE <ANDB <RANDOM> 7> FIX>>>>
		      <GOTO <CXROOM <NTH .EX .X>>>
		      <COND (<AND .W <NOT <==? .W ,OUT!-WORDS>>>
			     <TELL
"Unfortunately, it is impossible to tell which direction is which
in here." <>>)>
		      <ROOM-DESC>)>)>>

;"December ties the rope to a RAILI object and can say `The rope is already
  attached'; July has neither, and folds six messages into two TELL sites."
<DEFINE TORCH-ROOM ("AUX" (PRSACT <1 ,PRSVEC>))
 #DECL ((PRSACT) VERB)
 <COND (<==? .PRSACT ,LOOK!-WORDS>
	<TELL
"You are in a large room with a prominent doorway leading to a down
staircase. To the west is a narrow twisting tunnel.  Above you is
a large dome painted with scenes depicting elfen hacking rites.
Up around the edge of the dome (20 feet up) is a wooden railing.
In the center of this room there is a white marble pedestal.">
	<COND (,DOME-FLAG!-FLAG
	       <TELL
"A large piece of rope descends from the railing above, ending
some five feet above your head." <>>)>)>>

;"December has a third state, GRUNLOCK -- the grating unlocked but shut.  July
  has only KEY-FLAG, and two TELL sites for three strings, so the second one
  chooses."
<DEFINE DOME-ROOM ("AUX" X (PRSACT <1 ,PRSVEC>) (PRSO <2 ,PRSVEC>)
			(ROPE <FIND-OBJ "ROPE">) (HERE ,HERE) (WIN ,WINNER))
	;"June 14 1977: the rope logic later split into ROPE-FUNCTION still
	  lives here.  Word-level read of the image's 336 words (20332):
	  arms in order LOOK, TIE (else How?), UNTIE (else That-object),
	  WALK-EAST (climb to CRAW1 with score +2 and RVAL claim, else
	  You-are-tied), DROP (to TORCH room, TELL last), JUMP -> JIGS-UP."
	#DECL ((HERE) ROOM (WIN) ADV (ROPE) OBJECT (X) ANY (PRSACT) VERB)
	<COND (<==? .PRSACT ,LOOK!-WORDS>
	       <TELL 
"You are at the periphery of a large dome, which forms the ceiling
of another room below.  Protecting you from a precipitous drop is a
wooden railing which circles the dome.">
	       <COND (,DOME-FLAG!-FLAG
		      <TELL
"Hanging down from the railing is a rope which ends about ten feet from
the floor below." <>>)>)
	      (<==? <VNAME .PRSACT> TIE!-WORDS>
	       <COND (<==? .PRSO .ROPE>
		      <TELL
"The rope drops over the side and comes within five feet of the floor.">
		      <SETG DOME-FLAG!-FLAG T>
		      <PUT .WIN ,AOBJS <SPLICE-OUT .ROPE <AOBJS .WIN>>>
		      <INSERT-OBJECT .ROPE .HERE>)
		     (<TELL "How?">)>)
	      (<==? <VNAME .PRSACT> UNTIE!-WORDS>
	       <COND (<==? .PRSO .ROPE>
		      <COND (,DOME-FLAG!-FLAG
			     <SETG DOME-FLAG!-FLAG <>>
			     <TELL
"Although you tied it incorrectly, the rope becomes free.">)
			    (<TELL "It is not tied to anything.">)>)
		     (<TELL "That object is not tied to anything.">)>)
	      ;"EAST compares as a plain vocabulary ATOM (CAIE 47), not a
		DIRECTION; the climb is the GOTO macro verbatim -- three
		FIND-ROOMs (the macro triple-evaluates .RM), the ASCORE +
		RVAL add, RVAL reset to FIX 0, and the PROG's block-local
		temp pairs pushed and popped inside the arm."
	      (<AND <==? .PRSACT ,WALK!-WORDS> <==? .PRSO EAST!-WORDS>>
	       <COND (,DOME-FLAG!-FLAG
		      <TELL "You are tied to the railing.">)
		     (ELSE
		      <GOTO <FIND-ROOM "CRAW1">>)>)
	      ;"The DROP arm works on the ,HERE GLOBAL (refvec reads with the
		1373 offset) even though HERE is bound -- TIE's insert uses
		the binding, DROP does not.  Both conses re-push the ROPE
		pair, not PRSO."
	      (<AND <==? .PRSACT ,DROP!-WORDS> <==? .PRSO .ROPE>
		    <NOT ,DOME-FLAG!-FLAG>>
	       <REMOVE-OBJECT .ROPE ,HERE>
	       <INSERT-OBJECT .ROPE <FIND-ROOM "TORCH">>
	       <TELL "The rope drops gently to the floor below.">)
	      (<==? <VNAME .PRSACT> JUMP!-WORDS>
	       <JIGS-UP
"I'm afraid that the leap you attempted has done you in.">)>>





;"---- one of the seven, recovered under another name ----

  COFFIN is one of the routines December has nothing called; but it has
  COFFIN-CURE, which sets the same EGYPT-FLAG from whether you are carrying the
  coffin.  July's does it from the VERB instead -- its references are ,PRSVEC
  ,TAKE!-WORDS ,DROP!-WORDS ,EGYPT-FLAG and no calls at all, so it cannot be
  asking FIND-OBJ or MEMQ anything.  So the routine was not lost, it was
  refactored and renamed, and the scaffold says which way round July had it."
<DEFINE COFFIN ("AUX" (PRSACT <1 ,PRSVEC>))
    #DECL ((PRSACT) VERB)
    <COND (<==? .PRSACT ,TAKE!-WORDS> <SETG EGYPT-FLAG!-FLAG <>>)
	  (<==? .PRSACT ,DROP!-WORDS> <SETG EGYPT-FLAG!-FLAG T>)>
    <>>

;"---- third batch ----"

<DEFINE LLD-ROOM ("AUX" X Y (PV ,PRSVEC) (WIN ,WINNER) (WOBJ <AOBJS .WIN>)
			(CAND <FIND-OBJ "CANDL">))
	;"The image's preamble: two scratch slots, then PV, WIN, WOBJ, CAND
	  -- no PA binding; <1 .PV> is read inline at both verb tests."
	#DECL ((PV) VECTOR (WIN) ADV (WOBJ) <LIST [REST OBJECT]>
	       (CAND) OBJECT (X Y) ANY)
	<COND (<==? <1 .PV> ,LOOK!-WORDS>
	       <TELL 
"You are outside a large gateway, on which is inscribed
\"Abandon every hope, all ye who enter here.\"  The gate
is open; through it you can see a desolation, with a pile
of mangled corpses in one corner.  Thousands of voices,
lamenting some hideous fate, can be heard.">
	       <COND (<NOT ,LLD-FLAG!-FLAG>
		      <TELL 
"The way through the gate is barred by evil spirits, who
jeer at your attempts to pass.">)>)
	      (<==? <VNAME <1 .PV>> EXORC!-WORDS>
	       <COND (<AND <MEMQ <FIND-OBJ "BELL"> .WOBJ>
			   <MEMQ <FIND-OBJ "BOOK"> .WOBJ>
			   <MEMQ <SET CAND <FIND-OBJ "CANDL">> .WOBJ>
			   <G? <OLIGHT? .CAND> 0>>
		      <TELL
"There is a clap of thunder, and a voice echoes through the
cavern:  \"Begone, fiends!\"  The spirits, sensing the presence
of a greater power, flee through the walls.">
		      <REMOVE-OBJECT <FIND-OBJ "GHOST"> ,HERE>
		      <SETG LLD-FLAG!-FLAG T>)
		     (<TELL "You are not equipped for an exorcism.">)>)>>


;"---- eleventh batch ----"



;"December's ghost is appalled at the desecration of `a fellow adventurer';
  July's says `the skeleton'.  December robs you through ROB-ROOM and ROB-ADV;
  July calls neither -- two SPLICE-OUTs and one PUT, done in place."
<DEFINE GHOST-FUNCTION ("AUX" (PV ,PRSVEC) (G <FIND-OBJ "GHOST">))
  #DECL ((PV) VECTOR (G) OBJECT)
  <COND (<==? <3 .PV> .G>
	 <TELL "How can you attack a spirit with material objects?">
	 <>)
	(<==? <2 .PV> .G>
	 <TELL "You seem unable to affect these spirits.">)>>

<DEFINE MAZE-11 ("AUX" (PRSACT <1 ,PRSVEC>))
  #DECL ((PRSACT) VERB)
  ;"image words 21470-21532: the grate-unlock branch our draft lacked --
    SYNTAX OPEN GRATE, KEYS-in-hand MEMQ over <AOBJS ,WINNER> (generic
    CINTH slot 2), KEY-FLAG set, distributed TELLs

    A DELIBERATE DIVERGENCE, KEPT BY DECISION (26 Aug 2026).  THE FAULT IS
    THE OBLIST ON THIS LINE.  Isolated by calling <MAZE-11> directly in the
    image after <EPARSE [\"OPEN\" \"GRATE\"]>, which reproduces it in four
    lines:

        *ERROR* UNASSIGNED-VARIABLE GRATE!-WORDS GVAL

    In the image, GRATE!-WORDS is UNASSIGNED and GRATE!-OBJECTS holds
    #OBJECT [GRATE] -- GRATE reached the vocabulary through a bare
    ADD-WORD, which registers the word without SETGing it.  The era's
    MAZE-11 names the WORDS-oblist atom in this SYNTAX call and takes its
    GVAL, so `open grate' raises UNASSIGNED-VARIABLE, the game's own
    handler traps it, and the process dies :KILL.  We name
    GRATE!-OBJECTS, which is assigned, so ours opens the grating.  One
    oblist, one reference -- that is the whole difference.

    (An earlier note here claimed the divergence was a sign test at image
    word 20 against a type check of ours.  That was wrong: word 20 is
    JUMPGE in BOTH.  The only codegen difference in the whole routine is
    SKIPA-vs-second-JRST in the LOOK arm, which is semantically identical
    -- both compute <AND <==? ...> <TYPE? ...>>.)

    Observed end to end, not inferred: `open grate' opens
    the grating here and FAULTS in the image -- \"I'm sorry, you seem to
    have encountered an error in the program\" and the process dies.  The
    zork-player session established that our source opens it BOTH when the
    era compiler and GLUE build it and when pymdl interprets it, so the
    divergence is ours and not an artefact of interpretation: this
    reconstruction repairs a 1977 fault.

    The user's call is to KEEP THE REPAIR rather than reproduce the fault,
    so this tree does not reproduce the image at that word and MAZE-11
    stays 80/81 by design -- do not 'fix' it back.  What the era's own
    behaviour implies, and what we are NOT asserting in the source: in the
    12 June build the grating was unusable, which leaves the one-item
    chimney as the only way out of the dungeon."
  <COND (<SYNTAX OPEN!-WORDS GRATE!-OBJECTS>
	 <COND (<MEMQ <FIND-OBJ "KEYS"> <AOBJS ,WINNER>>
		<SETG KEY-FLAG!-FLAG T>
		<TELL "The grating lock opens to reveal trees above you.">)
	       (<TELL "With what?">)>)
	(<==? .PRSACT ,LOOK!-WORDS>
	 <TELL
"You are in a small room within the maze.  There are twisty passages
about.">
	 <COND (,KEY-FLAG!-FLAG
		<TELL "Above you is an open grating with sunlight pouring in from above.">)
	       (<TELL "Above you is a grating locked with a skull-and-crossbones lock.">)>)>>



<DEFINE TREASURE-ROOM ("AUX" (PV ,PRSVEC) (HACK <GET-DEMON "THIEF">))
  ;"Word-level read of the image's 103 words (026365).  The thief's loot
    does not just 'remain' -- it is spliced into the room, the same
    (!<HOBJS .HACK> !<ROBJS ,HERE>) idiom ROBBER-FUNCTION uses -- and
    HACTION is cleared LAST, after both messages.  Both messages are
    two-argument TELLs (the second argument is the CRLF flag)."
  #DECL ((PV) VECTOR (HACK) <OR FALSE HACK>)
  <COND (<AND .HACK
	      <HACTION .HACK>
	      <==? <VNAME <1 .PV>> WALK-IN!-WORDS>>
	 <TELL
"You hear a scream of anguish as you violate the robber's hideaway. 
Using passages unknown to you, he rushes to its defense, only to expire
on the threshold.  He and his bag dissolve.">
	 <COND (<EMPTY? <HOBJS .HACK>>
		<TELL "Alas, the robber was carrying nothing." <>>)
	       (ELSE
		<TELL
"The thief's ill-gotten gains remain, mingled with the dust that is his
only monument." <>>
		<PUT ,HERE ,ROBJS (!<HOBJS .HACK> !<ROBJS ,HERE>)>)>
	 <PUT .HACK ,HACTION <>>)>>



;"December has seven TELL sites; July has four, so the five state descriptions
  share one.  The wording is July's -- December rewrapped it."
<DEFINE TREAS () 
	<COND (<AND <==? <1 ,PRSVEC> ,TREAS!-WORDS>
		    <==? ,HERE <FIND-ROOM "TEMP1">>>
	       <GOTO <FIND-ROOM "TREAS">>
	       <ROOM-DESC>)
	      (<AND <==? <1 ,PRSVEC> ,TEMPL!-WORDS>
		    <==? ,HERE <FIND-ROOM "TREAS">>>
	       <GOTO <FIND-ROOM "TEMP1">>
	       <ROOM-DESC>)
	      (T <TELL "Nothing happens.">)>>

;"By December this is three routines -- CAROUSEL-ROOM, CAROUSEL-EXIT and
  CAROUSEL-OUT -- and the message is `impossible to tell directions in here'.
  July has one routine and says `impossible to tell which direction is which'.
  Its three CERR2s are not placed."
<DEFINE PRAYER () 
  <COND (<AND <==? ,HERE <FIND-ROOM "TEMP2">>
	      <GOTO <FIND-ROOM "FORE1">>>
	 <ROOM-DESC>)
	(<TELL
"If you pray enough, your prayers may be answered.">)>>

;"December's grating object is GRAT1 and its leaves can also be BURNed and
  MOVEd; July's is GRATE and only TAKE is among its verbs."
<DEFINE DAM-ROOM ("AUX" X (PRSACT <1 ,PRSVEC>) (PRSO <2 ,PRSVEC>))
	;"June 14 1977: the dam-bolt logic later split into DAM-FUNCTION is
	  still inline here.  Word-level read of the image's 207 words
	  (22453): LOOK arm with <TELL <COND ,LOW-TIDE!-FLAG>> wrapped (the style
	  telldistrib later unwound), then the OPEN/CLOSE/PLUG dispatch via
	  MEMQ over a vector literal, wrench by possession, GATE-FLAG then
	  LOW-TIDE guards, trunk hidden/revealed through OFLAGS masks."
	;"NOTE, and not a defect of ours: this reads ,VISON and ,VISOFF,
	  and BOTH June images carry those atoms UNASSIGNED (value cell
	  777777777777) -- only OVISON=1 and OVISOFF=-2 are set, and July
	  has no VISON/VISOFF atom at all.  Compiled code reads the cell
	  without checking, so the image ORs the unassigned marker into
	  the trunk's OFLAGS and carries on; an interpreted copy signals
	  UNASSIGNED-VARIABLE.  The era referenced a global it never
	  SETG'd.

	  IT CAN BE COMPARED BEHAVIOURALLY AFTER ALL, and it agrees --
	  this note used to say it could not.  Measured on the image by
	  the zork-player session over a 46-command grating-free route to
	  the dam and the coffin: `open dam' works natively, no patch and
	  no assignment, the trunk reads and takes and carries, and the
	  run banks 43 points -- the SAME 43 that pymdl reports WITH
	  ,VISON assigned.  Over-setting is harmless here because
	  777777777777 sets every bit INCLUDING OVISON=1, which is the
	  one the OR was meant to set.  So the 7-point cost of leaving
	  VISON unassigned is a property of INTERPRETATION, not of the
	  era: the image loses nothing.  Keeping it unassigned is
	  faithful AND free."
	#DECL ((X) ANY (PRSACT) VERB)
	<COND (<==? .PRSACT ,LOOK!-WORDS>
	       <TELL 
"You are standing on the top of the Flood Control Dam #3, which was quite
a tourist attraction in times far distant.">
	       <COND (,LOW-TIDE!-FLAG
		      <TELL
"It appears that the dam has been opened since the water level behind it
is low and the sluice gate has been opened.  Water is rushing downstream
through the gates." <>>)
		     (<TELL
"The sluice gates on the dam are closed.  Behind the dam, there can be
seen a wide lake.  A small stream is formed by the runoff from the
lake." <>>)>
	       <TELL
"Below you is a panel with a large metal bolt and a small green plastic
bubble." <>>
	       <COND (,GATE-FLAG!-FLAG
		      <TELL "The green bubble is glowing." <>>)>)
	      (<MEMQ <VNAME .PRSACT> '![OPEN!-WORDS CLOSE!-WORDS PLUG!-WORDS]>
	       <COND (<==? .PRSO <FIND-OBJ "DAM">>
		      <COND (<MEMQ <SET X <FIND-OBJ "WRENC">> <2 ,WINNER>>
			     <COND (,GATE-FLAG!-FLAG
				    <COND (<AND ,LOW-TIDE!-FLAG
						<==? <VNAME .PRSACT> PLUG!-WORDS>>
					   <TELL 
"The sluice gates have closed and water starts to accumulate behind the
dam.">
					   <SETG LOW-TIDE!-FLAG <>>
					   <PUT <SET X <FIND-OBJ "TRUNK">>
						,OFLAGS
						<AND <OFLAGS .X> ,VISOFF>>)
					  (<AND <NOT ,LOW-TIDE!-FLAG>
						<==? <VNAME .PRSACT> OPEN!-WORDS>>
					   <TELL 
"The sluice gates have opened and water pours through the dam.">
					   <SETG LOW-TIDE!-FLAG T>
					   <PUT <SET X <FIND-OBJ "TRUNK">>
						,OFLAGS
						<ORB <OFLAGS .X> ,VISON>>)
					  (<TELL "Look around you.">)>)
				   (<TELL 
"The large bolt refuses to turn with your best effort.">)>)
			    (<MEMQ <SET X <FIND-OBJ "SCREW">> <2 ,WINNER>>
			     <TELL 
"Do you expect to turn a large bolt with a screwdriver?">)
			    (<TELL 
"The large bolt is very tight and you are unable to turn it.">)>)
		     (<TELL "Open what?">)>)>>


<DEFINE MAINT-ROOM ("AUX" (PRSACT <1 ,PRSVEC>) (PRSO <2 ,PRSVEC>))
	;"Word-level read of the 14 Jun image's 316 words (22773) -- the
	  earlier 339-words-at-27670 note was the July image.  June compares
	  .PRSO against the vocabulary ATOMS (CAMN against 'BLUE etc. plus
	  the CAIE 47 atom typecheck); only BUTTO goes through FIND-OBJ.
	  There is no
	  DROWNED flag driving the leak and no HERE? test: the room's own
	  RVARS slot IS the water level, positive while the pipe leaks, and
	  the counter rises by one each turn.  The level is reported by
	  NTHing ,DROWNINGS at <MIN <RVARS ,HERE> <LENGTH ,DROWNINGS>>, so
	  the last message repeats until the level reaches the end of the
	  vector and drowns you.  .OUTCHAN is free (CILVAL), as in
	  LIVING-ROOM; the putty is tested by POSSESSION; and plugging the
	  leak sets RVARS to -1, not 0 (pool literal 777777777777)."
	#DECL ((PRSACT) VERB (PRSO) ANY)
	<COND (<G? <RVARS ,HERE> 0>
	       <CRLF .OUTCHAN>
	       <PRINC "The water level here is now " .OUTCHAN>
	       <PRINC <NTH ,DROWNINGS
			   <MIN <RVARS ,HERE> <LENGTH ,DROWNINGS>>>
		      .OUTCHAN>
	       <CRLF .OUTCHAN>
	       <PUT ,HERE ,RVARS <+ 1 <RVARS ,HERE>>>
	       ;"12 Jun: no <SETG DROWNED <>> before the drowning -- the
		 DROWNED flag (and the MAINT cexit that reads it) is a
		 12->14 Jun addition."
	       <COND (<G=? <RVARS ,HERE> <LENGTH ,DROWNINGS>>
		      <JIGS-UP
"I'm afraid you have done drowned yourself.">)>)>
	<COND (<==? <VNAME .PRSACT> PUSH!-WORDS>
	       <COND (<==? .PRSO BLUE!-OBJECTS>
		      <COND (<0? <RVARS ,HERE>>
			     <TELL
"There is a rumbling sound and a stream of water appears to burst from
the east wall of the room (apparently, a leak has occurred in a pipe.)">
			     <PUT ,HERE ,RVARS 1>)
			    (ELSE
			     <TELL "The blue button appears to be jammed.">)>)
		     (<==? .PRSO RED!-OBJECTS>
		      <PUT ,HERE ,RLIGHT? <NOT <RLIGHT? ,HERE>>>
		      <COND (<RLIGHT? ,HERE>
			     <TELL "The lights within the room come on.">)
			    (ELSE
			     <TELL "The lights within the room shut off.">)>)
		     (<==? .PRSO BROWN!-OBJECTS>
		      <SETG GATE-FLAG!-FLAG <>>
		      <TELL "Click.">)
		     (<==? .PRSO YELLO!-OBJECTS>
		      <SETG GATE-FLAG!-FLAG T>
		      <TELL "Click.">)
		     (<==? .PRSO <FIND-OBJ "BUTTO">>
		      <TELL "Which one?">)>)
	      (<AND <G? <RVARS ,HERE> 0>
		    <==? <VNAME .PRSACT> PLUG!-WORDS>>
	       <COND (<MEMQ <FIND-OBJ "PUTTY"> <AOBJS ,WINNER>>
		      <TELL
"By some miracle of elfen technology, you have managed to stop the leak
in the dam.">
		      <PUT ,HERE ,RVARS -1>)
		     (ELSE <TELL "With your bare hands?">)>)>>

;"By December the thief is a fighter with a stilletto, a chalice and a death
  scene; July's answers THROW, TAKE and MUNG, and the knife decides it -- two
  PROBs for kill, frighten and miss.  It keeps an ungrammatical line December
  had lost: `Your victim doesn't seem to mind being such blows.'"
<DEFINE CAVE2-ROOM ("AUX" (PRSACT <1 ,PRSVEC>) C)
  #DECL ((PRSACT) VERB (C) OBJECT)
  <COND (<==? <VNAME .PRSACT> WALK-IN!-WORDS>
	 <AND <MEMQ <SET C <FIND-OBJ "CANDL">> <AOBJS ,WINNER>>
	      <PROB 50>
	      <NOT <0? <OLIGHT? .C>>>
	      <PUT .C ,OLIGHT? 0>
	      <TELL 
"The cave is very windy at the moment and your candles have blown out.">>)>>

;"December's FILL knows about vehicles and a room bit, and says so when there
  is no water; July's asks only whether HERE is one of ,WATER-ROOMS, and has no
  message at all -- its only string is the object id."
<DEFINE CANDLES ("AUX" X (PRSACT <1 ,PRSVEC>) (C <2 ,PRSVEC>)
		       (WINNER ,WINNER) (WOBJ <AOBJS .WINNER>))
	;"Read off the image's branches at 030536-030702.  Three things are
	  not what a modern reading expects, and all three are the era's:
	    * the ON test is the ONLY outer clause -- 030545 sends any other
	      verb straight to 030547, which returns FALSE.
	    * the OFF arm is nested INSIDE the ON clause (030652 is reached
	      from the torch test's failure at 030610/030616), so it can
	      never run: PRSACT cannot be both ON and OFF.  July simply does
	      not extinguish candles here.
	    * \"With what?\" is the third arm of the TORCH arm's inner COND,
	      guarded by the vaporise TELL itself (030627 TELL, 030631 CAIN
	      on its type, 030632 -> 030647), not an else on the outer COND.
	  We had all three at the wrong level, which made OFF answer and
	  \"With what?\" print where the image is silent."
	;"Restructured to the shape July was corrected to, because these
	  images behave the same way: lighting with no match answers
	  #FALSE (), not \"With what?\", and putting them out answers
	  #FALSE () too.  So \"With what?\" is the TORCH arm's third
	  sub-arm, guarded by the vaporise TELL, and the OFF clause is
	  nested INSIDE the ON clause where it can never run.  Found by
	  the behavioural suite; the byte score does not move."
	#DECL ((PRSACT) VERB (C) OBJECT (WINNER) ADV
	       (WOBJ) <LIST [REST OBJECT]> (X) ANY)
	<COND (<==? .PRSACT ,ON!-WORDS>
	       <COND (<AND <TYPE? <SET X <FIND-OBJ "MATCH">> OBJECT>
			   <MEMQ .X .WOBJ>>
		      ;"030572 and 030577 push their own string and both jump
			to the one TELL at 030700 -- two calls whose common
			tail was emitted once, not a COND picking a string."
		      <COND (<1? <OLIGHT? .C>>
			     <TELL "The candles are already lighted.">)
			    (T <PUT .C ,OLIGHT? 1>
			       <TELL "The candles are lighted.">)>)
		     (<AND <TYPE? <SET X <FIND-OBJ "TORCH">> OBJECT>
			   <MEMQ .X .WOBJ>>
		      <COND (<1? <OLIGHT? .C>>
			     <TELL
"You realize, just in time, that the candles are alread lighted.">)
			    (<TELL
"The heat from the torch is so intense that the candles are vaporised.">
			     <PUT .WINNER ,AOBJS
				  <SPLICE-OUT .C <AOBJS .WINNER>>>)
			    (<TELL "With what?">)>)
		     (<==? .PRSACT ,OFF!-WORDS>
		      <COND (<1? <OLIGHT? .C>>
			     <PUT .C ,OLIGHT? -1>
			     <TELL "The flame is extinguished.">)
			    (T <TELL "The candles are not lighted.">)>)>)>>

;"---- tenth batch ----"



;"December's mirror can also be LOOKed at and EXAMIned, and its `Haven't you
  done enough already?' ends in a question mark; July's verbs are RUB, TAKE,
  MUNG and THROW, and its sentence ends in a full stop.  July's OBJECT has no
  OROOM slot, so the swap is of the rooms' object lists and nothing else --
  two PUTs, which is what its operations show."
<DEFINE BOTTLE-FUNCTION ("AUX" (PRSACT <1 ,PRSVEC>))
  ;"Word-level read of the image's 177 words (030710): PRSACT is the only
    binding -- the bottle is read as <2 ,PRSVEC> at each of its five uses
    -- and the thrown bottle leaves by REMOVE-OBJECT (OTOUCH? set) while
    the munged one is spliced out bare."
  ;"Both MUNG arms answer the value of their <PUT ...> -- the ADV for
    the carried arm, the ROOM for the other -- where this image answers
    T.  Found by the behavioural suite; the byte score cannot see it.
    Same defect and same fix as July's."
  #DECL ((PRSACT) VERB)
  <COND (<==? <VNAME .PRSACT> THROW!-WORDS>
	 <TELL "The bottle hits the far wall and is decimated.">
	 <REMOVE-OBJECT <2 ,PRSVEC> ,HERE>)
	(<==? <VNAME .PRSACT> MUNG!-WORDS>
	 <COND (<MEMQ <2 ,PRSVEC> <AOBJS ,WINNER>> <TELL "You have destroyed the bottle.  Well done."> <PUT ,WINNER ,AOBJS
			    <SPLICE-OUT <2 ,PRSVEC> <AOBJS ,WINNER>>>
	         T)
	  (<MEMQ <2 ,PRSVEC> <ROBJS ,HERE>> <TELL "A brilliant maneuver destroys the bottle."> <PUT ,HERE ,ROBJS
			    <SPLICE-OUT <2 ,PRSVEC> <ROBJS ,HERE>>>
	         T)>)>>


;"December's water knows about vehicles and puddles; July's verbs are TAKE,
  DROP, POUR and THROW, and its seven messages come out of two TELL sites.
  IILIST in its operations is the one-element list the bottle is filled with."
<DEFINE WATER-FUNCTION ("OPTIONAL" (REM T)
			"AUX" X Y (PRSACT <1 ,PRSVEC>) (ME ,WINNER)
			      (B <FIND-OBJ "BOTTL">) (W <2 ,PRSVEC>))
	;"14 Jun image (189 words at 24271), read region by region: verbs
	  tested are TAKE and DROP ONLY -- no POUR, no THROW, and no
	  splashes-on-the-walls string in the pool; those arms arrive by
	  1 Jul.  No already-full./closed. clauses either: the June OBJECT
	  has no OOPEN? (container capacity is a Jun-Jul addition), and the
	  pool holds just five strings.  The TAKE arm is inverted relative
	  to July: <EMPTY? <OCONTENTS .B>> guards the fill, .REM guards
	  ONLY the room splice (SKIPL on the REM pair jumps past the
	  splice straight to the fill at 24452), and the fill + now-full
	  TELL run regardless of REM.  ,HERE is read inline at all four
	  sites (no HERE binding).  X and Y are the era compiler's untyped
	  temp pairs -- both OPTIONAL entries push them as zeros between
	  REM and PRSACT, and both splice blocks spill the staged CIPUT
	  args into them across the SPLICE-OUT call (24427-24436) -- kept
	  in the AUX list as the frame-shape shim November needs."
	#DECL ((PRSACT) VERB (ME) ADV (B W) OBJECT (REM) <OR ATOM FALSE>)
	<COND (<==? .PRSACT ,TAKE!-WORDS>
	       <COND (<MEMQ .B <AOBJS .ME>>
		      <COND (<EMPTY? <OCONTENTS .B>>
			     <COND (.REM
				    <PUT ,HERE ,ROBJS
					 <SPLICE-OUT <PUT .W ,OTOUCH? T>
						     <ROBJS ,HERE>>>)>
			     <PUT .B ,OCONTENTS <LIST .W>>
			     <PUT .W ,OCAN .B>
			     <TELL "The bottle is now full of water.">)
			    (<TELL "The bottle is already full of water.">)>)
		     (<TELL "The water slips through your fingers.">)>)
	      (<==? .PRSACT ,DROP!-WORDS>
	       <TELL "The water spills to the floor and evaporates immediately.">
	       <PUT ,HERE ,ROBJS
		    <SPLICE-OUT <PUT .W ,OTOUCH? T> <ROBJS ,HERE>>>)>>

;"Like KITCHEN and EAST-HOUSE, July prints this straight to ,OUTCHAN -- six
  CPCSTR and one CICRLF -- and calls TELL only for the trophy case, which it
  spells TROPH where December spells it TCASE.  December has `a rug lying
  beside' and `a closed trap-door'; July has `a rug lying on the floor beside'
  and `what appears to be a closed trap-door'."
<DEFINE ROPE-FUNCTION ("AUX" (PRSACT <1 ,PRSVEC>))
  ;"Word-level read of the image's 66 words at 023676 -- the same routine
    June 14 has, and NOT July's: no tying, no untying.  ,HERE against
    <FIND-ROOM \"DOME\">; away from the dome it only clears ,DOME-FLAG,
    with no message.  In the dome, PRSACT against ,TAKE by value and by
    the VERB type code, anything else FALSE, and the one message
    (refvec[353]) only when ,DOME-FLAG is set."
  #DECL ((PRSACT) VERB)
  <COND (<N==? ,HERE <FIND-ROOM "DOME">>
	 <SETG DOME-FLAG!-FLAG <>>)
	(<==? .PRSACT ,TAKE!-WORDS>
	 <COND (,DOME-FLAG!-FLAG
		<TELL "The rope is tied to the railing.">)>)>>

;"December's cyclops can be woken, burned and fought, and sleeps on a
  SLEEPBIT; July's answers GIVE, MUNG and TAKE, keeps his mood in the room's
  RVARS through AOS-SOS, and has eight TELL sites for nine messages."
<DEFINE CYCLOPS ("AUX" X (PRSACT <1 ,PRSVEC>) (PRSOB1 <2 ,PRSVEC>) (RM ,HERE)
		       (FOOD <FIND-OBJ "FOOD">) (DRINK <FIND-OBJ "WATER">)
		       (COUNT <RVARS .RM>))
	;"Word-level read of the 14 Jun image's 205 words (24670) -- the
	  earlier 216-at-32014 note was the July image.  June has NO GARLIC:
	  no binding, no hungry-but-there-is-a-limit string in the pool;
	  the not-food-not-water else is a single AND -- the TELL's result
	  gates the counter bump.  X is a declared-ROOM unassigned AUX
	  (typed prefill pair opens the frame); the era compiler spills
	  RM's value into it across each SPLICE-OUT and AOS-SOS call.
	  The room's RVARS slot is his anger, wound up by AOS-SOS (which
	  prints the next ,CYCLOMAD taunt as it goes); feeding him the
	  peppers NEGATES it -- <MIN <- .COUNT> -1> -- and only a negative
	  counter, a thirsty cyclops, lets the water put him to sleep.
	  Giving him food when the counter is already negative answers
	  nothing at all.  The not-thirsty reply and both THROW/MUNG
	  replies return FALSE: not-thirsty and the shrug via
	  <AND <TELL ...> <>> (the image LDB/CAIN-tests the TELL result),
	  the insurance line via a plain trailing <> -- two different
	  source forms, both attested in the bytes."
	#DECL ((X) ROOM (PRSACT) VERB (PRSOB1) <OR OBJECT FALSE> (RM) ROOM
	       (FOOD DRINK) OBJECT (COUNT) FIX)
	;"FOOD and DRINK stay OBJECT: widening them to <OR OBJECT FALSE>
	  makes November call the generic equality helper for the ==?
	  against PRSOB1, which the image never does."
	;"The image opens with a bare guard clause: ,CYCLOPS-FLAG is
	  fetched as a value and returned when true, so the rest
	  is a FLAT COND, not a body nested under <NOT ,CYCLOPS-FLAG>."
	<COND (,CYCLOPS-FLAG!-FLAG)
	      (<==? <VNAME .PRSACT> GIVE!-WORDS>
		      <COND (<==? .FOOD .PRSOB1>
			     <COND (<G=? .COUNT 0>
				    <REMOVE-OBJECT .FOOD .RM>
				    <TELL 
"The cyclops says 'Mmm Mmm.  I love hot peppers!  But oh, could I use
a drink.  Perhaps I could drink the blood of that thing'.  From the
gleam in his eye, it could be surmised that you are 'that thing'.">
				    <PUT .RM ,RVARS <MIN <- .COUNT> -1>>)>)
			    (<==? .DRINK .PRSOB1>
			     <COND (<L? .COUNT 0>
				    <REMOVE-OBJECT .DRINK .RM>
				    <TELL
"The cyclops looks tired and quickly falls fast asleep (what did you
put in that drink, anyway?).">
				    <SETG CYCLOPS-FLAG!-FLAG T>)
				   (<AND <TELL
"The cyclops apparently was not thirsty at the time and refuses your
generous gesture."> <>>)>)
			    (<AND <TELL
"The cyclops is not so stupid as to eat THAT!">
				  <PUT .RM ,RVARS <AOS-SOS .COUNT>>>)>)
	      (<G? <ABS .COUNT> 5>
	       <JIGS-UP
"The cyclops, tired of all of your games and trickery, eats you.
The cyclops says 'Mmm.  Just like mom used to make 'em.'">)
	      (ELSE
	       <PUT .RM ,RVARS <AOS-SOS .COUNT>>
	       <COND (<OR <==? .PRSACT ,THROW!-WORDS>
			  <==? <VNAME .PRSACT> MUNG!-WORDS>>
		      <COND (<PROB 50>
			     <TELL
"Your actions don't appear to be doing much harm to the cyclops, but they
do not exactly lower your insurance premiums, either.">
			     <>)
			    (<AND <TELL
"The cyclops ignores all injury to his body with a shrug."> <>>)>)
		     (<==? .PRSACT ,TAKE!-WORDS>
		      <TELL
"The cyclops is pretty heavy and does not take kindly to being grabbed.">)>)>>

;"---- fourteenth batch ----"





;"---- and December's MSWITCH-FUNCTION ----

  December's machine has a LID and is worked with TURN; July's has a SLOT that
  OPENs and CLOSEs, and two answers December dropped: one for bare hands and
  one for the air-conditioning."
;"14 Jun 1977: MACHINE-FUNCTION excised -- not an image entry (the coal
  machine postdates this image) and it reads the OOPEN? slot the June
  OBJECT does not have."
<DEFINE CYCLOPS-ROOM ("AUX" (PV ,PRSVEC) (RM ,HERE) (VARS <RVARS .RM>)) 
	;"Word-level read of the image's 100 words (032345): each state of the
	  cyclops is its own two-argument TELL (the second argument being the
	  CRLF flag), not one <COND (<TELL ..>)>."
	#DECL ((PV) VECTOR (RM) ROOM (VARS) ANY)
	<COND (<==? <1 .PV> ,LOOK!-WORDS>
	       <TELL 
"You are in a room with an exit on the west side, and a staircase
leading up.">
	       <COND (<AND ,CYCLOPS-FLAG!-FLAG <NOT ,MAGIC-FLAG!-FLAG>>
		      <TELL
"The cyclops, perhaps affected by a drug in your drink, is sleeping
blissfully at the foot of the stairs.">)
		     (,MAGIC-FLAG!-FLAG
		      <TELL
"On the north of the room is a wall which used to be solid, but which
now has a cyclops-sized hole in it.">)
		     (<0? .VARS>
		      <TELL
"A cyclops, who looks prepared to eat horses (much less mere
adventurers), blocks the staircase.  From his state of health, and the
bloodstains on the walls, you gather that he is not very friendly,
though he likes people." <>>)
		     (<G? .VARS 0>
		      <TELL
"The cyclops is standing in the corner, eyeing you closely.  I don't
think he likes you very much.  He looks extremely hungry even for a
cyclops.">)
		     (<L? .VARS 0>
		      <TELL
"The cyclops, having eaten the hot peppers, appears to be gasping.
His enflamed tongue protrudes from his man-sized mouth.">)>
	       <COND (,CYCLOPS-FLAG!-FLAG)
	             (<OR <0? .VARS> <TELL <NTH ,CYCLOMAD <ABS .VARS>>>>)>)>>









<DEFINE AOS-SOS (FOO)
  #DECL ((FOO) FIX)
  <COND (<L? .FOO 0> <SET FOO <- .FOO 1>>)
	(<SET FOO <+ .FOO 1>>)>
  <COND (,CYCLOPS-FLAG!-FLAG)
	(<TELL <NTH ,CYCLOMAD <ABS .FOO>>>)>
  .FOO>



;"---- determined by arithmetic ----"

;"NOT HERE: July's AACT adds <SETG SCORE-MAX <+ ,SCORE-MAX
  <SETG LIGHT-SHAFT 10>>>, and July needs it -- DUNG JULY sums to 377 and
  the July image says 387.  This dungeon sums to 285 and THIS image says
  285, so the line would overshoot by exactly ten.  No LIGHT-SHAFT atom
  is in this image either."

;"---- determined: the scaffold settles what December had added ----"





;"December also checks that the cyclops OBJECT is here and removes it; July
  calls FIND-ROOM once and FIND-OBJ not at all, so it only asks about the room."
<DEFINE ECHO-ROOM ("AUX" (L 0) (B ,INBUF) (RM <FIND-ROOM "ECHO">))
	;"Word-level read of the image's 271 words (032552).  Three AUX only;
	  ,PRSVEC is read inline at each use; the read is a READSTRING with a
	  stop-string of ESC CR LF built by CISTNG.  On a direction that the
	  echo room actually has, the era does not merely RETURN -- it
	  APPLYs the verb's own function, <VFCN <1 ,PRSVEC>>, and returns T.
	  Note the channel forms: PSTRNG takes ,OUTCHAN as a GVAL while
	  every CRLF reads .OUTCHAN free.  The era mixed them and the
	  compiled words prove it."
	#DECL ((B) STRING (L) FIX (RM) ROOM)
	<COND (,ECHO-FLAG!-FLAG)
	      (<UNWIND
		<REPEAT ((PRSVEC ,PRSVEC))
		  #DECL ((PRSVEC) VECTOR)
		  <RESET ,INCHAN>
		  <SET L <READSTRING .B ,INCHAN
				     <STRING <ASCII 27> <ASCII 13> <ASCII 10>>>>
		  <SETG MOVES <+ ,MOVES 1>>
		  <COND (<AND <EPARSE <LEX .B <REST .B .L> T> T>
			      <==? <1 ,PRSVEC> ,WALK!-WORDS>
			      <2 .PRSVEC>
			      <MEMQ <CHTYPE <2 .PRSVEC> ATOM> <REXITS .RM>>>
			 <APPLY <VFCN <1 .PRSVEC>>>
			 <RETURN T>)
			(ELSE
			 <CRLF .OUTCHAN>
			 <PRINTSTRING .B ,OUTCHAN .L>
			 <CRLF .OUTCHAN>
			 <COND (<MEMBER "ECHO" <UPPERCASE .B>>
				<TELL
"The acoustics of the room change subtly." <>>
				<SETG ECHO-FLAG!-FLAG T>
				<RETURN T>)>)>>
		;"The UNWIND cleanup is not a bare T: it drops the
		  player into the chasm, and does it with the era's
		  nested-return idiom -- SETG returns its value, so
		  the room reaches ,HERE and AROOM in one form."
		<PROG ()
		      <PUT ,WINNER ,AROOM <SETG HERE <FIND-ROOM "CHAS3">>>
		      <PUT ,WINNER ,ASCORE
			   <+ <ASCORE ,WINNER> <RVAL <FIND-ROOM "CHAS3">>>>
		      <PUT <FIND-ROOM "CHAS3"> ,RVAL 0>
		      <SETG MOVES <+ ,MOVES 1>>>>)>>


;"December names the buttons BLBUT, RBUTT, BRBUT and YBUTT and has moved the
  leak to its own LEAK-FUNCTION; July finds them by colour -- BLUE, RED, BROWN,
  YELLO -- answers `Which one?' to a bare BUTTO, and plugs the leak here with
  the PUTTY.  The water level goes to ,OUTCHAN, not through TELL: CPCSTR and
  CIPRNC in its operations."
<DEFINE LEAPER ("AUX" (RM ,HERE) (EXITS <REXITS .RM>) M)
   #DECL ((RM) ROOM (EXITS) EXIT (M) <OR <PRIMTYPE VECTOR> FALSE>)
   <COND (<SET M <MEMQ DOWN!-WORDS .EXITS>>
	  <COND (<OR <TYPE? <2 .M> NEXIT>
		     <AND <TYPE? <2 .M> CEXIT>
			  <NOT <CXFLAG <2 .M>>>>>
		 <JIGS-UP <PICK-ONE ,JUMPLOSS>>)>)
	 (<TELL <PICK-ONE ,WHEEEEE>>)>>





<DEFINE FILL ("AUX" PRSVEC)
  ;"Word-level read of the image's 50 words (033536).  Three findings: the
    room test is on its ID atom, <MEMQ <RID ,HERE> ,WATER-ROOMS>, not on
    the room itself; there is no save of the old object into slot 3; and
    the call is <WATER-FUNCTION <>> -- passing REM false, which is exactly
    the branch that answers 'The bottle is already full of water' without
    removing anything from the room.  FILL is why WATER-FUNCTION has an
    OPTIONAL argument at all."
  #DECL ((PRSVEC) VECTOR)
  <COND (<OBJECT-ACTION>)
	(<MEMQ <RID ,HERE> ,WATER-ROOMS>
	 <PUT ,PRSVEC 1 ,TAKE!-WORDS>
	 <PUT ,PRSVEC 2 <FIND-OBJ "WATER">>
	 <WATER-FUNCTION <>>)>>





<DEFINE READER ("AUX" (PO <2 ,PRSVEC>))
    ;"Word-level read of the image (50 words at 33620): the preamble binds
      only PO -- <2 ,PRSVEC> is read inline, no PV AUX.  After the OBJECT
      test and the MEMQ against <AOBJS ,WINNER>, it ANDIs OFLAGS with 2 --
      the readable bit -- and TELLs the ORAND slot, where the six readable
      texts live.  The earlier draft stopped at the refusals."
    #DECL ((PO) ANY)
    <COND (<NOT <TYPE? .PO OBJECT>> <TELL "There's none of that here.">)
	  (<MEMQ .PO <AOBJS ,WINNER>>
	   <COND (<NOT <0? <CHTYPE <ANDB <OFLAGS .PO> 2> FIX>>> <TELL <ORAND .PO>>)
		 (<TELL "How do I read THAT?">)>)
	  (<TELL "You don't have that.">)>>




;"December's rug can also be LIFTed and says `rug' throughout; July's is a
  `carpet' that was `lifted previously', has only MOVE and TAKE among its
  verbs, and has two TELL sites for three messages."
<DEFINE WELL ()
    <COND (<AND <NOT ,RIDDLE-FLAG!-FLAG>
		<==? ,HERE <FIND-ROOM "RIDDL">>>
	   <SETG RIDDLE-FLAG!-FLAG T>
	   <TELL
"There is a clap of thunder and the east door opens.">)
	  (<TELL "Well what?">)>>



;"December spells it `elfin' and `the center of the room'; July has `elfen'
  and `this room'."
<DEFINE SINBAD ()
    <COND (<==? ,HERE <FIND-ROOM "CYCLO">>
	   <SETG CYCLOPS-FLAG!-FLAG T>
	   <TELL
"The cyclops, hearing the name of his deadly nemesis, flees the room
by knocking down the wall on the north of the room.">
	   <SETG MAGIC-FLAG!-FLAG T>)
	  (<TELL 
"Wasn't he a sailor?">)>>

<DEFINE SYNTAX (A B "AUX" (PRSVEC ,PRSVEC))
    ;"Word-level read of the image's 61 words (034046): both sides of the
      verb test go through an NTH of 1 -- the parsed verb's NAME against
      the named verb's NAME -- not the VERB objects themselves."
    #DECL ((A B) ATOM (PRSVEC) VECTOR)
    <COND (<N==? <VNAME ,.A> <VNAME <1 .PRSVEC>>> <>)
	  (<TYPE? <2 .PRSVEC> FALSE> T)
	  (<==? <2 .PRSVEC> ,.B> T)>>


;"REMOVED (not in this image, and nothing here calls them): BRUSH, CURSES, DIGGER, EAT, ENTER-BOAT, FLY-ME, GERONIMO, GRANITE, JARGON, LEAVE-BOAT, RING, SHORE-PATROL, BRUSH, CURSES, DIGGER, EAT, ENTER-BOAT, FLY-ME, GERONIMO, GRANITE, JARGON, LEAVE-BOAT, RING, SHORE-PATROL, BATS-ROOM, BEACH-ROOM, BOOM-ROOM, CLIFF-FUNCTION, DAM-FUNCTION, DBOAT-FUNCTION, DUMBWAITER, FALLS-ROOM, GRATE-FUNCTION, GUNK-FUNCTION, HELLO, IBOAT-FUNCTION, MACHINE-ROOM, NO-OBJS, OVER-FALLS, RBOAT-FUNCTION, RIVR4-ROOM, SHAKE, STICK-FUNCTION, TCAVE-ROOM, TRAP-DOOR, WINDOW-FUNCTION"
<DEFINE ROBBER ROBBER (HACK
		       "AUX" HERE? (RM <HROOM .HACK>)
			     (SEEN? <RSEEN? .RM>) (WIN ,WINNER) (WROOM ,HERE)
			     (HOBJ <HOBJ .HACK>) HH)
   ;"HERE? leads the AUX list, unassigned and UNDECLARED -- the image opens
     its frame with two untyped zero words and later stores a LIST there.
     July has no OROOM slot, so 'is the robber's body in this room' is asked
     the only way it can be: <MEMQ .HOBJ <ROBJS .RM>>.  January 1978 replaces
     the whole question with <OROOM .HOBJ>."
   #DECL ((HACK) HACK (RM WROOM) ROOM (HH) <LIST [REST OBJECT]>
	  (SEEN?) <OR ATOM FALSE> (WIN) ADV (HOBJ) OBJECT (ROBBER) ACTIVATION)
   <PROG ((ONCE <>) OBJT)
     #DECL ((ONCE) <OR ATOM FALSE> (OBJT) <LIST [REST OBJECT]>)
     <SET HERE? <MEMQ .HOBJ <ROBJS .RM>>>
     <SET HH <HOBJS .HACK>>
     ;"ROBJ is bound and declared but never read.  Assigning it
       <ROBJS .RM> sends this compiler into an unbounded loop -- the same
       weakness that makes an unused MAPF variable raise
       NTH-REST-PUT-OUT-OF-RANGE in MAPFR-GEN.  The image's frame opens
       with two unexplained zero words where an unassigned slot would sit,
       so the binding is kept and only the assignment dropped."
     <SET OBJT .HH>
     ;"The image tests TREAS first and on its own -- an EMPTY clause that
       falls straight through to the move-on.  January 1978 keeps the same
       clause and labels it 'Don't move, Gertrude', but nests it one level
       deeper; July has it at the top.  The treasure-dropping MAPF the draft
       had here belongs to a later revision."
     <COND
      (<==? .RM <FIND-ROOM "TREAS">>)
      (<==? .WROOM .RM>
       <COND
        (<NOT <HFLAG .HACK>>
         <COND (<AND <NOT .HERE?> <PROB 30>>
	        <INSERT-OBJECT .HOBJ .RM>
	        <TELL 
"Someone carrying a large bag is casually leaning against one of the
walls here.  He does not speak, but it is clear from his aspect that
the bag will be taken only over his dead body.">
	        <PUT .HACK ,HFLAG T>
	        <RETURN T .ROBBER>)
	       (<AND .HERE? <PROB 30>>
	        <REMOVE-OBJECT .HOBJ .RM>
	        <TELL 
"The bagman just left, looking disgusted.  Fortunately, he took nothing.">
	        <RETURN T .ROBBER>)
	       (<PROB 70> <RETURN T .ROBBER>)
	       (T
		;"Each robbery re-reads <HOBJS .HACK> rather than threading .HH
		  through a SET, and the coffin landing in the bag is what sets
		  ,EGYPT-FLAG.  January 1978 keeps the shape and swaps the object
		  for the rope, clearing ,DOME-FLAG instead."
		<PUT .HACK ,HOBJS <ROB-ROOM .RM <HOBJS .HACK> 100>>
	        <PUT .HACK ,HOBJS <ROB-ADV .WIN <HOBJS .HACK>>>
	        <COND (<MEMQ <FIND-OBJ "COFFI"> <HOBJS .HACK>>
		       <SETG EGYPT-FLAG!-FLAG T>)>
	        <PUT .HACK ,HFLAG T>
	        <COND (<AND <N==? <HOBJS .HACK> .OBJT> <NOT .HERE?>>
		       <TELL 
"A seedy-looking individual with a large bag just wandered through the
room.  On the way through, he quietly abstracted all valuables from the
room and from your possession, mumbling something about \"Doing unto others
before..\"">)
		      (.HERE?
		       <REMOVE-OBJECT .HOBJ .RM>
		       <COND (<N==? <HOBJS .HACK> .OBJT>
			      <TELL
"The other occupant just left.  You may not have noticed that he robbed
you blind first.">)
			     (<TELL
"The other occupant, finding nothing of value, left disgusted.">)>)
		      (<TELL
"A 'lean and hungry' gentleman just wandered through.  Finding nothing of
value, he left disgruntled.">)>)>)
	;"HFLAG already set: he has been announced, so he robs again on a
	  second PROB 30 and leaves.  Both loot checks live here -- the coffin
	  SETS ,EGYPT-FLAG, the rope CLEARS ,DOME-FLAG -- and the message test
	  is the inverse of the one above.  January 1978 keeps only the rope."
	(T
	 <COND (.HERE?
		<COND (<PROB 30>
		       <PUT .HACK ,HOBJS <ROB-ROOM .RM <HOBJS .HACK> 100>>
		       <PUT .HACK ,HOBJS <ROB-ADV .WIN <HOBJS .HACK>>>
		       <COND (<MEMQ <FIND-OBJ "COFFI"> <HOBJS .HACK>>
			      <SETG EGYPT-FLAG!-FLAG T>)>
		       <COND (<==? <HOBJS .HACK> .OBJT>
			      <TELL
"The other occupant, finding nothing of value, left disgusted.">)
			     (<TELL
"The other occupant just left.  You may not have noticed that he robbed
you blind first.">)>
		       <REMOVE-OBJECT .HOBJ .RM>)
		      (<RETURN T .ROBBER>)>)>)>)
	;"026105-026107: when the thief is not in the room the adventurer
	  is in, and ONLY then, does the body pickup and the treasure/seen
	  work run; every other arm jumps straight to the move-on.  July
	  hoisted this block out of the COND, June has it as the last clause."
	(T
	;"If the victim has left, the robber picks his body up off the floor
	       and carries on -- this falls THROUGH, it does not end the COND."
	     <COND (<MEMQ .HOBJ <ROBJS .RM>> <REMOVE-OBJECT .HOBJ .RM>)>
	     ;"In the treasure room he unloads instead of loading: everything of
	       value comes out of the bag and onto the floor."
	     <COND (<==? .RM <FIND-ROOM "TREAS">>
		    <MAPF <>
			  <FUNCTION (X)
				  #DECL ((X) OBJECT)
				  <COND (<G? <OTVAL .X> 0>
					 <PUT .HACK ,HOBJS
					      <SPLICE-OUT .X <HOBJS .HACK>>>
					 <INSERT-OBJECT .X .RM>)>>
			  <HOBJS .HACK>>)
		   (.SEEN?
		    <PUT .HACK ,HOBJS <ROB-ROOM .RM <HOBJS .HACK> 75>>
		    ;"Deep in the maze he is heard rather than seen; elsewhere the
		      theft is silent unless you are standing in the room."
		    <COND (<AND <==? <RDESC2 .RM> ,MAZEDESC>
				<==? <RDESC2 .WROOM> ,MAZEDESC>>
			   <MAPF <>
				 <FUNCTION (X)
					 #DECL ((X) OBJECT)
					 <COND (<AND <CAN-TAKE? .X> <PROB 25>>
						<CRLF .OUTCHAN>
						<TELL
	"You hear, off in the distance, someone saying \"My, I wonder what
this fine " T <ODESC2 .X> " is doing here.\"">
						<CRLF .OUTCHAN>
						<COND (<PROB 60>
						       <REMOVE-OBJECT .X .RM>
						       ;"12 Jun: no OTOUCH? put in
							 the cons -- a 1 Jul
							 addition (the compile's
							 'T stores at this site
							 have no image words)"
						       <PUT .HACK ,HOBJS
							    (.X !<HOBJS .HACK>)>)>
						<MAPLEAVE>)>>
				 <ROBJS .RM>>)
			  (<MAPF <>
				 <FUNCTION (X)
					 #DECL ((X) OBJECT)
					 <COND (<AND <CAN-TAKE? .X> <PROB 20>>
						<REMOVE-OBJECT .X .RM>
						<PUT .HACK ,HOBJS
						     (.X !<HOBJS .HACK>)>
						<COND (<==? .RM .WROOM>
						       <TELL "You suddenly notice that the "
							     T <ODESC2 .X> " vanished.">)>
						<MAPLEAVE>)>>
				 <ROBJS .RM>>)>)>
	     ;"Move on.  The robber does not pick a room at random -- the image has
	       no CRAND anywhere in these 747 words.  He carries a CURSOR in his
	       own HROOMS slot, takes its first room, RESTs it, wraps back to
	       ,ROOMS when it runs out, and AGAINs past a sacred place.  The shape
	       survives into the January 1978 source (act1.71) unchanged.")>
     <COND (<SET ONCE <NOT .ONCE>>
	    <PROG ((ROOMS <HROOMS .HACK>))
	      #DECL ((ROOMS) <LIST [REST ROOM]>)
	      <SET RM <1 .ROOMS>>
	      <COND (<EMPTY? <SET ROOMS <REST .ROOMS>>>
		     <SET ROOMS ,ROOMS>)>
	      <COND (<MEMQ .RM ,SACRED-PLACES> <AGAIN>)>
	      <PUT .HACK ,HROOM .RM>
	      <PUT .HACK ,HFLAG <>>
	      <PUT .HACK ,HROOMS .ROOMS>
	      <SET SEEN? <RSEEN? .RM>>>
	    <AGAIN>)>
     ;"And a parting shot: in any room but the treasure room he may drop
       worthless cruft, and you are told only if you are standing there."
     <OR <==? .RM <FIND-ROOM "TREAS">>
	 <MAPF <>
	       <FUNCTION (X)
		       #DECL ((X) OBJECT)
		       <COND (<AND <0? <OTVAL .X>> <PROB 30>>
			      <PUT .HACK ,HOBJS
				   <SPLICE-OUT .X <HOBJS .HACK>>>
			      <INSERT-OBJECT .X .RM>
			      <AND <==? .RM .WROOM>
				   <TELL
"The robber, rummaging through his bag, dropped a few items he found valueless.">>)>>
	       <HOBJS .HACK>>>>>
<DEFINE ROBBER-FUNCTION ("AUX" (DEM <GET-DEMON "THIEF">) (PV ,PRSVEC)
			       (PRSACT <1 .PV>) (PRSOBJ <2 .PV>) (HERE ,HERE))
  ;"Word-level read of the image's 289 words (40621).  The thief's loot is
    spliced into the room as one list -- (!<HOBJS .DEM> !<ROBJS .HERE>),
    two SEGMNT/SEGLST calls -- not MAPFed object by object, and HOBJS is
    never cleared.  The kill is PROB 30, the fright PROB 10 (pool literals
    0o36 and 0o12), and only the kill clears HACTION.  TELL's second
    argument is its CRLF flag (see TAA;TELL 35's DECL), so the four-part
    message passes T explicitly."
  #DECL ((DEM) HACK (PV) VECTOR (PRSACT) <OR VERB FALSE>
	 (PRSOBJ) <OR OBJECT FALSE>)
  <COND (<AND <TYPE? .PRSOBJ OBJECT>
	      <==? <2 .PV> ,KNIFE!-OBJECTS>
	      <==? <VNAME .PRSACT> THROW!-WORDS>>
	 <COND (<PROB 30>
		<TELL
"Your knife strikes the robber in a vital spot.  He vanishes, along with
his bag, but the contents remain.">
		<REMOVE-OBJECT <FIND-OBJ "THIEF"> .HERE>
		<PUT .HERE ,ROBJS (!<HOBJS .DEM> !<ROBJS .HERE>)>
		<PUT .DEM ,HACTION <>>)
	       (<PROB 10>
		<TELL
"You evidently frightened the robber, though you didn't hit him.  He
flees, but the contents of his bag fall on the floor.">
		<REMOVE-OBJECT <FIND-OBJ "THIEF"> .HERE>
		<PUT .HERE ,ROBJS (!<HOBJS .DEM> !<ROBJS .HERE>)>)
	       (ELSE
		<TELL
"You missed.  The thief makes no attempt to take the knife, however.">)>)
	(<AND <==? <VNAME .PRSACT> THROW!-WORDS>
	      <TYPE? .PRSOBJ OBJECT>
	      <N==? <HOBJ .DEM> .PRSOBJ>>
	 <REMOVE-OBJECT .PRSOBJ .HERE>
	 <PUT .DEM ,HOBJS (.PRSOBJ !<HOBJS .DEM>)>
	 <TELL "The thief places the " T <ODESC2 .PRSOBJ> " in his bag and
thanks you politely.">)
	(<==? <VNAME .PRSACT> TAKE!-WORDS>
	 <TELL "Once you got him, what would you do with him?">)
	(<==? <VNAME .PRSACT> MUNG!-WORDS>
	 <TELL "Your victim doesn't seem to mind being such blows.">)>>

;"---- sixteenth batch ----"


;"---- the thief ----

  The largest routine in the game, and the most inferential thing in this file.
  What is certain is its references: eight PROBs, eight SPLICE-OUTs, seven
  TELLs, three ROB-ROOMs and two ROB-ADVs, and the globals ,ROOMS,
  ,SACRED-PLACES, ,MAZEDESC, ,EGYPT-FLAG and ,DOME-FLAG -- so July's thief
  walks the room list, keeps out of the sacred places and the maze, and takes
  account of the coffin and the rope.  December's has since grown a stilletto,
  a chalice, a fight system and a death scene, none of which July's references
  reach for; what is written here is July's branch set with December's idiom,
  and it is the routine most likely to be revised when the code can be
  compiled and compared."
