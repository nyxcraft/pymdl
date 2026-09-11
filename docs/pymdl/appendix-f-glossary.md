# Appendix F. Glossary

*Hand-written.  Terms that this book uses and neither manual defines, because
they belong to the machine, the tape, or to pymdl itself.  MDL's own
vocabulary -- `SUBR`, `FSUBR`, `PRIMTYPE`, `OBLIST`, `DECL` and the rest -- is
defined where the manual introduces it, and appendix A, B and C are the
catalogues.  Each entry names the chapter that has the full story.*

## The era's machine and operating system

**ITS** -- the Incompatible Timesharing System, the operating system MDL was
written for at MIT, running on PDP-10 hardware.  The other two supported systems
were Tenex and Tops-20, and the manual marks per-system differences throughout.
pymdl's default personality is ITS.  *Chapter 36.*

**PDP-10** -- Digital's 36-bit machine.  Its word is the `WORD` of chapter 21 and
the reason a `FIX` is 36 bits.  pymdl emulates the KL10 by default at about
0.62 microseconds per instruction.  *Chapters 21, 36.*

**DDT** -- the ITS debugger, and also its command interpreter; MDL's "superior
process" in the manual's sense is usually DDT.  `<VALRET "...">` hands it a
command.  pymdl has a DDT of its own for looking at emulated memory.
*Chapters 25, 36.*

**ITS file name** -- two names and a device, written `DSK:DIRECTORY;FIRST SECOND`
or, inside MDL, as up to four `STRING`s.  The space between the two name halves
is where a modern path has a dot.  A second name of `>` means "the next
version".  *Chapter 14.*

**SNAME** -- "system name", the directory used by default for file operations;
`<SNAME>` reads it and `<SNAME string>` sets it.  A hangover from ITS, as the
manual says.  *Chapter 14.*

**sixbit** -- ITS's six-bit character encoding, used for job and user names.
The `STRING`s `<UNAME>` and `<JNAME>` return are restricted to it.  *Chapter 25.*

**SQUOZE** -- a packing of up to six characters of a symbol name into one 36-bit
word, used by the assembler and the loader for every symbol the era's compiled
code refers to.  pymdl vendors MIT's own MDL `SQUOZE` package rather than
reimplementing it.  *Chapters 21, 33, 35.*

## Compiled code and its files

**RSUBR** -- "runnable subroutine", MDL's name for a compiled program.  It is a
`VECTOR`, so a program can take its `LENGTH`, which is the visible difference
between a compiled routine and a built-in `SUBR`.  *Chapter 33.*

**RSUBR-ENTRY** -- a second entry point into an `RSUBR`, so several `FUNCTION`s
can be compiled into one.  *Chapters 26, 33.*

**linking** -- replacing an `RSUBR`'s symbolic reference to a routine with the
routine itself, so the call skips the lookup.  A linked call has cached its
callee, which is the one place `SETG`ing over a name does not reach; `SUBSTITUTE`
is how the cache is undone.  *Chapters 7, 24, 33.*

**FBIN** -- a compiled MDL file in the era's binary format, the output of
`FILE-COMPILE`.  Every one begins with a `<PCODE file>` form naming the source it
came from.  *Chapters 30, 33, 34.*

**NBIN** -- the later binary format, and the one most of the surviving tape is
in.  *Chapters 33, 38.*

**PCODE** -- the form at the head of an `FBIN` recording which source file and
revision produced it; chapter 30 has what the library system does with it.
*Chapters 30, 33.*

**pure block, purification** -- `PURIFY` moves objects into a page space that is
shared between processes and ignored by the garbage collector.  A compiled
program's code is the usual thing purified, and a pure block written to a file
can be mapped back by a later session.  This is what chapter 5's warning against
modifying a `QUOTE`d object was anticipating.  *Chapters 24, 31, 33.*

**GLUE** -- the era's mechanism for making a purified `RSUBR` reachable, by
building a small impure structure that points into the pure block.  *Chapter 31.*

**SAV file, `.SAV`** -- the file a `SAVE` writes; on the era an image of the MDL
address space.  pymdl writes its own format and refuses an era one rather than
misreading it, but chapter 33 reads era `.SAV` files through the emulator, which
does have an address space.  *Chapters 14, 33, 38.*

**NLIB** -- the era's library index file, pairing a catalogue with the data file
that holds the compiled packages.  `tools/build_mdllib.py` builds a real one
through MIT's own LUP.  *Chapter 30.*

**LUP** -- the era's "library update" program, written in MDL, which builds and
maintains an `NLIB`.  pymdl runs MIT's own copy rather than reimplementing it.
*Chapter 30.*

## pymdl's own vocabulary

**pymac** -- a Python stand-in for a piece of era machine code: a routine pymdl
supplies in Python where the era supplied assembled instructions.  The doctrine
is that a pymac is *compiled code*, not a gap: era observables are the test, and
a pymac that answers what the era's code answered is not a divergence.  Several
pymacs have since been replaced by MIT's own MDL sources.  *Chapters 31, 33.*

**PYCODE** -- the `TYPE` a natively compiled MDL routine wears, so that a
compiled `FUNCTION` prints as `#RSUBR [#PYCODE NAME NAME #FALSE ()]` and a
program can tell what it is looking at.  Named so it cannot be mistaken for
anything of MDL's.  *Chapter 34.*

**PYCOMPILE** -- the family of `SUBR`s that drive pymdl's native compiler,
distinct from MDL's own `COMPILE` and `FILE-COMPILE`, which pymdl also provides.
*Chapter 34.*

**the native compiler** -- pymdl's own compiler, MDL to Python, in
`src/pymdl/pycomp.py`.  It refuses what it cannot compile honestly, answering a
`FALSE` that names the reason, rather than emitting code that would be subtly
wrong.  *Chapter 34.*

**the era compiler** -- MIT's own MDL compiler, vendored in source and run
interpreted by pymdl.  It compiles to PDP-10 code, which the emulator then runs.
Four configurations of it are kept, and chapter 34 has what each is for.
*Chapter 34.*

**the refusal floor** -- the rule that pymdl's compiler must either compile a
`FUNCTION` correctly or decline it visibly.  It is what makes "partially
compiled" a safe state.  *Chapter 34.*

**personality** -- which era operating system pymdl presents: ITS, Tenex or
Tops-20.  It changes file-name syntax, which interrupts exist, and a handful of
`SUBR`s' answers.  ITS is the default.  *Chapters 2, 14.*

**the oracle** -- a real MDL 55 running under the emulator, driven by
`tools/era_session.py`, against which pymdl's answers are compared.  "Measured,
MDL 55" in this book means an answer obtained this way.  *Chapter 37, appendix E.*

**the corpus** -- the surviving era MDL sources and binaries this project reads
and runs: the MIT tapes, the vendored compiler and library trees, and the game
sources.  `src/pymdl/mdl/MANIFEST.tsv` records what is vendored and where each
file came from.  *Chapters 30, 38, appendix G.*

**apsim** -- the PDP-10 simulator used to run the era images from which the
oracle answers come.  *Chapter 37.*

## Things the manuals name but do not explain

**MUDDLE** -- MDL's original name, and still the `ATOM` whose `GVAL` is the
release number: `,MUDDLE` is `55` here.  The language was renamed but the
variable was not.  *Chapter 14.*

**release 55, release 105** -- the ITS and Tenex release numbers of the
interpreter the 1979 manual documents.  pymdl is a superset of both, defaulting
to 55.  *Chapter 1.*

**`LPROG\ !-INTERRUPTS`, `LMAP\ !-INTERRUPTS`, `LERR\ !-INTERRUPTS`** -- the
three `ATOM`s the interpreter binds to keep track of the innermost `PROG`, the
innermost `MAPF`/`MAPR`, and the last `ERROR` or `LISTEN`.  The backslash is part
of the `PNAME`, written so no program types one by accident, and each is an
ordinary rebound local value rather than a search of a stack.  *Chapters 13, 19.*

**`INITIAL`, `ROOT`, `ERRORS`, `INTERRUPTS`, `MUDDLE`** -- the five `OBLIST`s a
virgin MDL has.  A fresh pymdl has two more, the private oblists of the
preloaded pretty-printer and editor, which section 15.5 explicitly allows.
*Chapter 18.*

**`PACKAGE` (the oblist)** -- where package names live, so that `USE` can find
them; distinct from the `PACKAGE` `SUBR` that declares one.  *Chapters 28, 30.*

**"the 55", "the era"** -- throughout this book, MDL release 55 running under
ITS on an emulated PDP-10: the thing pymdl is measured against.
*Appendix E.*
