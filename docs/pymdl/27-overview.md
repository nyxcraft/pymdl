# 27. Overview

*Source: The MDL Programming Environment, chapter 1, reproduced; `src/pymdl/mdl/`
and `src/pymdl/mudbug.py` for what of it pymdl carries.*

The parts of the MDL programming environment described in this document are
primarily those dealing with the writing, debugging, sharing, and maintenance
of code and programs written in MDL.  Most of the packages described herein
are written in MDL themselves: some are assembly language programs useful to
MDL programmers.

The document is divided into chapters dealing with the major issues facing
the novice (or even the experienced) MDL programmer.

- 'The Package System' introduces the standard mechanism for lexical
  blocking and therefore, sharing of MDL code.  Understanding its use is
  fundamental to writing MDL programs.
- 'Program Writing and Debugging Aids' is the largest chapter.  It covers
  mechanisms for loading, dumping, editing, and debugging MDL code, whether
  interpreted or compiled, in a development or a production environment.
- 'The Library System' discusses the usage of libraries of MDL programs.
- 'The Compiler' includes the specifics of interaction with the MDL
  compiler, as well as an overview of the theory behind its operation.
- 'Making It Run Faster' covers the various methods for speeding up
  'production' MDL code by removing mediated calls and compacting data
  structures.
- 'The Assembler' documents the MDL assembler and some methods of debugging
  binary code.
- 'Informational Aids' discusses a few programs, most written in assembly
  language rather than MDL, which are useful to the MDL programmer.

> **pymdl's own.**  That environment was written in MDL, and it runs here:
> the packages the manual describes are the era's own files, byte for byte
> where the archive has them, interpreted by pymdl.  This part of the book
> reproduces the manual's chapters on the package system (28), the writing
> and debugging aids (29), the library system (30), speed (31) and the
> informational aids (32); the compiler and the assembler have their own
> chapters in Part IV (34, 35), because what pymdl does with them goes well
> beyond the manual.  Where the manual's chapter says how a tool behaves and
> the tool behaves that way here, the text stands; where pymdl differs, or
> the era machine was asked (chapter 37), a box says so.

What of it is here, by the manual's chapter:

| manual | packages | pymdl has |
|---|---|---|
| 2, the package system | `PKG` (`PACKAGE`, `ENTRY`, `USE`, `DROP`, `L-UNUSE`, `USE-DATUM` ...) | the era's own definitions, MIT's `libmud/npck.26`, loaded at boot as the manual says `PKG` was preloaded |
| 3, writing and debugging | `PP` (pretty printing), `EDIT`, `DEBUGR`, `TRACE`, `MONITOR`, `FINDATOM`, `PINFO`, `DFL`, `UNLINK`, `CRITIC`, `GRLOAD`, `FRMSP`, `FR&`, `ENV`, `CLEAN`, `CURSOR`, `EMONIT`, `MEND`, `JCL` | thirty-seven MUDBUG files from the tapes, each loaded by `<USE>` or on first reference (chapter 29) |
| 4, the library system | `LUP`, `NLIB`, `L`, `NEWLF`, `LIB` | the era's librarian, run at build time over the vendored sources to make a real `LIBMUD` library, and the era's readers at run time (chapter 30) |
| 5, the compiler | `COMPILE` | two compilers: pymdl's own and MIT's (chapter 34) |
| 6, making it run faster | `GLUE`, `PDUMP`, `SUBRFY`, `PURITY`, `GLUER` | the era's, with the pure-mapping round trip tested end to end (chapter 31) |
| 7, the assembler | `CODING`, `OP`, `RDB`, `UNASSM` | the era's assembler and unassembler interpreted, the debugger over pymdl's own DDT (chapter 35) |
| 8, informational aids | `MUDCOM`, `MUDMAN` and the rest | mostly ITS programs outside MDL; what survives of them here is in chapter 32 |

Two facts about the era's environment that the manual assumes and pymdl
reproduces are worth stating up front, because Part II's chapters lean on
them.  The interpreter a user sat down at was not bare: MDL 55's `TS MUDDLE`
is a saved environment with `PP` and `EDIT` already loaded, so the top-level
`OBLIST` path is four long, `(INITIAL ROOT PP!-PACKAGE EDIT!-PACKAGE)`, and
pymdl boots the same way (Appendix D).  And the package system's own names
-- `PACKAGE`, `ENTRY`, `USE` and the rest -- live on `ROOT` as `FUNCTION`s,
not as `SUBR`s: `<TYPE ,PACKAGE>` is `FUNCTION` here as there, because the
`PKG` package is MDL.
