# 1. What pymdl is

*Source: the manuals' front matter (M0) and the Environment overview (E1);
`src/pymdl/__init__.py`.*

pymdl is an implementation of MDL, the MIT language of 1970 to 1987 that
began life as Muddle, in Python.  It is not a translation of one MDL program
or a subset for one purpose.  It is the language as the two manuals describe
it, the debugging tools and library system that grew up around it, and,
running interpreted inside it, the compiler and the assembler that MIT wrote
in MDL for MDL.  What the era ran, pymdl runs, and where that is machine
code rather than MDL, pymdl carries a PDP-10 to run it on.

This book is the manual for that system.  Its Part II is *The MDL
Programming Language* and its Part III *The MDL Programming Environment*,
each reproduced and rewritten around what pymdl does; its Part IV is the part
no era manual has.

## 1.1 Which MDL

The 1979 manual documents two MDLs at once: release 55 on ITS and release
105 on Tenex and TOPS-20.  They are one language with a handful of
operating-system splits, and the manual marks each split as it comes.  pymdl
is a superset of both: it carries every split, and one switch decides which
personality a session has.

```mdl
,MUDDLE                       ⇒ 55
```

`,MUDDLE` is the switch as era code observed it, since no other global flag
exists in MDL for the purpose: the environment tools set `TENEX?` to
`<G? ,MUDDLE 100>` and branch on that.  The default personality is ITS,
release 55, because that is the machine the era compiler's output was built
for and the one an oracle exists for (chapter 37).  Chapter 3 says how to
choose the other.

> **pymdl's own.**  Where the two releases differ, the manual's own words say
> which is which, and this book keeps those marks.  Where pymdl had to choose
> a default, the choice is stated as such.

## 1.2 What pymdl runs

A fresh interpreter has the built-in SUBRs and FSUBRs of Appendix 2, all 275
of them (Appendix A has each beside pymdl's own line), the standard OBLISTs,
the package system loaded from the era's own `npck` source, and the two
manuals' machinery: `#DECL` checking, associations, locatives, coroutines,
interrupts, the listener with its ERROR levels.

Beside the interpreter the repository carries the era's MDL programs that
make it an environment rather than a language:

| directory | what | from |
|---|---|---|
| `src/pymdl/mdl/mudbug/` | the MUDBUG debugging tools: EDIT, PP, DEBUGR, TRACE, FRMSP, FINDATOM, CRITIC and the rest (chapter 29) | the MIT tapes, byte for byte |
| `src/pymdl/mdl/libmud/` | the library system's own sources: `npck` (packages), `nlib` (the database), `nlup` (LUP, the library maintainer) (chapter 30) | the tapes |
| `src/pymdl/mdl/compil/` | MIT's MDL compiler, 56 modules, the source it was built from (chapter 34) | the tapes, with every departure recorded in `CHANGES.md` |
| `src/pymdl/mdl/mprog/` | library packages: DATIME, ITIME, DOW, NOW, LSRTNS, TIMFCN | era MDL where it survives, pymdl's own MDL where the era had only assembly |
| `src/pymdl/mdl/mudsav/` | the release-55 symbol table, as text | the tapes |
| `demo/` | four era programs that load, compile and run here, DOCTOR among them (chapter 2) | the tapes |

Every vendored file's provenance -- which tape, which revision, whether it is
byte-identical -- is in `src/pymdl/mdl/MANIFEST.tsv`, derived by content
matching against the archive and checked by the test suite.

Three things are not here.  The archive itself, some two hundred megabytes
of MIT tapes from 1971 to 1987, lives outside the repository and is needed
only by the tools that measure against it (chapter 3).  Zork, which was the
project's first goal and is the reason MDL is remembered, is a program pymdl
runs and lives in its own repository.  And apsim, the PDP-10 simulator that
runs the real MDL 55 for measurement, is a separate project.

## 1.3 Compiled code, and this machine's code for it

On the era, much of MDL ran compiled: the compiler itself, the library
routines, the debugging tools' assembly parts.  Compiled MDL is PDP-10 machine
code, and the tapes hold it in three forms -- `NBIN` and `FBIN` files, and the
pure-code database the environment manual describes in chapter 4.

pymdl takes one position on all of it, and the position decides a great deal
of the design.  Python is this machine's compiled code.  Wherever the era had
a hand-assembled or compiled routine that MDL programs call, pymdl has a
Python function that answers the same way, measured against the original.
These are called **pymacs**, and there is one for every piece of machine code
in the tree: the assembler's helpers, the library's data-base primitives, the
clock routines, the compiler's opcode tables.  The interpreter prefers the
pymac to the era binary whenever both are present.

The PDP-10 emulator exists for what is left: era artifacts that ARE machine
code, such as an `FBIN` a compiler produced in 1981, or the code the era
compiler produces here today.  It is backward compatibility for those
artifacts, not the goal.  A switch, `PYMDL_NO_PDP10`, turns it off, and
everything that is not itself era machine code still runs: the compiler
builds from source and compiles all its samples that way.  Chapter 36 is the
emulator's own account.

## 1.4 How pymdl knows it is right

The manuals are the specification, and this book's Part II is what pymdl was
checked against, chapter by chapter, worked example by worked example.  But
manuals are silent in places and wrong in a few, and for those the reference
is the machine.  MDL 55 itself runs under apsim, and the project asks it
questions, form by form, whenever the text does not settle a point: what
`REMOVE` does to an atom's identity, what `INCHAN` is while a file loads,
what an empty `<AND>` compiles to.  Each answer becomes a test, and each test
is quoted in this book where it applies, in a box like this one:

> **Measured, MDL 55.**  A bare `<LENGTH .OBLIST>` at the listener answers 4
> on the release-55 image: `(INITIAL ROOT PP!-PACKAGE EDIT!-PACKAGE)`.  The
> manual's Appendix 5 gives the initial path as `(INITIAL ROOT)`; the MDL as
> distributed has the pretty-printer and the editor loaded, and so does
> pymdl.

The largest measurement is the compiler's.  MIT's compiler, running
interpreted in pymdl, compiles 640 test shapes to the same machine words MDL
55 compiles them to, word for word, all but five (chapter 34).  That is the
strongest statement of fidelity the project can make: not that pymdl behaves
as the manual says, but that a 1981 program of 56 modules running on pymdl
computes what it computed on a KL10.

## 1.5 This book and the two manuals

The manuals stay in the tree, untouched, as `docs/mdl/` and
`docs/mdl-environment/`.  This book reproduces their text -- every section,
in the manual's numbering -- and rewrites it in pymdl's voice.  Where pymdl
does what the era did, the era's sentence stands.  Where it differs, the
era's words are struck through and the correction follows, or a **Measured**
box says what the machine said.  Three kinds of box recur:

- **Measured** -- a fact about MDL 55, established on apsim, with its test.
- **pymdl's own** -- a facility or a default the era never had.
- **Found along the way** -- something true of MDL that the manuals do not
  say, discovered while making pymdl agree with the machine.

Every form-and-result pair in the book is run by the test suite against a
fresh interpreter, so what the book shows is what pymdl prints:

```mdl
<SET X (1 2 3)>               ⇒ (1 2 3)
<REST .X>                     ⇒ (2 3)
<DEFINE SQUARE (N) <* .N .N>> ⇒ SQUARE
<SQUARE 12>                   ⇒ 144
```

Appendices A, B and C are generated from the code and cannot drift from it.
Appendix E gathers every measured difference and discovery in one table.
Appendix G is the references.
