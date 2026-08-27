;"SPELUNK's five rooms, four objects, and vocabulary.

  Small on purpose: FIELD - HOUSE - CELLAR - GROTTO - VAULT in a line, a
  locked door, a lamp with finite fuel, a chest holding the coin worth the
  points.  Deterministic throughout: no PROB, no RANDOM, so the transcript
  is byte-identical run to run without pinning anything."

<SETG SCORE 0>
<SETG MOVES 0>
<SETG LIT <>>
<SETG SCORE-MAX 25>

<MAKE-ROOM FIELD "You are in an open field. A house stands to the east."
	(EAST HOUSE)>
<MAKE-ROOM HOUSE "You are inside the house. Stairs lead down. The way out is west."
	(WEST FIELD) (DOWN CELLAR)>
<MAKE-ROOM CELLAR "You are in the cellar. It is pitch dark below without a light."
	(UP HOUSE) (DOWN GROTTO)>
<MAKE-ROOM GROTTO "You are in a glittering grotto. A locked iron door bars the south wall."
	(UP CELLAR) (SOUTH VAULT)>
<MAKE-ROOM VAULT "You are in the vault of the mountain kings."
	(NORTH GROTTO)>

<MAKE-OBJECT LAMP "brass lamp" HOUSE TAKEABLE LIGHTABLE>
<MAKE-OBJECT KEY "iron key" FIELD TAKEABLE>
<MAKE-OBJECT CHEST "oak chest" VAULT OPENABLE>
<MAKE-OBJECT COIN "gold coin" NOWHERE TAKEABLE TREASURE>

<SETG LAMP-FUEL 30>
<SETG DOOR-LOCKED T>
<SETG CHEST-OPEN <>>
<SETG HERE FIELD>

;"vocabulary: word -> verb atom, or word -> direction, via associations
  (the game's ADD-ACTION/ADD-BUZZ shape, one PUTPROP per word)"
<VOCAB LOOK VERB V-LOOK>	<VOCAB L VERB V-LOOK>
<VOCAB TAKE VERB V-TAKE>	<VOCAB GET VERB V-TAKE>
<VOCAB DROP VERB V-DROP>
<VOCAB LIGHT VERB V-LIGHT>
<VOCAB UNLOCK VERB V-UNLOCK>
<VOCAB OPEN VERB V-OPEN>
<VOCAB INVENTORY VERB V-INV>	<VOCAB I VERB V-INV>
<VOCAB SCORE VERB V-SCORE>
<VOCAB WAIT VERB V-WAIT>
<VOCAB QUIT VERB V-QUIT>
<VOCAB GO VERB V-GO>
<MAPF <> <FUNCTION (D) #DECL ((D) ATOM) <PUTPROP .D DIR T>>
      (NORTH SOUTH EAST WEST UP DOWN)>
<VOCAB N DIRSYN NORTH>  <VOCAB S DIRSYN SOUTH>  <VOCAB E DIRSYN EAST>
<VOCAB W DIRSYN WEST>   <VOCAB U DIRSYN UP>     <VOCAB D DIRSYN DOWN>
