1.  COMPILE THE FOUR MDL UNITS.

        :PCOMP
        <FILE-COMPILE "DEFS MUD" "DEFS NBIN">
        <FILE-COMPILE "ROOMS MUD" "ROOMS NBIN">
        <FILE-COMPILE "MAZER MUD" "MAZER NBIN">
        <FILE-COMPILE "AACT MUD" "AACT NBIN">
        <QUIT>

2.  ASSEMBLE TELL.  It is MIDAS source, but MIDAS is not what assembles
    it: GROUP-LOAD needs an MDL binary, so MDL's own assembler makes one.

        :MUD54
        <USE "CODING">
        <FILE-ASSEMBLE "TELL 3" "TELL NBIN">
        <QUIT>

3.  GLUE, the era's linker: it loads the five compiled units, relocates
    every call between them and dumps FOO GBIN.  Unglued code does not run.

        :MUD54
        <USE "GLUE">
        <GROUP-LOAD "DEFS NBIN">
        <GROUP-LOAD "ROOMS NBIN">
        <GROUP-LOAD "TELL NBIN">
        <GROUP-LOAD "MAZER NBIN">
        <GROUP-LOAD "AACT NBIN">
        <SET FOO (!.DEFS !.ROOMS !.TELL !.MAZER !.AACT)>
        <GROUP-GLUE FOO <> <>>
        <GROUP-DUMP "FOO GBIN" FOO ,PRINT>
        <QUIT>

4.  MAKE THE WORLD, in a clean interpreter -- <SAVE-IT> dumps the WHOLE MDL
    world, compiler included if one is loaded.  It returns twice, so there
    is no <QUIT>: the writing side logs out, the restored side starts the
    game.

        :MUD54
        <USE "CLEAN" "PURITY">
        <COND (<GASSIGNED? CTRL-C>
               <CTRL-C <>>
               <ERROR-H>)>
        <SETG WORDS <MOBLIST WORDS>>
        <GROUP-LOAD "FOO GBIN">
        <FLOAD "FOO MUD">
        <CLEANUP>
        <PRINT-CLEANUP>
        <SET X ,PURELST>
        <SET Y ()>
        <MAPF <>
          <FUNCTION (X)
            <SET Y (<RDESC1 .X> <RDESC2 .X> !.Y)>>
          ,ROOMS>
        <MAPF <>
          <FUNCTION (X)
            <SET Y (<ODESC1 .X> <ODESC2 .X> !.Y)>
            <COND (<ODESCO .X> <SET Y (<ODESCO .X> !.Y)>)>>
          ,OBJECTS>
        <MAPF <>
          <FUNCTION (X)
            <MAPF <>
              <FUNCTION (X)
                <COND (<AND <GASSIGNED? .X> <TYPE? ,.X VERB>>
        	       <SET Y (,.X !.Y)>)>>
              .X>>
          <GET WORDS OBLIST>>
        <CRLF>
        <PRIN1 <LENGTH .Y>>
        <GROUP-PURIFY X <> ,WINNERS ,NO-LIGHTS ,YUKS ,DROWNINGS ,CYCLOMAD ,WHEEEEE ,JUMPLOSS
        	      !.Y>
        <KILL:PURITY>
        <FLUSH-CLEANUP>
        <UNASSIGN X>
        <UNASSIGN Y>
        <REMOVE <UNASSIGN FOO>>
        <GC 0 T>
        <SAVE-IT>

5.  ASSEMBLE THE LAUNCHER and install it as a system program.  This one is
    a real MIDAS assembly and an ordinary ITS command:

        :MIDAS SYS2; TS ZORK_ZORK 3

6.  RUN IT.

        :ZORK

        Welcome to adventure.
