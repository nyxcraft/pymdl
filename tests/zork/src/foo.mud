;"The 12 June 1977 world, read out of THIS build's madadv.save and
  written back as the calls that build it: 80 rooms, 44 objects,
  SCORE-MAX 285.  (The header here used to be July's, counts and all --
  copied from dung.july when the file was made.)
  It is an EXTRACTION rendered in July's dung notation, not an era file:
  the era dungeon was MARC;FOO and no June revision survives on any tape.
  tools/extract-dung.py regenerates the raw form from the image, which is
  why no second copy is kept beside this one.
  ON THE NAME: this one is attested.  frob.maker on the JUNE tape does an
  SNAME to MARC and then FLOADs FOO -- MARC;FOO, latest version -- after
  GROUP-LOADing the glued code and before the purify pass that walks
  ,ROOMS and ,OBJECTS.  That is this file.  Note FOO named two different
  things: TAA;FOO GBIN is the glued CODE group (frob.glue SETs FOO to the
  five units and GROUP-DUMPs it) while MARC;FOO is the dungeon source.
  By December the dungeon is called DUNG (MITDDC dung.56, dungz.56), so
  the rename happened somewhere in between."

<OR <GASSIGNED? CAROUSEL-ROOM> <DEFINE CAROUSEL-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? EAST-HOUSE> <DEFINE EAST-HOUSE ("TUPLE" X) <>>>
<OR <GASSIGNED? KITCHEN> <DEFINE KITCHEN ("TUPLE" X) <>>>
<OR <GASSIGNED? CLEARING> <DEFINE CLEARING ("TUPLE" X) <>>>
<OR <GASSIGNED? LIVING-ROOM> <DEFINE LIVING-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? CELLAR> <DEFINE CELLAR ("TUPLE" X) <>>>
<OR <GASSIGNED? MAZE-11> <DEFINE MAZE-11 ("TUPLE" X) <>>>
<OR <GASSIGNED? CYCLOPS-ROOM> <DEFINE CYCLOPS-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? RESERVOIR-SOUTH> <DEFINE RESERVOIR-SOUTH ("TUPLE" X) <>>>
<OR <GASSIGNED? DOME-ROOM> <DEFINE DOME-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? RESERVOIR-NORTH> <DEFINE RESERVOIR-NORTH ("TUPLE" X) <>>>
<OR <GASSIGNED? GLACIER-ROOM> <DEFINE GLACIER-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? DAM-ROOM> <DEFINE DAM-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? ECHO-ROOM> <DEFINE ECHO-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? MIRROR-ROOM> <DEFINE MIRROR-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? CAVE2-ROOM> <DEFINE CAVE2-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? LLD-ROOM> <DEFINE LLD-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? BATS-ROOM> <DEFINE BATS-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? BOOM-ROOM> <DEFINE BOOM-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? NO-OBJS> <DEFINE NO-OBJS ("TUPLE" X) <>>>
<OR <GASSIGNED? MACHINE-ROOM> <DEFINE MACHINE-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? TORCH-ROOM> <DEFINE TORCH-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? STUDIO-FUNCTION> <DEFINE STUDIO-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? TCAVE-ROOM> <DEFINE TCAVE-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? MAINT-ROOM> <DEFINE MAINT-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? TREASURE-ROOM> <DEFINE TREASURE-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? FALLS-ROOM> <DEFINE FALLS-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? BEACH-ROOM> <DEFINE BEACH-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? RIVR4-ROOM> <DEFINE RIVR4-ROOM ("TUPLE" X) <>>>
<OR <GASSIGNED? CLIFF-FUNCTION> <DEFINE CLIFF-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? OVER-FALLS> <DEFINE OVER-FALLS ("TUPLE" X) <>>>
<OR <GASSIGNED? WINDOW-FUNCTION> <DEFINE WINDOW-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? BOTTLE-FUNCTION> <DEFINE BOTTLE-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? GUNK-FUNCTION> <DEFINE GUNK-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? MACHINE-FUNCTION> <DEFINE MACHINE-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? TROPHY-CASE> <DEFINE TROPHY-CASE ("TUPLE" X) <>>>
<OR <GASSIGNED? WATER-FUNCTION> <DEFINE WATER-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? ROPE-FUNCTION> <DEFINE ROPE-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? TRAP-DOOR> <DEFINE TRAP-DOOR ("TUPLE" X) <>>>
<OR <GASSIGNED? LANTERN> <DEFINE LANTERN ("TUPLE" X) <>>>
<OR <GASSIGNED? RUG> <DEFINE RUG ("TUPLE" X) <>>>
<OR <GASSIGNED? TROLL> <DEFINE TROLL ("TUPLE" X) <>>>
<OR <GASSIGNED? SKELETON> <DEFINE SKELETON ("TUPLE" X) <>>>
<OR <GASSIGNED? GRATE-FUNCTION> <DEFINE GRATE-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? COFFIN> <DEFINE COFFIN ("TUPLE" X) <>>>
<OR <GASSIGNED? GLACIER> <DEFINE GLACIER ("TUPLE" X) <>>>
<OR <GASSIGNED? MIRROR-MIRROR> <DEFINE MIRROR-MIRROR ("TUPLE" X) <>>>
<OR <GASSIGNED? GHOST-FUNCTION> <DEFINE GHOST-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? DUMBWAITER> <DEFINE DUMBWAITER ("TUPLE" X) <>>>
<OR <GASSIGNED? CANDLES> <DEFINE CANDLES ("TUPLE" X) <>>>
<OR <GASSIGNED? DAM-FUNCTION> <DEFINE DAM-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? CYCLOPS> <DEFINE CYCLOPS ("TUPLE" X) <>>>
<OR <GASSIGNED? ROBBER-FUNCTION> <DEFINE ROBBER-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? STICK-FUNCTION> <DEFINE STICK-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? IBOAT-FUNCTION> <DEFINE IBOAT-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? DBOAT-FUNCTION> <DEFINE DBOAT-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? RBOAT-FUNCTION> <DEFINE RBOAT-FUNCTION ("TUPLE" X) <>>>
<OR <GASSIGNED? ACT-HACK> <DEFINE ACT-HACK ("TUPLE" X) <>>>
<OR <GASSIGNED? TAKE> <DEFINE TAKE ("TUPLE" X) <>>>
<OR <GASSIGNED? DROP> <DEFINE DROP ("TUPLE" X) <>>>
<OR <GASSIGNED? ROOM-DESC> <DEFINE ROOM-DESC ("TUPLE" X) <>>>
<OR <GASSIGNED? LAMP-OFF> <DEFINE LAMP-OFF ("TUPLE" X) <>>>
<OR <GASSIGNED? WALK> <DEFINE WALK ("TUPLE" X) <>>>
<OR <GASSIGNED? PUTTER> <DEFINE PUTTER ("TUPLE" X) <>>>
<OR <GASSIGNED? INVENT> <DEFINE INVENT ("TUPLE" X) <>>>
<OR <GASSIGNED? LEAPER> <DEFINE LEAPER ("TUPLE" X) <>>>
<OR <GASSIGNED? LAMP-ON> <DEFINE LAMP-ON ("TUPLE" X) <>>>
<OR <GASSIGNED? SINBAD> <DEFINE SINBAD ("TUPLE" X) <>>>
<OR <GASSIGNED? PRAYER> <DEFINE PRAYER ("TUPLE" X) <>>>
<OR <GASSIGNED? MOVE> <DEFINE MOVE ("TUPLE" X) <>>>
<OR <GASSIGNED? FINISH> <DEFINE FINISH ("TUPLE" X) <>>>
<OR <GASSIGNED? READER> <DEFINE READER ("TUPLE" X) <>>>
<OR <GASSIGNED? DO-RESTORE> <DEFINE DO-RESTORE ("TUPLE" X) <>>>
<OR <GASSIGNED? DO-SAVE> <DEFINE DO-SAVE ("TUPLE" X) <>>>
<OR <GASSIGNED? DO-SCRIPT> <DEFINE DO-SCRIPT ("TUPLE" X) <>>>
<OR <GASSIGNED? FIND> <DEFINE FIND ("TUPLE" X) <>>>
<OR <GASSIGNED? TREAS> <DEFINE TREAS ("TUPLE" X) <>>>
<OR <GASSIGNED? DO-UNSCRIPT> <DEFINE DO-UNSCRIPT ("TUPLE" X) <>>>
<OR <GASSIGNED? FILL> <DEFINE FILL ("TUPLE" X) <>>>
<OR <GASSIGNED? HELP> <DEFINE HELP ("TUPLE" X) <>>>
<OR <GASSIGNED? INFO> <DEFINE INFO ("TUPLE" X) <>>>
<OR <GASSIGNED? SCORE> <DEFINE SCORE ("TUPLE" X) <>>>
<OR <GASSIGNED? WELL> <DEFINE WELL ("TUPLE" X) <>>>

;"---- VOCABULARY ----  directions first: MAZER's EXIT refuses a
  direction it cannot find in ,WORDS."
;"World initialisation.  This block stood in a boot file of ours until the
  December sources showed where it belongs: MITDDC dung.56 -- a REAL era
  dungeon file, five months on -- opens with exactly this, before its
  vocabulary and its constructors:

      <SETG WORDS <OR <GET WORDS OBLIST> <MOBLIST WORDS 23>>>
      <SETG OBJECT-OBL <OR <GET OBJECTS OBLIST> <MOBLIST OBJECTS>>>
      <SETG ROOM-OBL <OR <GET ROOMS OBLIST> <MOBLIST ROOMS>>>
      <SETG ACTORS ()>  <SETG STARS ()>   ... <SETG ROOMS ()>
      <SETG OBJECTS ()>

  Nothing in the five compiled units can do it -- mazer only READS the
  oblists and APPENDS to the lists -- so the dungeon file is where it
  has to live.  Inference from the later generation, not something this
  image can attest: a dungeon file leaves data behind, not code.
  (The lists are this era's, not December's: WEAPONS, NASTIES, VICTIMS,
  DEMONS, SACRED-PLACES and RANDOM-LIST rather than ACTORS and STARS.)"

<SETG WORDS <MOBLIST WORDS 79>>
<SETG OBJECT-OBL <MOBLIST OBJECTS 79>>
<SETG ROOM-OBL <MOBLIST ROOMS 79>>
<SETG ROOMS ()>
<SETG OBJECTS ()>
<SETG WEAPONS ()>
<SETG NASTIES ()>
<SETG VICTIMS ()>
<SETG DEMONS ()>
<SETG SACRED-PLACES ()>
<SETG RANDOM-LIST ()>

;"The three state flags no CEXIT names.  CEXIT initialises the flag it
  names -- <SETG .ATM .FLAG>, default <> -- which is why the fourteen
  CEXIT flags need no entry here and these three do.  Both June images
  carry all three assigned FALSE (type 21) while our built worlds left
  them unbound (type 7), and an unbound cell is not FALSE: compiled code
  reading it gets the marker word, so MIRROR-MIRROR's
  <AND <NOT ,MIRROR-MUNG!-FLAG> ...> guard failed and `rub mirror' munged
  the mirror instead of teleporting -- no MIRR1, no CAVE1, no Atlantis,
  no trident.  GATE-FLAG is read by DAM-ROOM's LOOK arm and ECHO-FLAG by
  ECHO-ROOM.  Found by the zork-player session against the compiled world;
  the interpreted harness had been seeding these, which is exactly why
  only the compiled world could show it.  This file is FLOADed, never
  compiled, so no NBIN moves.  VISON and VISOFF stay unassigned -- they
  are unbound in the IMAGES too."
<SETG ECHO-FLAG!-FLAG <>>
<SETG GATE-FLAG!-FLAG <>>
<SETG MIRROR-MUNG!-FLAG <>>

;"DELIBERATE DEVIATION -- see CHANGES.md.  The era does NOT assign these.
  DAM-ROOM toggles the trunk's visibility with <ORB <OFLAGS .X> ,VISON> and
  <ANDB <OFLAGS .X> ,VISOFF>, but defs.mud defines the values one name away,
  as OVISON (1) and OVISOFF (-2) -- the same shape as MAZE-11 naming
  GRATE!-WORDS where the object lives in GRATE!-OBJECTS.  Both June images
  carry VISON and VISOFF UNASSIGNED; July has no such atom at all.

  Compiled code reads the cell without checking, so the era ORs the
  unassigned marker -- all ones -- into the trunk's OFLAGS and sets every
  bit rather than one.  Harmless there: the tape opens the dam and takes the
  coffin for 43 points, the same 43 an interpreted copy reports WITH the
  assignment, and no divergence appears anywhere in a 546-line route.

  But INTERPRETED execution faults, and the era's own does.  Verified at a
  listener over the unmodified 12 Jun tape:

      ,OVISON   1        ,OVISOFF  -2        <GASSIGNED? VISON>  #FALSE
      ,VISON    *ERROR* UNASSIGNED-VARIABLE VISON GVAL

  So a 1977 developer evaluating <DAM-ROOM> at their own MUDDLE hit this
  exact error.  Assigning the values the source already defines makes the
  dam path work under any interpreter, at the cost of a real narrowing: the
  ORB now sets bit 1 where the image sets all bits.  Nothing in the game
  tests the others on the trunk."
<SETG VISON 1>
<SETG VISOFF -2>

<ADD-DIRECTION "CLIMB">
<ADD-DIRECTION "CROSS">
<SYNONYM "CROSS" "TRAVE">
<ADD-DIRECTION "DOWN">
<SYNONYM "DOWN" "D">
<ADD-DIRECTION "EAST">
<SYNONYM "EAST" "E">
<ADD-DIRECTION "ENTER">
<SYNONYM "ENTER" "IN">
<ADD-DIRECTION "EXIT">
<SYNONYM "EXIT" "LEAVE" "OUT">
<ADD-DIRECTION "NE">
<ADD-DIRECTION "NORTH">
<SYNONYM "NORTH" "N">
<ADD-DIRECTION "NW">
<ADD-DIRECTION "SE">
<ADD-DIRECTION "SOUTH">
<SYNONYM "SOUTH" "S">
<ADD-DIRECTION "SW">
<ADD-DIRECTION "UP">
<SYNONYM "UP" "U">
<ADD-DIRECTION "WEST">
<SYNONYM "WEST" "W">

<ADD-BUZZ "A">
<ADD-BUZZ "AN">
<ADD-BUZZ "AT">
<ADD-BUZZ "OVER">
<ADD-BUZZ "THE">
<ADD-BUZZ "THIS">
<ADD-BUZZ "TO">
<ADD-BUZZ "TURN">

;"GRATE is on the June images' WORDS oblist with an EMPTY value slot -- both
  words zero, where every other word holds a LOCI at its global cell.  That
  is what a bare ADD-WORD leaves behind: interned, never SETG'd.  July has
  no such word."
<ADD-WORD "GRATE">

<ADD-ACTION "MUNG" ,ACT-HACK 0 "" T 2>
<SYNONYM "MUNG" "ATTAC" "BITE" "BREAK" "CLOBB" "DAMAG" "FROB" "HACK" "HIT" "HURT" "INJUR" "JAB" "KICK" "KILL" "POKE" "TAUNT">
<ADD-ACTION "RUB" ,ACT-HACK 0 "" T 2>
<SYNONYM "RUB" "CARES" "FONDL" "TOUCH">
<ADD-ACTION "TAKE" ,TAKE 0 "Take what?" T 2>
<SYNONYM "TAKE" "CARRY" "GET" "HOLD">
<ADD-ACTION "THROW" ,DROP 0 "Throw what?" T 2>
<SYNONYM "THROW" "CHUCK" "HURL">
;"CLOSE is a SYNONYM of PLUG here, not a registration of its own: both words
  reach ONE vector object in both June images and its word slot names PLUG.
  July's CLOSE is its own verb, on ,CLOSER."
<ADD-ACTION "PLUG" ,ACT-HACK 0 "" T 2>
<SYNONYM "PLUG" "CLOSE" "CORK" "PATCH" "STOP">
<ADD-ACTION "LOOK" ,ROOM-DESC 0 "" T 2>
<SYNONYM "LOOK" "DESCR">
<ADD-ACTION "GIVE" ,DROP 0 "Give what?" T 2>
<SYNONYM "GIVE" "DONAT" "HAND">
;"DROP read from the image: VERB [DROP ,DROP 0 "Drop what?" T 2] at the
  atom the verb emitter missed -- no synonyms share its vector."
<ADD-ACTION "DROP" ,DROP 0 "Drop what?" T 2>
<ADD-ACTION "EXORC" ,ACT-HACK 0 "" T 2>
<SYNONYM "EXORC" "XORCI">
<ADD-ACTION "OFF" ,LAMP-OFF 0 "" T 2>
<SYNONYM "OFF" "EXTIN">
<ADD-ACTION "UNTIE" ,ACT-HACK 1 "Untie what?" T 2>
<SYNONYM "UNTIE" "FREE" "RELEA">
<ADD-ACTION "WALK" ,WALK 1 "" <> 1>
<SYNONYM "WALK" "GO" "RUN">
<ADD-ACTION "INVEN" ,INVENT 0 "" T 2>
<SYNONYM "INVEN" "LIST">
<ADD-ACTION "JUMP" ,LEAPER 0 "" T 2>
<SYNONYM "JUMP" "LEAP" "VAULT">
<ADD-ACTION "TIE" ,ACT-HACK 1 "Tie what?" T 2>
<SYNONYM "TIE" "KNOT">
<ADD-ACTION "ON" ,LAMP-ON 0 "" T 2>
<SYNONYM "ON" "LIGHT">
<ADD-ACTION "OPEN" ,ACT-HACK 0 "" T 2>
<ADD-ACTION "PRAY" ,PRAYER 0 "" T 2>
<ADD-ACTION "PUSH" ,ACT-HACK 1 "Push what?" T 2>
<SYNONYM "PUSH" "SHOVE">
<ADD-ACTION "MOVE" ,MOVE 0 "Move what?" T 2>
<SYNONYM "MOVE" "PULL" "LIFT">
<ADD-ACTION "QUIT" ,FINISH 0 "" T 2>
<ADD-ACTION "READ" ,READER 1 "Read what?" T 2>
<SYNONYM "READ" "SCAN" "SKIM">
<ADD-ACTION "POUR" ,DROP 0 "Pour what?" T 2>
<SYNONYM "POUR" "SPILL">
;"POUR is registered TWICE.  SPILL's vector is a DIFFERENT object from POUR's
  in all three images -- SYNONYM copies <GVAL>, so a synonym and its master are
  ONE object -- and SPILL's copy still carries 0 arguments where POUR's carries
  1.  Only a second ADD-ACTION, made after the synonym was taken, leaves that
  state behind."
<ADD-ACTION "POUR" ,DROP 1 "Pour what?" T 2>
<ADD-ACTION "TEMPL" ,TREAS 0 "" T 2>
;"WALK-IN's action is the interpreter's own TIME SUBR, not <>: the slot holds a
  #SUBR at pure address 727265 in all three images, and a bare MDL 54 listener
  names that address TIME (out/differential/subr-addresses.txt)."
<ADD-ACTION "WALK-IN" ,TIME 0 "" T 2>
<ADD-ACTION "WAVE" ,ACT-HACK 1 "Wave what?" T 2>

;"Registrations the image has and this file did not.  Each one is read from
  the image's own verb table: the word atom's value is a LOCI at the global
  cell holding <VERB [word fcn args prompt action? max-args]>, so word,
  action, argument count, prompt and both trailing values are attested, not
  guessed.  A word whose vector is SHARED with another word's is a SYNONYM
  (SYNONYM copies <GVAL> verbatim, so the two names reach one object); a word
  with a vector of its own is a fresh ADD-ACTION.  That test is what splits
  the list below from the synonyms folded into the lines above."
<ADD-ACTION "FILL" ,FILL 0 "" T 2>
<ADD-ACTION "HELP" ,HELP 0 "" T 2>
<ADD-ACTION "INFO" ,INFO 0 "" T 2>
<ADD-ACTION "SCORE" ,SCORE 0 "" T 2>
<ADD-ACTION "SINBA" ,SINBAD 0 "" T 2>
<ADD-ACTION "TREAS" ,TREAS 0 "" T 2>
<ADD-ACTION "WELL" ,WELL 0 "" T 2>

;"Pre-create every room and object, in the order the image has them, so
  that ,ROOMS and ,OBJECTS come out in that order and the constructor
  calls below can name anything freely."
<FIND-ROOM "CAROU">
<FIND-ROOM "MTROL">
<FIND-ROOM "RAVI1">
<FIND-ROOM "PASS1">
<FIND-ROOM "NHOUS">
<FIND-ROOM "SHOUS">
<FIND-ROOM "FORE1">
<FIND-ROOM "WHOUS">
<FIND-ROOM "EHOUS">
<FIND-ROOM "FORE3">
<FIND-ROOM "FORE2">
<FIND-ROOM "KITCH">
<FIND-ROOM "CLEAR">
<FIND-ROOM "LROOM">
<FIND-ROOM "ATTIC">
<FIND-ROOM "BLROO">
<FIND-ROOM "CELLA">
<FIND-ROOM "CHAS2">
<FIND-ROOM "CRAW4">
<FIND-ROOM "MAZE1">
<FIND-ROOM "MAZE2">
<FIND-ROOM "MAZE4">
<FIND-ROOM "MAZE3">
<FIND-ROOM "MAZE5">
<FIND-ROOM "DEAD1">
<FIND-ROOM "DEAD2">
<FIND-ROOM "MAZE6">
<FIND-ROOM "MAZE7">
<FIND-ROOM "MAZE9">
<FIND-ROOM "MAZ14">
<FIND-ROOM "MAZE8">
<FIND-ROOM "MAZ15">
<FIND-ROOM "DEAD3">
<FIND-ROOM "MAZ11">
<FIND-ROOM "MAZ10">
<FIND-ROOM "MAZ13">
<FIND-ROOM "MAZ12">
<FIND-ROOM "DEAD4">
<FIND-ROOM "CYCLO">
<FIND-ROOM "RESES">
<FIND-ROOM "CHAS1">
<FIND-ROOM "CRAW1">
<FIND-ROOM "DOME">
<FIND-ROOM "EGYPT">
<FIND-ROOM "RESEN">
<FIND-ROOM "CANY1">
<FIND-ROOM "STREA">
<FIND-ROOM "ATLAN">
<FIND-ROOM "ICY">
<FIND-ROOM "RUBYR">
<FIND-ROOM "CAVE1">
<FIND-ROOM "DAM">
<FIND-ROOM "CHAS3">
<FIND-ROOM "PASS5">
<FIND-ROOM "CAVE3">
<FIND-ROOM "ECHO">
<FIND-ROOM "PASS3">
<FIND-ROOM "CRAW2">
<FIND-ROOM "MIRR1">
<FIND-ROOM "PASS4">
<FIND-ROOM "CRAW3">
<FIND-ROOM "CAVE2">
<FIND-ROOM "MIRR2">
<FIND-ROOM "LLD1">
<FIND-ROOM "MGRAI">
<FIND-ROOM "SLIDE">
<FIND-ROOM "MTORC">
<FIND-ROOM "STUDI">
<FIND-ROOM "GALLE">
<FIND-ROOM "CAVE4">
<FIND-ROOM "DEAD5">
<FIND-ROOM "DEAD6">
<FIND-ROOM "RIDDL">
<FIND-ROOM "MPEAR">
<FIND-ROOM "LLD2">
<FIND-ROOM "TEMP1">
<FIND-ROOM "TEMP2">
<FIND-ROOM "LOBBY">
<FIND-ROOM "MAINT">
<FIND-ROOM "TREAS">

<FIND-OBJ "WINDO">
<FIND-OBJ "FOOD">
<FIND-OBJ "BOTTL">
<FIND-OBJ "TROPH">
<FIND-OBJ "WATER">
<FIND-OBJ "ROPE">
<FIND-OBJ "KNIFE">
<FIND-OBJ "DOOR">
<FIND-OBJ "LAMP">
<FIND-OBJ "RUG">
<FIND-OBJ "PILE">
<FIND-OBJ "TROLL">
<FIND-OBJ "BONES">
<FIND-OBJ "BAGCO">
<FIND-OBJ "KEYS">
<FIND-OBJ "BAR">
<FIND-OBJ "PEARL">
<FIND-OBJ "GRATE">
<FIND-OBJ "TRUNK">
<FIND-OBJ "COFFI">
<FIND-OBJ "ICE">
<FIND-OBJ "REFLE">
<FIND-OBJ "GHOST">
<FIND-OBJ "RUBY">
<FIND-OBJ "TRIDE">
<FIND-OBJ "TORCH">
<FIND-OBJ "GRAIL">
<FIND-OBJ "BELL">
<FIND-OBJ "BOOK">
<FIND-OBJ "CANDL">
<FIND-OBJ "DAM">
<FIND-OBJ "BOLT">
<FIND-OBJ "BUBBL">
<FIND-OBJ "MATCH">
<FIND-OBJ "GUIDE">
<FIND-OBJ "BUTTO">
<FIND-OBJ "LEAK">
<FIND-OBJ "PUTTY">
<FIND-OBJ "WRENC">
<FIND-OBJ "SCREW">
<FIND-OBJ "CYCLO">
<FIND-OBJ "CHALI">
<FIND-OBJ "PAINT">
<FIND-OBJ "THIEF">

;"stubs for June action routines absent from the July stub list"
<OR <GASSIGNED? OBJECT-ZORK> <DEFINE OBJECT-ZORK ("TUPLE" X) <>>>
<OR <GASSIGNED? ROBBER> <DEFINE ROBBER ("TUPLE" X) <>>>

;"---- ROOMS: 80 records, image creation order ----"

<ROOM "CAROU"
      "You are in a circular room, with passages off in eight directions.
Your compass needle is spinning wildly, and you can't get your bearings."
      "Round room"
      <>
      <EXIT "NORTH" <CEXIT "FROBOZZ" "CAVE4" "">
            "SOUTH" <CEXIT "FROBOZZ" "CAVE4" "">
            "EAST" <CEXIT "FROBOZZ" "MGRAI" "">
            "WEST" <CEXIT "FROBOZZ" "PASS1" "">
            "NW" <CEXIT "FROBOZZ" "CANY1" "">
            "NE" <CEXIT "FROBOZZ" "PASS5" "">
            "SE" <CEXIT "FROBOZZ" "PASS4" "2">
            "SW" <CEXIT "FROBOZZ" "MAZE1" "">
            "OUT" <CEXIT "FROBOZZ" "PASS3" "">>
      ()
      CAROUSEL-ROOM
      0>

<ROOM "MTROL"
      "You are in a small room with passages off in all directions.  Bloodstains
and deep scratches (perhaps made by an axe) mar the walls."
      "The Troll Room"
      <>
      <EXIT "WEST" "CELLA"
            "EAST" <CEXIT "TROLL-FLAG" "CRAW4" "The troll fends you off with a menacing gesture.">
            "NORTH" <CEXIT "TROLL-FLAG" "PASS1" "The troll fends you off with a menacing gesture.">
            "SOUTH" <CEXIT "TROLL-FLAG" "MAZE1" "The troll fends you off with a menacing gesture.">>
      (<FIND-OBJ "TROLL">)
      <>
      0>

<ROOM "RAVI1"
      "You are in a deep ravine at a crossing with a east-west crawlway.  Some
stone steps are at the south of the ravine and a steep staircase descends."
      "Deep Ravine"
      <>
      <EXIT "SOUTH" "PASS1"
            "DOWN" "RESES"
            "EAST" "CHAS1"
            "WEST" "CRAW1">
      ()
      <>
      0>

<ROOM "PASS1"
      "You are in a narrow east-west passageway.  There is a narrow stairway
leading down at the north end of the room."
      "East-West Passage"
      <>
      <EXIT "EAST" "CAROU"
            "WEST" "MTROL"
            "DOWN" "RAVI1"
            "NORTH" "RAVI1">
      ()
      <>
      5>

<ROOM "NHOUS"
      "You are facing the north side of a white house.  There is no door here,
and all the windows are barred."
      "North of House."
      T
      <EXIT "WEST" "WHOUS"
            "EAST" "EHOUS"
            "NORTH" "FORE3"
            "SOUTH" <CHTYPE "The windows are all barred." NEXIT>>
      ()
      <>
      0>

<ROOM "SHOUS"
      "You are facing the south side of a white house. There is no door here,
and all the windows are barred."
      "South of House."
      T
      <EXIT "WEST" "WHOUS"
            "EAST" "EHOUS"
            "SOUTH" "FORE2"
            "NORTH" <CHTYPE "The windows are all barred." NEXIT>>
      ()
      <>
      0>

<ROOM "FORE1"
      "You are in a forest, with trees in all directions around you."
      "Forest"
      T
      <EXIT "NORTH" "FORE1"
            "EAST" "FORE3"
            "SOUTH" "FORE2"
            "WEST" "FORE1">
      ()
      <>
      0>

<ROOM "WHOUS"
      "You are in an open field west of a big white house, with a closed, locked
front door."
      "West of House."
      T
      <EXIT "NORTH" "NHOUS"
            "SOUTH" "SHOUS"
            "WEST" "FORE1"
            "EAST" <CHTYPE "The door is locked, and there is evidently no key." NEXIT>>
      ()
      <>
      0>

<ROOM "EHOUS"
      ""
      "Behind House."
      T
      <EXIT "NORTH" "NHOUS"
            "SOUTH" "SHOUS"
            "EAST" "CLEAR"
            "WEST" <CEXIT "KITCHEN-WINDOW" "KITCH">
            "ENTER" <CEXIT "KITCHEN-WINDOW" "KITCH">>
      (<FIND-OBJ "WINDO">)
      EAST-HOUSE
      0>

<ROOM "FORE3"
      "You are in a dimly lit forest, with large trees all around.  To the
east, there appears to be sunlight."
      "Forest"
      T
      <EXIT "NORTH" "FORE2"
            "EAST" "CLEAR"
            "SOUTH" "CLEAR"
            "WEST" "NHOUS">
      ()
      <>
      0>

<ROOM "FORE2"
      "You are in a dimly lit forest, with large trees all around.  To the
east, there appears to be sunlight."
      "Forest"
      T
      <EXIT "NORTH" "SHOUS"
            "EAST" "CLEAR"
            "SOUTH" "FORE2"
            "WEST" "FORE1">
      ()
      <>
      0>

<ROOM "KITCH"
      ""
      "Kitchen"
      T
      <EXIT "EAST" <CEXIT "KITCHEN-WINDOW" "EHOUS">
            "WEST" "LROOM"
            "EXIT" <CEXIT "KITCHEN-WINDOW" "EHOUS">
            "UP" "ATTIC"
            "DOWN" <CHTYPE "Only Santa Claus climbs down chimneys." NEXIT>>
      (<FIND-OBJ "WINDO"> <FIND-OBJ "FOOD"> <FIND-OBJ "BOTTL">)
      KITCHEN
      10>

<ROOM "CLEAR"
      ""
      "Clearing"
      T
      <EXIT "SW" "EHOUS"
            "NORTH" "CLEAR"
            "EAST" "CLEAR"
            "WEST" "FORE3"
            "SOUTH" "FORE2"
            "DOWN" <CEXIT "KEY-FLAG" "MAZ11">>
      (<FIND-OBJ "GRATE"> <FIND-OBJ "PILE">)
      CLEARING
      0>

<ROOM "LROOM"
      ""
      "Living Room"
      T
      <EXIT "EAST" "KITCH"
            "WEST" <CEXIT "MAGIC-FLAG" "BLROO" "The door is nailed shut.">
            "DOWN" <CEXIT "TRAP-DOOR" "CELLA">>
      (<FIND-OBJ "DOOR"> <FIND-OBJ "TROPH"> <FIND-OBJ "LAMP"> <FIND-OBJ "RUG">)
      LIVING-ROOM
      0>

<ROOM "ATTIC"
      "You are in the attic.  The only exit is stairs that lead down."
      "Attic"
      <>
      <EXIT "DOWN" "KITCH">
      (<FIND-OBJ "ROPE"> <FIND-OBJ "KNIFE">)
      <>
      0>

<ROOM "BLROO"
      "You are in a long passage.  To the south is one entrance.  On the east there
is an old wooden door, with a large hole in it (about cyclops sized)."
      "Strange Passage"
      <>
      <EXIT "SOUTH" "CYCLO"
            "EAST" "LROOM">
      ()
      <>
      10>

<ROOM "CELLA"
      ""
      "Cellar"
      <>
      <EXIT "EAST" "MTROL"
            "SOUTH" "CHAS2"
            "UP" <CHTYPE "The trap door has been barred from the other side." NEXIT>
            "WEST" <CHTYPE "You try to ascend the ramp, but it is impossible, and you slide back down." NEXIT>>
      (<FIND-OBJ "DOOR">)
      CELLAR
      25>

<ROOM "CHAS2"
      "You are on the west edge of a chasm, the bottom of which cannot be
seen. The east side is sheer rock, providing no exits.  A narrow passage
goes west, and the path you are on continues to the north and south."
      "West of Chasm"
      <>
      <EXIT "WEST" "CELLA"
            "NORTH" "CRAW4"
            "SOUTH" "GALLE"
            "DOWN" <CHTYPE "The chasm probably leads straight to the infernal regions." NEXIT>>
      ()
      <>
      0>

<ROOM "CRAW4"
      "You are in a north-south crawlway; a passage goes to the east also.
There is a hole above, but it provides no opportunities for climbing."
      "North-South Crawlway"
      <>
      <EXIT "NORTH" "CHAS2"
            "SOUTH" "STUDI"
            "EAST" "MTROL"
            "UP" <CHTYPE "Not even a human fly could get up it." NEXIT>>
      ()
      <>
      0>

<ROOM "MAZE1"
      "You are in a maze of twisty little passages, all alike."
      "You are in a maze of twisty little passages, all alike."
      <>
      <EXIT "WEST" "MTROL"
            "NORTH" "MAZE1"
            "SOUTH" "MAZE2"
            "EAST" "MAZE4">
      ()
      <>
      0>

<ROOM "MAZE2"
      "You are in a maze of twisty little passages, all alike."
      "You are in a maze of twisty little passages, all alike."
      <>
      <EXIT "SOUTH" "MAZE1"
            "NORTH" "MAZE4"
            "EAST" "MAZE3">
      ()
      <>
      0>

<ROOM "MAZE4"
      "You are in a maze of twisty little passages, all alike."
      "You are in a maze of twisty little passages, all alike."
      <>
      <EXIT "WEST" "MAZE3"
            "NORTH" "MAZE1"
            "EAST" "DEAD1">
      ()
      <>
      0>

<ROOM "MAZE3"
      "You are in a maze of twisty little passages, all alike."
      "You are in a maze of twisty little passages, all alike."
      <>
      <EXIT "WEST" "MAZE2"
            "NORTH" "MAZE4"
            "UP" "MAZE5">
      ()
      <>
      0>

<ROOM "MAZE5"
      "You are in a maze of twisty little passages, all alike."
      "You are in a maze of twisty little passages, all alike."
      <>
      <EXIT "EAST" "DEAD2"
            "NORTH" "MAZE3"
            "SW" "MAZE6">
      (<FIND-OBJ "BONES"> <FIND-OBJ "BAGCO"> <FIND-OBJ "KEYS">)
      <>
      0>

<ROOM "DEAD1"
      "Dead end."
      "Dead end."
      <>
      <EXIT "SOUTH" "MAZE4">
      ()
      <>
      0>

<ROOM "DEAD2"
      "Dead end."
      "Dead end."
      <>
      <EXIT "WEST" "MAZE5">
      ()
      <>
      0>

<ROOM "MAZE6"
      "You are in a maze of twisty little passages, all alike."
      "You are in a maze of twisty little passages, all alike."
      <>
      <EXIT "DOWN" "MAZE5"
            "EAST" "MAZE7"
            "WEST" "MAZE6"
            "UP" "MAZE9">
      ()
      <>
      0>

<ROOM "MAZE7"
      "You are in a maze of twisty little passages, all alike."
      "You are in a maze of twisty little passages, all alike."
      <>
      <EXIT "UP" "MAZ14"
            "WEST" "MAZE6"
            "NE" "DEAD1"
            "EAST" "MAZE8"
            "SOUTH" "MAZ15">
      ()
      <>
      0>

<ROOM "MAZE9"
      "You are in a maze of twisty little passages, all alike."
      "You are in a maze of twisty little passages, all alike."
      <>
      <EXIT "NORTH" "MAZE6"
            "EAST" "MAZ11"
            "DOWN" "MAZ10"
            "SOUTH" "MAZ13"
            "WEST" "MAZ12"
            "NW" "MAZE9">
      ()
      <>
      0>

<ROOM "MAZ14"
      "You are in a maze of twisty little passages, all alike."
      "You are in a maze of twisty little passages, all alike."
      <>
      <EXIT "WEST" "MAZ15"
            "NW" "MAZ14"
            "NE" "MAZE7"
            "SOUTH" "MAZE7">
      ()
      <>
      0>

<ROOM "MAZE8"
      "You are in a maze of twisty little passages, all alike."
      "You are in a maze of twisty little passages, all alike."
      <>
      <EXIT "NE" "MAZE7"
            "WEST" "MAZE8"
            "SE" "DEAD3">
      ()
      <>
      0>

<ROOM "MAZ15"
      "You are in a maze of twisty little passages, all alike."
      "You are in a maze of twisty little passages, all alike."
      <>
      <EXIT "WEST" "MAZ14"
            "SOUTH" "MAZE7"
            "NE" "CYCLO">
      ()
      <>
      0>

<ROOM "DEAD3"
      "Dead end."
      "Dead end."
      <>
      <EXIT "NORTH" "MAZE8">
      ()
      <>
      0>

<ROOM "MAZ11"
      ""
      "You are in a maze of twisty little passages, all alike."
      <>
      <EXIT "DOWN" "MAZ10"
            "NW" "MAZ13"
            "SW" "MAZ12"
            "UP" <CEXIT "KEY-FLAG" "CLEAR" "The grating is locked">>
      (<FIND-OBJ "GRATE">)
      MAZE-11
      0>

<ROOM "MAZ10"
      "You are in a maze of twisty little passages, all alike."
      "You are in a maze of twisty little passages, all alike."
      <>
      <EXIT "EAST" "MAZE9"
            "WEST" "MAZ13"
            "UP" "MAZ11">
      ()
      <>
      0>

<ROOM "MAZ13"
      "You are in a maze of twisty little passages, all alike."
      "You are in a maze of twisty little passages, all alike."
      <>
      <EXIT "EAST" "MAZE9"
            "DOWN" "MAZ12"
            "SOUTH" "MAZ10"
            "WEST" "MAZ11">
      ()
      <>
      0>

<ROOM "MAZ12"
      "You are in a maze of twisty little passages, all alike."
      "You are in a maze of twisty little passages, all alike."
      <>
      <EXIT "WEST" "MAZE5"
            "SW" "MAZ11"
            "EAST" "MAZ13"
            "UP" "MAZE9"
            "NORTH" "DEAD4">
      ()
      <>
      0>

<ROOM "DEAD4"
      "Dead end."
      "Dead end."
      <>
      <EXIT "SOUTH" "MAZ12">
      ()
      <>
      0>

<ROOM "CYCLO"
      ""
      "Cyclops Room"
      <>
      <EXIT "WEST" "MAZ15"
            "NORTH" <CEXIT "MAGIC-FLAG" "BLROO" "The north wall is solid rock.">
            "UP" <CEXIT "CYCLOPS-FLAG" "TREAS" "The cyclops doesn't look like he'll let you past.">>
      (<FIND-OBJ "CYCLO">)
      CYCLOPS-ROOM
      0>

<ROOM "RESES"
      ""
      "Reservoir South"
      <>
      <EXIT "SOUTH" <CEXIT "EGYPT-FLAG" "RAVI1" "The coffin will not fit through this passage." T>
            "WEST" "STREA"
            "CROSS" <CEXIT "LOW-TIDE" "RESEN" "You are not equipped for swimming.">
            "NORTH" <CEXIT "LOW-TIDE" "RESEN" "You are not equipped for swimming.">
            "UP" <CEXIT "EGYPT-FLAG" "CANY1" "The stairs are too steep for carrying the coffin." T>>
      (<FIND-OBJ "TRUNK">)
      RESERVOIR-SOUTH
      0>

<ROOM "CHAS1"
      "A chasm runs southwest to northeast.  You are on the south edge; the
path exits to the south and to the east."
      "Chasm"
      <>
      <EXIT "SOUTH" "RAVI1"
            "EAST" "PASS5"
            "DOWN" <CHTYPE "Are you out of your mind?" NEXIT>>
      ()
      <>
      0>

<ROOM "CRAW1"
      "You are in a crawlway with a three-foot high ceiling.  Your footing is
very unsure here due to the assortment of rocks underfoot.  Passages can be
seen in the east, west, and northwest corners of the passage."
      "Rocky Crawl"
      <>
      <EXIT "WEST" "RAVI1"
            "EAST" "DOME"
            "NW" "EGYPT">
      ()
      <>
      0>

<ROOM "DOME"
      ""
      "Dome Room"
      <>
      <EXIT "EAST" "CRAW1"
            "DOWN" <CEXIT "DOME-FLAG" "MTORC" "You cannot go down without fracturing many bones.">
            "CLIMB" <CEXIT "DOME-FLAG" "MTORC" "You cannot go down without fracturing many bones.">>
      ()
      DOME-ROOM
      0>

<ROOM "EGYPT"
      "You are in a room which looks like an Egyptian tomb."
      "Egyptian Room"
      <>
      <EXIT "UP" "ICY"
            "EAST" <CEXIT "EGYPT-FLAG" "CRAW1" "The passage is too narrow to accomodate coffins." T>>
      (<FIND-OBJ "COFFI">)
      <>
      0>

<ROOM "RESEN"
      ""
      "Reservoir North"
      <>
      <EXIT "NORTH" "ATLAN"
            "CROSS" <CEXIT "LOW-TIDE" "RESES" "You are not equipped for swimming.">
            "SOUTH" <CEXIT "LOW-TIDE" "RESES" "You are not equipped for swimming.">>
      ()
      RESERVOIR-NORTH
      0>

<ROOM "CANY1"
      "You are along the south edge of a deep canyon.  Passages lead off
to the east, south, and southeast.  You can here the sound of
flowing water below."
      "Deep Canyon"
      <>
      <EXIT "SE" "RESES"
            "EAST" "DAM"
            "SOUTH" "CAROU">
      ()
      <>
      0>

<ROOM "STREA"
      "You are standing on a path alongside a flowing stream.  The path
travels to the north and the east."
      "Stream"
      <>
      <EXIT "EAST" "RESES"
            "NORTH" "ICY">
      ()
      <>
      0>

<ROOM "ATLAN"
      "You are in an ancient room, long buried by the Reservoir."
      "Atlantis Room"
      <>
      <EXIT "SE" "RESEN"
            "UP" "CAVE1">
      (<FIND-OBJ "TRIDE">)
      <>
      0>

<ROOM "ICY"
      ""
      "Glacier Room"
      <>
      <EXIT "NORTH" "STREA"
            "EAST" "EGYPT"
            "WEST" <CEXIT "GLACIER-FLAG" "RUBYR">>
      (<FIND-OBJ "ICE">)
      GLACIER-ROOM
      0>

<ROOM "RUBYR"
      "You are in a small chamber behind the remains of the Great Glacier."
      "Ruby Room"
      <>
      <EXIT "SOUTH" "ICY">
      (<FIND-OBJ "RUBY">)
      <>
      0>

<ROOM "CAVE1"
      "You are in a small cave with an entrance to the north and a stairway
leading down."
      "Cave"
      <>
      <EXIT "NORTH" "MIRR1"
            "DOWN" "ATLAN">
      ()
      <>
      0>

<ROOM "DAM"
      ""
      "Dam"
      <>
      <EXIT "SOUTH" "CANY1"
            "EAST" "CAVE3"
            "NORTH" "LOBBY">
      (<FIND-OBJ "DAM"> <FIND-OBJ "BOLT"> <FIND-OBJ "BUBBL">)
      DAM-ROOM
      0>

<ROOM "CHAS3"
      "A chasm, evidently produced by an ancient river, runs through the
cave here.  Passages lead off in all directions."
      "Ancient Chasm"
      <>
      <EXIT "SOUTH" "ECHO"
            "EAST" "CHAS3"
            "NORTH" "DEAD5"
            "WEST" "DEAD6">
      ()
      <>
      0>

<ROOM "PASS5"
      "You are in a high north-south passage, which forks to the northeast."
      "North-South Passage"
      <>
      <EXIT "NORTH" "CHAS1"
            "NE" "ECHO"
            "SOUTH" "CAROU">
      ()
      <>
      0>

<ROOM "CAVE3"
      "You are in a cave.  Passages exit to the south and to the east, but the
cave narrows to a tiny crack to the west.  The earth is particularly
damp here."
      "Damp Cave"
      <>
      <EXIT "SOUTH" "ECHO"
            "EAST" "DAM"
            "WEST" <CHTYPE "It is too narrow for most insects." NEXIT>>
      ()
      <>
      0>

<ROOM "ECHO"
      "You are in a large room with a ceiling which cannot be detected from
the ground. There is a narrow passage from east to west and a stone
stairway leading upward.  The room is extremely noisy.  In fact, it is
difficult to hear yourself think."
      "Loud Room"
      <>
      <EXIT "EAST" "CHAS3"
            "WEST" "PASS5"
            "UP" "CAVE3">
      (<FIND-OBJ "BAR">)
      ECHO-ROOM
      0>

<ROOM "PASS3"
      "You are in a cold and damp corridor where a long east-west passageway
intersects with a northward path."
      "Cold Passage"
      <>
      <EXIT "EAST" "MIRR1"
            "WEST" "SLIDE"
            "NORTH" "CRAW2">
      ()
      <>
      0>

<ROOM "CRAW2"
      "You are in a steep and narrow crawlway.  There are two exits nearby to
the south and southwest."
      "Steep Crawlway"
      <>
      <EXIT "SOUTH" "MIRR1"
            "SW" "PASS3">
      ()
      <>
      0>

<ROOM "MIRR1"
      ""
      "Mirror Room"
      <>
      <EXIT "WEST" "PASS3"
            "NORTH" "CRAW2"
            "EAST" "CAVE1">
      (<FIND-OBJ "REFLE">)
      MIRROR-ROOM
      0>

<ROOM "PASS4"
      "You are in a winding passage.  It seems that there is only an exit on the
east end although the whirring from the carousel room can be heard faintly
to the north."
      "Winding Passage"
      <>
      <EXIT "EAST" "MIRR2"
            "NORTH" <CHTYPE "You can hear the whir of the carousel room here but can find no entrance." NEXIT>>
      ()
      <>
      0>

<ROOM "CRAW3"
      "You are in a narrow crawlway.  The crawlway leads from north to south.
However the south passage divides to the south and southwest."
      "Narrow Crawlway"
      <>
      <EXIT "SOUTH" "CAVE2"
            "SW" "MIRR2"
            "NORTH" "MGRAI">
      ()
      <>
      0>

<ROOM "CAVE2"
      "You are in a tiny cave with entrances west and north, and a dark,
forbidding staircase leading down."
      "Cave"
      <>
      <EXIT "NORTH" "CRAW3"
            "WEST" "MIRR2"
            "DOWN" "LLD1">
      ()
      CAVE2-ROOM
      0>

<ROOM "MIRR2"
      ""
      "Mirror Room"
      T
      <EXIT "WEST" "PASS4"
            "NORTH" "CRAW3"
            "EAST" "CAVE2">
      (<FIND-OBJ "REFLE">)
      MIRROR-ROOM
      0>

<ROOM "LLD1"
      ""
      "Entrance to Hades"
      T
      <EXIT "EAST" <CEXIT "LLD-FLAG" "LLD2">
            "UP" "CAVE2"
            "ENTER" <CEXIT "LLD-FLAG" "LLD2">>
      (<FIND-OBJ "GHOST">)
      LLD-ROOM
      0>

<ROOM "MGRAI"
      "You are standing in a small circular room with a pedestal.  A set of
stairs leads up, and passages leave to the east and west."
      "Grail Room"
      <>
      <EXIT "WEST" "CAROU"
            "EAST" "CRAW3"
            "UP" "TEMP1">
      (<FIND-OBJ "GRAIL">)
      <>
      0>

<ROOM "SLIDE"
      "You are in a small chamber, which appears to have been part of a coal
mine. On the south wall of the chamber the letters \"Granite Wall\" are
etched in the rock. To the east is a long passage and there is a steep
metal slide twisting downward. From the appearance of the slide, an
attempt to climb up it would be impossible."
      "Slide Room"
      <>
      <EXIT "EAST" "PASS3"
            "DOWN" "CELLA">
      ()
      <>
      0>

<ROOM "MTORC"
      ""
      "Torch Room"
      <>
      <EXIT "WEST" "MTORC"
            "DOWN" "CRAW4">
      (<FIND-OBJ "TORCH">)
      TORCH-ROOM
      0>

<ROOM "STUDI"
      "You are in what appears to have been an artist's studio.  The walls and
floors are splattered with paints of 69 different colors.  Strangely
enough, nothing of value is hanging here.  At the north and northwest of
the room are open doors (also covered with paint).  An extremely dark
and narrow chimney leads up from a fireplace; although you might be able
to get up it, it seems unlikely you could get back down."
      "Studio"
      <>
      <EXIT "NORTH" "CRAW4"
            "NW" "GALLE"
            "UP" <CEXIT "LIGHT-LOAD" "KITCH" "The chimney is too narrow for you and all of your baggage.">>
      ()
      STUDIO-FUNCTION
      0>

<ROOM "GALLE"
      "You are in an art gallery (apparently the painter generated more than
mess).  Most of the paintings which were here have been stolen by
vandals with exceptional taste.  The vandals left through either the
north or south exits."
      "Gallery"
      T
      <EXIT "NORTH" "CHAS2"
            "SOUTH" "STUDI">
      (<FIND-OBJ "PAINT">)
      <>
      0>

<ROOM "CAVE4"
      "You have entered a cave with passages leading north and southeast.  There
are old engravings on the walls here."
      "Engravings Cave"
      <>
      <EXIT "NORTH" "CAROU"
            "SE" "RIDDL">
      ()
      <>
      0>

<ROOM "DEAD5"
      "Dead end"
      "Dead end"
      <>
      <EXIT "SW" "CHAS3">
      ()
      <>
      0>

<ROOM "DEAD6"
      "Dead end"
      "Dead end"
      <>
      <EXIT "EAST" "CHAS3">
      ()
      <>
      0>

<ROOM "RIDDL"
      "This is a room which is bare on all sides.  There is an exit down.  To the east is a
great door made of stone.  Above the stone, the following words are written:
'No man shall enter this room without solving this riddle:
  What is tall as a house,
	  round as a cup, 
	  and all the king's horses can't draw it up?'"
      "Riddle Room"
      <>
      <EXIT "DOWN" "CAVE4"
            "EAST" <CEXIT "RIDDLE-FLAG" "MPEAR" "Your way is blocked by an invisible force.">>
      ()
      <>
      0>

<ROOM "MPEAR"
      "This is a room the size of a broom closet which appears to be
a dead end.  The only exit is to the west."
      "Pearl Room"
      <>
      <EXIT "EXIT" "RIDDL"
            "WEST" "RIDDL">
      (<FIND-OBJ "PEARL">)
      <>
      0>

<ROOM "LLD2"
      "You have entered the Land of the Living Dead, a large desolate room.
Although it is apparently uninhabited, you can hear the sounds of
thousands of lost souls weeping and moaning.  In the east corner are
stacked the remains of dozens of previous adventurers who were less
fortunate than yourself (so far)."
      "Land of the Living Dead"
      T
      <EXIT "EXIT" "LLD1"
            "WEST" "LLD1">
      ()
      <>
      30>

<ROOM "TEMP1"
      "You are in the west end of a large temple.  On the south wall is an 
ancient inscription, probably a prayer in a long-forgotten language. 
The north wall is granite.  The entrance at the west end of the room is
through huge marble pillars."
      "Temple"
      T
      <EXIT "WEST" "MGRAI"
            "EAST" "TEMP2">
      (<FIND-OBJ "BELL">)
      <>
      0>

<ROOM "TEMP2"
      "You are in the east end of a large temple.  In front of you is what
appears to be an altar."
      "Altar"
      T
      <EXIT "WEST" "TEMP1">
      (<FIND-OBJ "BOOK"> <FIND-OBJ "CANDL">)
      <>
      0>

<ROOM "LOBBY"
      "This room appears to have been the waiting room for groups touring
the dam.  There are exits here to the north and east marked 'Private',
though the doors are open, and an exit to the south."
      "Dam Lobby"
      T
      <EXIT "SOUTH" "DAM"
            "NORTH" "MAINT"
            "EAST" "MAINT">
      (<FIND-OBJ "MATCH"> <FIND-OBJ "GUIDE">)
      <>
      0>

<ROOM "MAINT"
      "You are in what appears to have been the maintenance room for Flood
Control Dam #3, judging by the assortment of tool chests around the
room.  Apparently, this room has been ransacked recently, for most of
the valuable equipment is gone. On the wall in front of you is a panel
of buttons, which are labelled in EBCDIC. However, they are of different
color: Red, Brown, Yellow, and Blue. The doors to this room are in the
west and south ends."
      "Maintenance Room"
      <>
      <EXIT "SOUTH" "LOBBY"
            "WEST" "LOBBY">
      (<FIND-OBJ "BUTTO"> <FIND-OBJ "LEAK"> <FIND-OBJ "PUTTY"> <FIND-OBJ "WRENC"> <FIND-OBJ "SCREW">)
      MAINT-ROOM
      0>

<ROOM "TREAS"
      "This is a large room, whose north wall is solid granite.  A number of
discarded bags, which crumble at your touch, are scattered about on the
floor."
      "Treasure Room"
      <>
      <EXIT "DOWN" "CYCLO">
      (<FIND-OBJ "CHALI">)
      TREASURE-ROOM
      25>

;"---- OBJECTS: 44 records, image creation order ----"

<OBJECT "WINDO" "" "" "" OBJECT-ZORK () <> 0>
<OBJECT "FOOD" "Sack smelling of hot peppers, is here." ".lunch" "On the table is a elongated brown sack, smelling of hot peppers." <> () <> 1>
<ADD-OBJECT <FIND-OBJ "FOOD"> "SANDW" "LUNCH" "PEPPE" "DINNE" "SNACK" "SACK">
<OBJECT "BOTTL" "A clear glass bottle is here." "bottle" "A bottle is sitting on the table." BOTTLE-FUNCTION (<FIND-OBJ "WATER">) <> 1>
<ADD-OBJECT <FIND-OBJ "BOTTL"> "CONTA" "PITCH">
<OBJECT "TROPH" "There is a trophy case here." "trophy case" <> TROPHY-CASE () <> 1>
<ADD-OBJECT <FIND-OBJ "TROPH"> "CASE">
<OBJECT "WATER" "Water" "water" "There is some water here" WATER-FUNCTION () <FIND-OBJ "BOTTL"> 1>
<ADD-OBJECT <FIND-OBJ "WATER"> "LIQUI" "H2O">
<OBJECT "ROPE" "There is a large coil of rope here." "rope" "A large coil of rope is lying in the corner." ROPE-FUNCTION () <> 1>
<ADD-OBJECT <FIND-OBJ "ROPE"> "HEMP" "COIL">
<OBJECT "KNIFE" "There is a nasty-looking knife lying here." "knife" "On a table is a nasty-looking knife." <> () <> 1>
<ADD-OBJECT <FIND-OBJ "KNIFE"> "BLADE">
<OBJECT "DOOR" "" "" "" OBJECT-ZORK () <> 0>
<ADD-OBJECT <FIND-OBJ "DOOR"> "PORTA" "TRAPD" "TRAP-">
<OBJECT "LAMP" "There is a brass lantern here." "lamp" "A brass lantern is on the trophy case." LANTERN () <> 1 -1>
<ADD-OBJECT <FIND-OBJ "LAMP"> "LANTE">
<OBJECT "RUG" "" "carpet" <> RUG () <> 1>
<ADD-OBJECT <FIND-OBJ "RUG"> "CARPE" "ORIEN">
<OBJECT "PILE" "There is a pile of leaves on the ground." "leaves" "There is a pile of leaves on the ground." <> () <> 1>
<ADD-OBJECT <FIND-OBJ "PILE"> "GREEN" "LEAF" "LEAVE" "PLANT">
<OBJECT "TROLL" "A nasty-looking troll, brandishing a bloody axe, blocks all passages
out of the room." "" <> TROLL () <> 1>
<OBJECT "BONES" "A skeleton is lying here, beside a burned-out lantern and a rusty knife." "" <> SKELETON () <> 1>
<ADD-OBJECT <FIND-OBJ "BONES"> "SKELE" "BODY">
<OBJECT "BAGCO" "An old leather bag, bulging with coins, is here." "bag of coins" <> <> () <> 1 0 10 5>
<ADD-OBJECT <FIND-OBJ "BAGCO"> "BAG" "COINS">
<OBJECT "KEYS" "There is a set of skeleton keys here." "set of skeleton keys" <> <> () <> 1>
<OBJECT "BAR" "There is a large platinum bar here." "platinum bar" <> <> () <> 1 0 12 10>
<ADD-OBJECT <FIND-OBJ "BAR"> "PLATI">
<OBJECT "PEARL" "There is a pearl necklace here with hundreds of large pearls." "pearl necklace" <> <> () <> 1 0 9 5>
<ADD-OBJECT <FIND-OBJ "PEARL"> "NECKL">
<OBJECT "GRATE" "" "" "" OBJECT-ZORK () <> 0>
<ADD-OBJECT <FIND-OBJ "GRATE"> "GRATI">
<OBJECT "TRUNK" "There is an old trunk here, bulging with assorted jewels." "trunk with jewels" "Lying half buried in the mud is an old trunk, bulging with jewels." <> () <> 0 0 15 8>
<ADD-OBJECT <FIND-OBJ "TRUNK"> "JEWEL" "CHEST">
<OBJECT "COFFI" "There is a solid-gold (heavy) coffin, used for the burial of Ramses II, here." "gold coffin" <> COFFIN () <> 1 0 3 7>
<ADD-OBJECT <FIND-OBJ "COFFI"> "CASKE">
<OBJECT "ICE" "A mass of ice fills the western half of the room." "" <> GLACIER () <> 1>
<ADD-OBJECT <FIND-OBJ "ICE"> "GLACI">
<OBJECT "REFLE" "" "" <> MIRROR-MIRROR () <> 1>
<ADD-OBJECT <FIND-OBJ "REFLE"> "MIRRO">
<OBJECT "GHOST" "" "" <> GHOST-FUNCTION () <> 1>
<ADD-OBJECT <FIND-OBJ "GHOST"> "SPIRI" "FIEND">
<OBJECT "RUBY" "There is a moby ruby lying on the floor." "ruby" <> <> () <> 1 0 15 8>
<OBJECT "TRIDE" "Neptune's own diamond trident is here." "diamond trident" "On the shore lies Neptune's own diamond trident." <> () <> 1 0 4 11>
<ADD-OBJECT <FIND-OBJ "TRIDE"> "FORK" "DIAMO">
<OBJECT "TORCH" "There is an ivory torch here." "torch" "Sitting on the pedestal is a flaming torch, made of ivory." <> () <> 1 1 14 6>
<ADD-OBJECT <FIND-OBJ "TORCH"> "FLAME" "FIRE" "IVORY">
<OBJECT "GRAIL" "There is an extremely valuable (perhaps original) grail here." "grail" <> <> () <> 1 0 2 5>
<OBJECT "BELL" "There is a small brass bell here." "bell" "Lying in a corner of the room is a small brass bell." <> () <> 1>
<OBJECT "BOOK" "There is a large black book here." "book" "On the altar is a large black book, open to page 569." <> () <> 3>
<OBJECT "CANDL" "There are two candles here." "pair of candles" "On the two sides of the black book are burning candles." CANDLES () <> 1 1>
<OBJECT "DAM" "" "" "" OBJECT-ZORK () <> 0>
<ADD-OBJECT <FIND-OBJ "DAM"> "GATE" "GATES" "SLUIC">
<OBJECT "BOLT" "" "" "" OBJECT-ZORK () <> 0>
<ADD-OBJECT <FIND-OBJ "BOLT"> "NUT">
<OBJECT "BUBBL" "" "" "" OBJECT-ZORK () <> 0>
<OBJECT "MATCH" "There is a matchbook whose cover says 'Visit Beautiful FCD#3' here." "matchbook" <> <> () <> 3>
<ADD-OBJECT <FIND-OBJ "MATCH"> "FLINT">
<OBJECT "GUIDE" "There are tour guidebooks here." "guidebook" "Some guidebooks entitled 'Flood Control Dam #3' are on reception desk." <> () <> 3>
<OBJECT "BUTTO" "" "" "" OBJECT-ZORK () <> 0>
<ADD-OBJECT <FIND-OBJ "BUTTO"> "SWITC">
<OBJECT "LEAK" "" "" "" OBJECT-ZORK () <> 0>
<ADD-OBJECT <FIND-OBJ "LEAK"> "DRIP" "HOLE">
<OBJECT "PUTTY" "There is an object which looks like a tube of toothpaste here." "tube" <> <> () <> 1>
<ADD-OBJECT <FIND-OBJ "PUTTY"> "TUBE" "GUNK">
<OBJECT "WRENC" "There is a wrench here." "wrench" <> <> () <> 1>
<OBJECT "SCREW" "There is a screwdriver here." "screwdriver" <> <> () <> 1>
<OBJECT "CYCLO" "" "" <> CYCLOPS () <> 1>
<ADD-OBJECT <FIND-OBJ "CYCLO"> "ONE-E" "MONST">
<OBJECT "CHALI" "There is a silver chalice, intricately engraved, here." "chalice" <> <> () <> 1 0 10 10>
<ADD-OBJECT <FIND-OBJ "CHALI"> "CUP" "GOBLE">
<OBJECT "PAINT" "A masterpiece by a neglected genius is here." "painting" "Fortunately, there is still one chance for you to be a vandal, for on
the far wall is a work of unparalleled beauty." <> () <> 1 0 4 7>
<ADD-OBJECT <FIND-OBJ "PAINT"> "ART" "CANVA" "MASTE">
<OBJECT "THIEF" "There is a suspicious-looking individual, holding a bag, leaning against
one wall." "" <> ROBBER-FUNCTION () <> 1>
<ADD-OBJECT <FIND-OBJ "THIEF"> "ROBBE" "CROOK" "CRIME" "CRIMI" "BANDI" "MAN" "SHADY" "THUG" "BAGMA" "MAFIA">

;"readable texts: the constructor has no ORAND argument"
<PUT <FIND-OBJ "BOOK"> ,ORAND "		COMMANDMENT #12592
Say to all ye who go about on the face of our land
intoning unto all ye meet:   \"Hello sailor\",
now and even unto the ends of the earth. For verily
by the wrath of the gods shalt thy repent thy sin.
And surely thy eye shall be put out with a sharp stick.
Depart hence thou monster with bad breath.">
<PUT <FIND-OBJ "GUIDE"> ,ORAND "\"		   Guide Book to
		Flood Control Dam #3

  Flood Control Dam #3 (FCD#3) was constructed in year 783
of the Great Underground Empire to harness the destructive
power of the Frigid River.  This work was supported by a grant
of 37 million zorkmids from the Central Bureaucracy and
your omnipotent local tyrant Lord Dimwit Flathead the Excessive.
This impressive structure is composed of 3.7 cubic feet
of concrete, is 256 feet tall from the center, and 193 feet
wide at the top.  The reservoir created behind the dam has
a volume of 37 million cubic feet, an area of 12 million
square feet, and a shore line of 3.6 million feet.
  The construction of FCD#3 took 112 days from ground
breaking to the dedication. It required a work force of
384 slaves, 34 slave drivers, 12 engineers, 2 turtle doves,
and a partridge in a pear tree. The work was managed by
a command team composed of 2345 bureaucrats, 2347 secretaries
(at least two of which can type), 12,256 paper shufflers,
52,469 rubber stampers, 245,193 red tape processors, and
nearly one million dead trees.
  We will now point out some of the more interesting features
of FCD#3 as we conduct you on a guided tour of the facilities:
	1) You start your tour here in the Dam Lobby.
	   You will notice on your right that .........">

;"---- DEMONS: the thief, with his patrol itinerary (HROOMS) ----"
<SETG DEMONS (<CHTYPE [<FIND-ROOM "TREAS"> <FIND-OBJ "THIEF"> ()
	    ,ROBBER
	    (<FIND-ROOM "TREAS">
	     <FIND-ROOM "MAINT">
	     <FIND-ROOM "LOBBY">
	     <FIND-ROOM "TEMP2">
	     <FIND-ROOM "TEMP1">
	     <FIND-ROOM "LLD2">
	     <FIND-ROOM "MPEAR">
	     <FIND-ROOM "RIDDL">
	     <FIND-ROOM "DEAD6">
	     <FIND-ROOM "DEAD5">
	     <FIND-ROOM "CAVE4">
	     <FIND-ROOM "GALLE">
	     <FIND-ROOM "STUDI">
	     <FIND-ROOM "MTORC">
	     <FIND-ROOM "SLIDE">
	     <FIND-ROOM "MGRAI">
	     <FIND-ROOM "LLD1">
	     <FIND-ROOM "MIRR2">
	     <FIND-ROOM "CAVE2">
	     <FIND-ROOM "CRAW3">
	     <FIND-ROOM "PASS4">
	     <FIND-ROOM "MIRR1">
	     <FIND-ROOM "CRAW2">
	     <FIND-ROOM "PASS3">
	     <FIND-ROOM "ECHO">
	     <FIND-ROOM "CAVE3">
	     <FIND-ROOM "PASS5">
	     <FIND-ROOM "CHAS3">
	     <FIND-ROOM "DAM">
	     <FIND-ROOM "CAVE1">
	     <FIND-ROOM "RUBYR">
	     <FIND-ROOM "ICY">
	     <FIND-ROOM "ATLAN">
	     <FIND-ROOM "STREA">
	     <FIND-ROOM "CANY1">
	     <FIND-ROOM "RESEN">
	     <FIND-ROOM "EGYPT">
	     <FIND-ROOM "DOME">
	     <FIND-ROOM "CRAW1">
	     <FIND-ROOM "CHAS1">
	     <FIND-ROOM "RESES">
	     <FIND-ROOM "CYCLO">
	     <FIND-ROOM "DEAD4">
	     <FIND-ROOM "MAZ12">
	     <FIND-ROOM "MAZ13">
	     <FIND-ROOM "MAZ10">
	     <FIND-ROOM "MAZ11">
	     <FIND-ROOM "DEAD3">
	     <FIND-ROOM "MAZ15">
	     <FIND-ROOM "MAZE8">
	     <FIND-ROOM "MAZ14">
	     <FIND-ROOM "MAZE9">
	     <FIND-ROOM "MAZE7">
	     <FIND-ROOM "MAZE6">
	     <FIND-ROOM "DEAD2">
	     <FIND-ROOM "DEAD1">
	     <FIND-ROOM "MAZE5">
	     <FIND-ROOM "MAZE3">
	     <FIND-ROOM "MAZE4">
	     <FIND-ROOM "MAZE2">
	     <FIND-ROOM "MAZE1">
	     <FIND-ROOM "CRAW4">
	     <FIND-ROOM "CHAS2">
	     <FIND-ROOM "CELLA">
	     <FIND-ROOM "BLROO">
	     <FIND-ROOM "ATTIC">
	     <FIND-ROOM "LROOM">
	     <FIND-ROOM "CLEAR">
	     <FIND-ROOM "KITCH">
	     <FIND-ROOM "FORE2">
	     <FIND-ROOM "FORE3">
	     <FIND-ROOM "EHOUS">
	     <FIND-ROOM "WHOUS">
	     <FIND-ROOM "FORE1">
	     <FIND-ROOM "SHOUS">
	     <FIND-ROOM "NHOUS">
	     <FIND-ROOM "PASS1">
	     <FIND-ROOM "RAVI1">
	     <FIND-ROOM "MTROL">
	     <FIND-ROOM "CAROU">)
	    <>]
	   HACK> !,DEMONS)>

;"---- world-state globals, from the image ----"
;"---- the message pools and constant descriptions, READ FROM THIS
  IMAGE (the strings are the era's own; July's dung carries the same
  block).  WATER-ROOMS is four rooms here where July has twelve --
  the river postdates June.  MONTHS is NOT in this image: DSKDATE
  and its month table arrive between the 12th and the 14th."
<SETG YUKS ["Nice try." "You can't be serious." "Chomp, Chomp." "What would you do if you succeeded?"]>

<SETG WHEEEEE ["You have jumped.  Very good.  Now you can go to second grade." "Have you tried skipping around the dungeon, too?" "Do you expect jumping to accompish something?"]>

<SETG JUMPLOSS ["You should have looked before you leaped." "I'm afraid that leap was a bit much for your weak frame." "In the movies, your life would be passing in front of your eyes." "Geronimo....."]>

<SETG NO-LIGHTS ["Oops!  It wasn't quite bottomless.  You hit the [solid rock] bottom at
more than 85 mph, shattering many of your bones." "What's your life insurance company?" "I hope you left the name of your next-of-kin at the main office when
you came in.  Not that there's much left to show them..." "My map must be in error.  I could have sworn that was a bottomless pit,
but you seem to have found a bottom.  Thanks for your assistance."]>

<SETG DROWNINGS ["up to your ankles." "up to your shin." "up to your knees." "up to your thigh." "up to your hips." "up to your waist." "up to your chest." "up to your shoulders." "up to your neck." "over your head." "high in your lungs."]>

<SETG WINNERS ["BKD" "TAA" "MARC" "PDL"]>

;"CYCLOPS-FUNCTION's escalating taunts, indexed by the counter in the
  room's RVARS slot.  frob.maker names it in the GROUP-PURIFY list, and
  that is what found it missing: nothing in this tree SETG'd it, so the
  maker died UNASSIGNED-VARIABLE CYCLOMAD after building the whole world.
  Read off the 12 June image verbatim (identical to July's)."
<SETG CYCLOMAD ["The cyclops seems somewhat agitated."
		"The cyclops appears to be getting more agitated."
		"The cyclops is moving about the room, looking for something."
		"The cyclops was looking for salt and pepper.  I think he is gathering
condiments for his upcoming snack."
		"The cyclops is moving toward you in an unfriendly manner."
		"You have two choices: 1. Leave  2. Become dinner."]>

<SETG MAZEDESC "You are in a maze of twisty little passages, all alike.">

<SETG RESDESC "However, with the water level lowered, there is merely a wide stream
running through the center of the room.">

<SETG GLADESC "You are in a large room, with giant icicles hanging from the walls
and ceiling.">

<SETG WATER-ROOMS [RESEN!-ROOMS RESES!-ROOMS DAM!-ROOMS STREA!-ROOMS]>

<SETG NASTIES (<FIND-OBJ "DAM"> <FIND-OBJ "ICE"> <FIND-OBJ "BONES"> <FIND-OBJ "RUG"> <FIND-OBJ "THIEF"> <FIND-OBJ "TROLL"> <FIND-OBJ "CYCLO"> <FIND-OBJ "COFFI">)>
<SETG WEAPONS (<FIND-OBJ "KNIFE">)>
<SETG SACRED-PLACES (<FIND-ROOM "WHOUS"> <FIND-ROOM "NHOUS"> <FIND-ROOM "EHOUS"> <FIND-ROOM "SHOUS"> <FIND-ROOM "KITCH"> <FIND-ROOM "LROOM"> <FIND-ROOM "FORE1"> <FIND-ROOM "FORE2"> <FIND-ROOM "FORE3"> <FIND-ROOM "CLEAR"> <FIND-ROOM "TEMP1"> <FIND-ROOM "TEMP2">)>
<SETG RANDOM-LIST (<FIND-ROOM "LROOM"> <FIND-ROOM "KITCH"> <FIND-ROOM "CLEAR"> <FIND-ROOM "FORE3"> <FIND-ROOM "FORE2"> <FIND-ROOM "SHOUS"> <FIND-ROOM "FORE2"> <FIND-ROOM "KITCH">)>
