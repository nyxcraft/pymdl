# Native — what still runs through the PDP-10 compatibility layer

`gap.md` tracks one axis: whether pymdl's **observables** match the era.  It is
currently empty of witnessed and latent entries, and that is a real result --
but it says nothing about the second axis, which is what this file tracks:

> how much of MDL is **natively implemented**, and how much is borrowed from
> the in-process PDP-10 emulator.

The emulator is backward compatibility -- the way era-authored artifacts
(`.nbin`, `.fbin`, SAV pure blocks) get to run at all.  It is not the
destination.  A line here is something that reaches it.

**The rule (user, 2026-08-18):** each entry gets a *pymac equivalent* -- a
native implementation -- or is *removed*, unless the docs mention it or
something the docs mention requires it.

## The measured surface

`tests/pdp10census.py` wraps the emulator's production entry points and
records which tests reach them.  Full output:
a census of every emulator entry the suite reaches.

**98 of 811 tests (12%), in 7 files, every one about era artifacts or the
machine itself.**  `test_eval`, `test_phase*`, `test_corpus` and the Zork
tests do not appear: **ordinary MDL evaluation and Zork never reach the
emulator.**

There are six doors, and really one hot one -- `_machine_for` (2367),
`_load_block` (2361) and `execute_rsubr` (2356) are called in near-lockstep,
being the per-application machinery of a single operation.

| door | calls | what routes there | verdict |
|---|---|---|---|
| `execute_rsubr` | 2356 | applying an RSUBR whose code slot is real machine CODE | compat |
| `execute_pcode` | 477 | applying a purified RSUBR from a SAV database | compat |
| `apply_fixups` | 156 | reading an NBIN's binary portions | compat |
| `_its_call` | 115 | the ITS OS bridge; reachable only from era code | compat |
| `_machine_for`, `_load_block` | 2367 / 2361 | the above, plus DDT's view of core | compat + DDT |
| `_pdp10_m` (system.py) | -- | BLOAT-STAT's immovable/internal figures | **native work** |

## Nothing qualifies for removal

Every door is either the compatibility mission itself or doc-required:

- **Compat-only** -- `execute_rsubr`, `execute_pcode`, `apply_fixups`,
  `_its_call`.  These exist to load and run era artifacts.  Not removable, and
  not part of a pure-Python MDL either; they are the compatibility layer.
- **`ddt.py` / RDB** -- doc-mentioned (env-manual ch7.2) and required by the
  RDB package, so it stays.  It cannot get a native equivalent: its subject
  matter IS PDP-10 core -- breakpoints in memory, examine/deposit, symbols
  resolved through `squoze.tab55`.  There is no pure-Python meaning for
  "examine STACKF+3".  Machine-level by nature, kept as compatibility.
- **BLOAT-STAT** -- doc-required, and already degrades gracefully: it reads
  the Machine's code and heap regions when one exists and the era's initial
  constants otherwise.  A pure-Python end state wants a Python storage
  accounting instead.  A reporting change, not a capability one.

## The era compiler no longer needs the compat layer either

Written down here because it is the second axis, not the first: this is not a
native compilation path, it is the ERA compiler -- the authentic PCOMP -- with
nothing PDP-10 underneath it.

`EC_SOURCE=all EC_NO_MUDSAV=1` reads **14/14 with 49/49 packages clean**, and
the staged input contains no `<PCODE` reference at all.  So the compiler runs
from MDL source with the pure-mapping databases (`mudsav/sav.file`,
`fixup.file`) absent, which means `execute_pcode` and `apply_fixups` are not on
the path.  Code GENERATION still emits PDP-10 machine words -- that is what
this compiler is for, and the samples are checked by running the results -- so
`execute_rsubr` still is.

The last four dependencies were LIBRARY packages, all now MDL under
`src/pymdl/mdl/mdllib` (the tree mirroring ITS's library directory): NOW is the
era's own source verbatim, and DATIME, DOW and ITIME's one assembly block are
stand-ins derived from the decoded originals and their documentation.  Detail,
including the checks each was validated by, is in `pure-python.md`.

Both authentic modes still read 14/14 -- default (linked) and `EC_RAW=1` -- so
the emulator path is intact and tested.  That is the arrangement the project
wants: the ability to run PDP-10 code, with no part of the system requiring it.

## The conclusion that matters

**There is nothing to disentangle.**  The emulator is not woven into the
interpreter; it is a peripheral module reached by one operation.  So the
pure-Python goal does not require REMOVING anything -- it requires ADDING a
native compilation path, so that newly compiled code is Python rather than
PDP-10 words, leaving the emulator as compatibility for era-authored code.

ch19's type surface and the emulator are separable, and that is the seam the
work sits on: `RSUBR`, `RSUBR-ENTRY`, `CODE`, `PURIFY`, `GROUP-DUMP` and
`ENTRY-LOC` are documented MDL and must stay, but **nothing in ch19 requires
the code slot to hold PDP-10 words** -- `eval.apply` already ends its RSUBR
branch with `apply_evaluated(interp, target, args)`, "ch19: via code slot".

## Open native work

- ~~A Python code slot for RSUBRs~~ -- **already exists.**  `<PYCODE>` and
  `<PYDEFINE>` (`subrs/embed.py`) install a Python callable as a genuine ch19
  RSUBR, and the engine needed no change: `eval.apply` already dispatches
  through the code slot.
- **The front end exists too, for a subset.**  `pymdl/pycomp.py` compiles
  constants, a self-evaluating ATOM, `.X`, `,X`, COND, calls, and (round 50)
  PROG/REPEAT/SET/RETURN/AGAIN with a scope-stack local model, and (round 51)
  open-coded two-argument FIX arithmetic and comparisons -- **15.0x** on
  `<FIB 20>` and **32.4x** on a counting loop (14,992 -> 485,792 iters/sec),
  values differentially checked against the interpreter, and everything outside
  the subset REFUSED so the FUNCTION stays interpreted (ch5.1.1).  Round 51
  also added structure literals -- which is all "the mappers" needed, a mapper
  call being an ordinary call -- and round 51/increment 6 added the INDEX
  APPLICATION (`<2 .L>`), NTH/REST/PUT having already been ordinary calls.
  Round 51/increment 7 added SEGMENT splicing, sharing `eval.list_from_parts`
  so 7.6's tail-SHARING rule is the interpreter's own -- CODGEN's
  grow-and-walk idiom terminates compiled, which a copying compiler would hang
  on.
- **Coverage now matches the ERA compiler's own bar: 14 of 14.**  Round 52
  measured the native compiler against `era_compiler.SAMPLES` -- the same 14
  FUNCTIONs both authentic bars are driven over -- rather than against a corpus
  of its own choosing, and `tests/test_pycomp.py` imports that list instead of
  copying it, so a sample added for the machine-code bar becomes a native
  obligation at once.  Reaching 14 needed FSUBR calls REFUSED at compile time
  (`<AND .X <SETG MARK T>>` had been mis-compiled to code that raised
  `APPLY-OR-STACKFORM-OF-FSUBR`), AND/OR added as short-circuiting special
  forms, `FUNCTION` and `QUOTE` recognised as PURE FSUBRs and therefore
  compile-time constants, and `#DECL` **enforced** -- `enforce_decl` is True by
  default, so skipping DECLs would have silently given the era's CAREFUL-off
  behaviour.
- **Measured against a PROGRAM, not a bar: 61.7% of 1977 Zork.**  Round 53
  pointed the compiler at the game's 355 FUNCTIONs, which put the 14/14 sample
  result in proportion -- real code started at **11.3%**.  The refusal histogram
  then ordered the work instead of my taste: argument-list features were 74% of
  refusals, and `GO`/`BIND`/named activations (which I had ranked highly)
  appear zero times.  Adding "OPTIONAL"/"AUX", `<>`, and CLOSED FSUBR calls
  (174 of 181 FSUBR refusals were TELL alone) took it to 61.7%, with a
  whole-game differential playthrough BYTE-IDENTICAL to interpreted at 219
  FUNCTIONs compiled.  Two mis-compiles surfaced that the sample bar could not
  reach: a dropped OBLIST (`,LOOK!-WORDS` read as `,LOOK`) and the
  UNSPECIAL-locals divergence biting a real FUNCTION.
- **67.3% after round 55.**  A `#DECL` inside a PROG/REPEAT body had been
  compiled as a VALUE (refused as a "retyped LIST literal" -- a message naming
  the wrong thing); `,.X`, a GVAL whose ATOM is computed, now compiles; and the
  `"TUPLE"` argument-list marker is built through the interpreter's own
  `eval._stack_tuple`, so 9.2.1's storage lifetime is shared rather than
  reimplemented.  A first attempt also DECL-checked a PROG's bindings at entry,
  which the interpreter does not do -- it checks later `<SET>`s -- and that
  broke Zork's LEX until the whole-game differential and
  `probes/pycomp_bisect.py` named it.
- **A SECOND corpus, and 69.3% / 66.1%.**  Zork ran INTERPRETED, so measuring a
  compiler only against it flatters whatever the compiler already does.  MDLLIB
  SHIPPED compiled, and `tests/test_pycomp_mdllib.py` measures it: it started
  at 39.6% and named an OVER-STRICT refusal invisible on Zork -- a FREE variable
  reference (`.OBLIST`, `.OUTCHAN`) was refused for not being a Python local,
  where there is no Python local precisely BECAUSE there is no binding here, so
  it is simply read at run time from the binding stack, as interpreted code does
  and as era-compiled code does for a SPECIAL.  131 mdllib refusals against 4 in
  Zork.  With free reads/writes and a computed `.<form>` LVAL, mdllib reached
  **66.1%** and Zork **69.3%**.
- **Compiled code is now RUN, not just accepted.**  `PYMDL_PYCOMPILE_ALL=1`
  makes DEFINE compile every FUNCTION, turning any suite that exercises MDL into
  a correctness bar; `PYMDL_PYCOMPILE_ONLY` and `PYMDL_PYCOMPILE_LOG` make a
  failing test bisectable.  Off by default.  It found what reach measurements
  could not: SPECIAL binding is REQUIRED.
  **The largest cluster is closed, and it was not a compiler bug.**  Compiling
  `USE` made the whole PACKAGE "L" vanish from the boot -- `L-LISTP` and
  friends unassigned, `L-LOAD` left as npck's MDL FUNCTION -- and that was
  recorded here as a genuine compiler bug, with USE's oblist splicing named as
  where to look next.  It was one line of `pkgsys`: the gate that decides
  whether to load nl.2 asked `isinstance(<USE>, T.Function)`, so a COMPILED
  USE (an RSUBR) failed it and nl.2 was skipped in silence.  The gate means
  "USE is applicable" and now asks that.  **51 failures on the bar became 38**
  (`tests/test_library_system.py` pins it).
  What remains is wiring into `<USE "COMPILE">` with a RECORD file, which is a
  design decision rather than a gap: that interface currently drives the era
  compiler and both bars depend on it, so the native and authentic paths have
  to be given a way to coexist.
- **Known compiled-vs-interpreted divergences, era-correct and tested as
  decisions rather than left as surprises.**  None is a gap.md entry: they are
  what compiling means.
  1. A compiled PROG does not bind LPROG, so a bare `<RETURN>` in an
     INTERPRETED callee does not find it.  Compiled code pushes one opaque
     frame and publishes no PROG activation -- which is also why compiled code
     was never steppable by DEBUGR or MEND.
  2. UNSPECIAL locals are the LARGEST remaining limit on native compilation,
     and are now REFUSALS rather than silent divergences: a FUNCTION literal or
     an FSUBR argument that names one of the compiled function's locals, and
     `<ASSIGNED? X>`-style binding SUBRs naming one, are all refused.  **This is
     the manual's DEFAULT, not a shortcut** -- ch5: "variables which aren't
     declared SPECIAL aren't SPECIAL ... available only to the RSUBR in which
     they are declared".  Round 55 measured what implementing the SPECIAL case
     would buy: across Zork's 355 FUNCTIONs exactly ONE local is DECLed SPECIAL
     and SPECIAL-MODE is unset, so those ~109 FUNCTIONs are not compilable under
     the ERA's rules either.  Not built; pymdl already has the model
     (`env._specialty_ok`, `<SPECIAL ...>` wrappers, `_special_mode`) if a
     corpus ever needs it.  Round 56 re-tested that on mdllib, which HAS 60
     SPECIAL-declaring FUNCTIONs: 29 compile without any SPECIAL work (they
     needed free-variable ACCESS, not SPECIAL BINDING), and of the 31 still
     refused only **13** are blocked by an unspecial-locals reason -- 10 of
     them `<ASSIGNED? X>` of the function's own local.  So SPECIAL BINDING is
     worth ~13 FUNCTIONs / 3.4% of mdllib: a bounded prize with a number
     attached, not the unlock it was first billed as.
  3. A MACRO redefined AFTER a caller was compiled is not seen by it: the
     expansion is in the compiled code.  17.2.2's own example shows the
     interpreted behaviour (redefining DOUBLE changes an existing
     INC-AND-DOUBLE); compiled, it cannot, exactly as the era compiler could
     not.  `tests/test_macros.py` runs that one interpreted, marked
     `no_pycompile`.
  4. Two-argument FIX arithmetic and comparisons are OPEN CODED, so a
     redefined `+` or `L?` is not seen
     by compiled code (999 interpreted against 3 compiled, measured).  The era
     compiler emits an ADD instruction rather than a call and behaves the same.
     Exact late-binding fidelity here would cost a GVAL lookup per operation
     and most of the speedup; the era-faithful option was taken.
- **The SUBR-vs-RSUBR asymmetry for pymac PACKAGES** is separate and open: a
  pymac entry is bound as a `SUBR` (`pymaclib.define_entry`), where the era's
  compiled package gives an `RSUBR`.  `embed.py` shows the shape that would
  close it; migrating the nine packages is a decision, not a discovery, since
  some of them (SORTX) stand in for era SUBRs and should stay SUBRs.
- **A distinct type for a Python code slot.**  It reports `SUBR` where an era
  RSUBR reports `CODE`, and CHTYPE cannot bridge them -- an era CODE is
  PRIMTYPE UVECTOR of words.  A third code flavour beside `CODE` and `PCODE`
  would be idiomatic.
- **BLOAT-STAT storage accounting** in pure Python.
- **SAVE of a compiled FUNCTION is answered: it travels as its RECIPE.**  A
  SAVE pickles the world and pycomp's code slot is a function `exec`'d into a
  private namespace, so a SAVE with any compiled FUNCTION alive used to die
  "Can't pickle <function _compiled>" -- 8 failures on the compile-everything
  bar.  It never needed pickling: the generated source plus its constant and
  #DECL tables ARE the RSUBR (`rsubr_from_source`, which exists so an object
  file can carry one), so the SUBR serialises as that pair and is rebuilt on
  RESTORE.  Bar: 38 failures became 30.
- **A compiled call now follows an `<ENTRY>` that re-homes its callee.**  A
  package's ENTRY comes after the DEFINEs that use it, so a callee compiled
  inside one is compiled against the package's INTERNAL oblist and moves a few
  forms later.  pycomp froze the (name, oblist) pair and looked there forever
  -- compiled RDB asked for ('RUNBREAK', 'IRDB') long after RUNBREAK had
  become ('RUNBREAK', 'RDB').  It carries the ATOM and reads `.oblist` at call
  time now, which is what interpreted code has always done.  Bar: 30 -> 26.
- **A compiled FUNCTION's arity error blames the APPLIER, as the era does.**
  MDL 55 names only EVAL (a FORM was being evaluated) or APPLY.  The check
  lives in pycomp's generated prologue, which cannot know which path reached
  it, so it named the FUNCTION and carried no era arguments; the dispatcher
  refuses the call first now, as it always has for interpreted FUNCTIONs.
  `apply` was also dropping `call_form` when it delegated to an RSUBR's code
  slot, which made every compiled arity error say APPLY.
- **A compiled `<SET>` is DECL-checked by the FUNCTION's own #DECL**, however
  the name is bound.  pycomp asked the BINDING scope for a declaration, so an
  inner PROG binding the name hid the function's; and a free SET of a declared
  name went out through `_setfree`, which never consulted the table.  Both are
  TYPE-MISMATCH interpreted.  Bar: 18 -> 16.
- **A caller of a callee that wants UNEVALUATED arguments is refused.**  An
  `"ARGS"` parameter takes the caller's argument list itself, sharing the
  caller's FORM; a QUOTEd parameter takes its form.  Compiled code has only
  evaluated arguments to give, and the era answers
  MEANINGLESS-PARAMETER-DECLARATION for exactly that.  pycomp already refused
  to COMPILE such a function and happily compiled its CALLERS, which then
  failed at run time.  Bar: 16 -> 15.
- **Nine tests measure the frame, not the compiler, and now say so.**  A
  compiled function pushes ONE opaque frame and has no body: EDIT cannot
  install a breakpoint into it, DEBUGR cannot step it, a frame walk sees the
  function where the interpreter shows EVAL per form, and an ACTIVATION or a
  frame-aware LLOC cannot reach locals that are Python locals.  ch14's
  SPECIAL-CHECK is the sharpest of them -- it exists to SIMULATE compiled
  binding access, and compiled pymdl does the real thing, so compiling it
  would measure the simulation against what it simulates.  All nine carry
  `@pytest.mark.no_pycompile` and their reason.  Bar: 15 -> 5.
- **Compiled code polls interrupts, as the era's `INTGO` does.**  MDL delivers
  an interrupt at "well-defined points" (ch21.7.1), and the interpreter's are
  inside `evaluate`.  Compiled control flow does not pass through it, so a
  compiled REPEAT was a Python `while` that never yielded: an IPC inquiry
  aimed at a target running `<BUSY 20000>` went unanswered for as long as the
  loop ran.  MIT's own compiled UNRELATE has `<INTGO>` after the prologue and
  at its loop top; pycomp emits it in both places, and it costs one attribute
  read when nothing is armed.  Bar: 5 -> 3.
- **The harness is transparent to the compiler itself.**  Under
  PYMDL_PYCOMPILE_ALL every DEFINE is compiled on the spot, so `<COMPILE FOO>`
  and FILE-COMPILE's group walk found RSUBRs where FUNCTIONs belonged and both
  drivers refused their own input "not a FUNCTION".  Three seams: the hook's
  RSUBR now carries its source FUNCTION and the drivers unwrap it; the
  FILE-COMPILE scratch interpreter opts out of the hook; and the era-compiler
  session opts out AT CREATION -- after load() was too late, its boot is where
  its own source-staged DEFINEs run.  Bar: 3 -> 1.
- **A forward-referenced MACRO evaluated its arguments twice.**  The
  known-at-compile-time macro is inlined (ch17.2); this was the other case --
  the callee UNDEFINED when the caller compiled, so the call is late bound and
  the fetched value turns out to be a MACRO at run time.  Handing it the
  already-evaluated arguments as its "raw" forms ran them AGAIN in the
  expansion.  PPRINT is where it bit: FORMS calls FORM-PPRINT five hundred
  lines before the DEFMAC exists, the expansion spliced the VALUE
  `<USE "TEMHLP">` into a PROG binding init, that init re-ran the USE, and
  USE's return value -- the ATOM USE -- became NORMFORM's argument, dying
  `<1 USE>` three frames away.  Each value travels inside a QUOTE now.
  **Bar: 1 -> 0.**

**The compile-everything bar is at ZERO** (2026-08-24).  976 tests pass with
every FUNCTION compiled, the same 976 that pass interpreted.  The arc ran
51 -> 0.  What it cost is worth recording, because the shape repeated: three
of the clusters were not compiler bugs at all but infrastructure assumptions
about how compiled code is REPRESENTED, nine tests were measuring the frame
rather than the compiler and needed a documented decision instead of a fix,
and the six genuine mis-compiles were each found by comparing a compiled run
against an interpreted one on the same input rather than by reading code.

- **Known compiled-vs-interpreted divergences, era-correct and tested as
  decisions rather than left as surprises.**  None is a gap.md entry: they are
  what compiling means.
  1. A compiled PROG does not bind LPROG, so a bare `<RETURN>` in an
     INTERPRETED callee does not find it.  Compiled code pushes one opaque
     frame and publishes no PROG activation -- which is also why compiled code
     was never steppable by DEBUGR or MEND.
  2. UNSPECIAL locals are the LARGEST remaining limit on native compilation,
     and are now REFUSALS rather than silent divergences: a FUNCTION literal or
     an FSUBR argument that names one of the compiled function's locals, and
     `<ASSIGNED? X>`-style binding SUBRs naming one, are all refused.  **This is
     the manual's DEFAULT, not a shortcut** -- ch5: "variables which aren't
     declared SPECIAL aren't SPECIAL ... available only to the RSUBR in which
     they are declared".  Round 55 measured what implementing the SPECIAL case
     would buy: across Zork's 355 FUNCTIONs exactly ONE local is DECLed SPECIAL
     and SPECIAL-MODE is unset, so those ~109 FUNCTIONs are not compilable under
     the ERA's rules either.  Not built; pymdl already has the model
     (`env._specialty_ok`, `<SPECIAL ...>` wrappers, `_special_mode`) if a
     corpus ever needs it.  Round 56 re-tested that on mdllib, which HAS 60
     SPECIAL-declaring FUNCTIONs: 29 compile without any SPECIAL work (they
     needed free-variable ACCESS, not SPECIAL BINDING), and of the 31 still
     refused only **13** are blocked by an unspecial-locals reason -- 10 of
     them `<ASSIGNED? X>` of the function's own local.  So SPECIAL BINDING is
     worth ~13 FUNCTIONs / 3.4% of mdllib: a bounded prize with a number
     attached, not the unlock it was first billed as.
  3. A MACRO redefined AFTER a caller was compiled is not seen by it: the
     expansion is in the compiled code.  17.2.2's own example shows the
     interpreted behaviour (redefining DOUBLE changes an existing
     INC-AND-DOUBLE); compiled, it cannot, exactly as the era compiler could
     not.  `tests/test_macros.py` runs that one interpreted, marked
     `no_pycompile`.
  4. Two-argument FIX arithmetic and comparisons are OPEN CODED, so a
     redefined `+` or `L?` is not seen
     by compiled code (999 interpreted against 3 compiled, measured).  The era
     compiler emits an ADD instruction rather than a call and behaves the same.
     Exact late-binding fidelity here would cost a GVAL lookup per operation
     and most of the speedup; the era-faithful option was taken.
- **The SUBR-vs-RSUBR asymmetry for pymac PACKAGES** is separate and open: a
  pymac entry is bound as a `SUBR` (`pymaclib.define_entry`), where the era's
  compiled package gives an `RSUBR`.  `embed.py` shows the shape that would
  close it; migrating the nine packages is a decision, not a discovery, since
  some of them (SORTX) stand in for era SUBRs and should stay SUBRs.
- **A distinct type for a Python code slot.**  It reports `SUBR` where an era
  RSUBR reports `CODE`, and CHTYPE cannot bridge them -- an era CODE is
  PRIMTYPE UVECTOR of words.  A third code flavour beside `CODE` and `PCODE`
  would be idiomatic.
- **BLOAT-STAT storage accounting** in pure Python.
- **SAVE of a compiled FUNCTION is answered: it travels as its RECIPE.**  A
  SAVE pickles the world and pycomp's code slot is a function `exec`'d into a
  private namespace, so a SAVE with any compiled FUNCTION alive used to die
  "Can't pickle <function _compiled>" -- 8 failures on the compile-everything
  bar.  It never needed pickling: the generated source plus its constant and
  #DECL tables ARE the RSUBR (`rsubr_from_source`, which exists so an object
  file can carry one), so the SUBR serialises as that pair and is rebuilt on
  RESTORE.  Bar: 38 failures became 30.
- **A compiled call now follows an `<ENTRY>` that re-homes its callee.**  A
  package's ENTRY comes after the DEFINEs that use it, so a callee compiled
  inside one is compiled against the package's INTERNAL oblist and moves a few
  forms later.  pycomp froze the (name, oblist) pair and looked there forever
  -- compiled RDB asked for ('RUNBREAK', 'IRDB') long after RUNBREAK had
  become ('RUNBREAK', 'RDB').  It carries the ATOM and reads `.oblist` at call
  time now, which is what interpreted code has always done.  Bar: 30 -> 26.
- **A compiled FUNCTION's arity error blames the APPLIER, as the era does.**
  MDL 55 names only EVAL (a FORM was being evaluated) or APPLY.  The check
  lives in pycomp's generated prologue, which cannot know which path reached
  it, so it named the FUNCTION and carried no era arguments; the dispatcher
  refuses the call first now, as it always has for interpreted FUNCTIONs.
  `apply` was also dropping `call_form` when it delegated to an RSUBR's code
  slot, which made every compiled arity error say APPLY.
- **A compiled `<SET>` is DECL-checked by the FUNCTION's own #DECL**, however
  the name is bound.  pycomp asked the BINDING scope for a declaration, so an
  inner PROG binding the name hid the function's; and a free SET of a declared
  name went out through `_setfree`, which never consulted the table.  Both are
  TYPE-MISMATCH interpreted.  Bar: 18 -> 16.
- **A caller of a callee that wants UNEVALUATED arguments is refused.**  An
  `"ARGS"` parameter takes the caller's argument list itself, sharing the
  caller's FORM; a QUOTEd parameter takes its form.  Compiled code has only
  evaluated arguments to give, and the era answers
  MEANINGLESS-PARAMETER-DECLARATION for exactly that.  pycomp already refused
  to COMPILE such a function and happily compiled its CALLERS, which then
  failed at run time.  Bar: 16 -> 15.
- **Nine tests measure the frame, not the compiler, and now say so.**  A
  compiled function pushes ONE opaque frame and has no body: EDIT cannot
  install a breakpoint into it, DEBUGR cannot step it, a frame walk sees the
  function where the interpreter shows EVAL per form, and an ACTIVATION or a
  frame-aware LLOC cannot reach locals that are Python locals.  ch14's
  SPECIAL-CHECK is the sharpest of them -- it exists to SIMULATE compiled
  binding access, and compiled pymdl does the real thing, so compiling it
  would measure the simulation against what it simulates.  All nine carry
  `@pytest.mark.no_pycompile` and their reason.  Bar: 15 -> 5.
- **Compiled code polls interrupts, as the era's `INTGO` does.**  MDL delivers
  an interrupt at "well-defined points" (ch21.7.1), and the interpreter's are
  inside `evaluate`.  Compiled control flow does not pass through it, so a
  compiled REPEAT was a Python `while` that never yielded: an IPC inquiry
  aimed at a target running `<BUSY 20000>` went unanswered for as long as the
  loop ran.  MIT's own compiled UNRELATE has `<INTGO>` after the prologue and
  at its loop top; pycomp emits it in both places, and it costs one attribute
  read when nothing is armed.  Bar: 5 -> 3.
- **The harness is transparent to the compiler itself.**  Under
  PYMDL_PYCOMPILE_ALL every DEFINE is compiled on the spot, so `<COMPILE FOO>`
  and FILE-COMPILE's group walk found RSUBRs where FUNCTIONs belonged and both
  drivers refused their own input "not a FUNCTION".  Three seams: the hook's
  RSUBR now carries its source FUNCTION and the drivers unwrap it; the
  FILE-COMPILE scratch interpreter opts out of the hook; and the era-compiler
  session opts out AT CREATION -- after load() was too late, its boot is where
  its own source-staged DEFINEs run.  Bar: 3 -> 1.
- **OPEN, characterised: compiling PPRINT's `FORMS` breaks `FILE-TEMPLATE`.**
  `PYMDL_PYCOMPILE_ONLY=FORMS` alone reproduces it (bisected with
  `tools/pycomp_bisect_test.sh`).  What is established:
    - the failure is `<1 USE>` -- indexing an ATOM -- raised inside
      `_eval_param_init`, evaluating NORMFORM's own `"EXTRA" (L1 <1 .L>)`.
      So NORMFORM received the atom `USE` where it should have had the FORM
      `<USE "TEMHLP">`.
    - interpreted, FORMS recurses fifteen times over the form and its
      elements; compiled it makes one call, computes FLATSIZE identically
      (79), and then diverges.
    - `FORM-PPRINT` is a DEFMAC with quoted parameters, so it is inlined into
      compiled FORMS rather than called.  Its expansion binds an inner L and
      `L1 <1 .L>` and dispatches on L1; the generated NORMFORM call sites pass
      the inner L, which READS correctly.
    - ruled out by direct comparison, each identical compiled and
      interpreted: `==?` on ATOMs, the TYPE? chain, `<GET <TYPE x> PPRINT>`,
      MONAD? of an ATOM, bare-ATOM arguments, SPECIAL propagation from a
      compiled binder to an interpreted callee, the FITS? binding balance,
      and FORMS itself on every input tried in isolation.
    - disabling macro inlining does NOT fix it, but that is not conclusive:
      without inlining the macro is compiled as a CALL, which is the older
      wrong path.
  It is a real mis-compile, not a divergence, so the test stays failing
  rather than being marked.
- **A MACRO call is EXPANDED at compile time (ch17.2), not compiled as a
  call.**  Compiled as an application a macro gets EVALUATED arguments and its
  expansion is never evaluated -- a different program, and a silent one.  LUP's
  LENHACK found it: a DEFMAC that reads and writes a length field, so compiled
  GC-ALLOC never wrote it back and LIB-GC rebuilt the 1976 library wrong (302
  packages / 2491 entries became 368 / 1009) with no error anywhere.
- **A `<SET>`'s value is what it set, at that moment.**  pycomp returned the
  VARIABLE, which reads it again later: the manual's own 17.2.2 example,
  `<+ <SET Y <+ 1 .Y>> <SET Y <+ 1 .Y>>>`, answered 6 where MDL answers 5.
  Bar: 26 -> 20.
- **Still undecided:** what `GROUP-DUMP` and `PURIFY` mean for the same RSUBR.
  The era operations write and map CODE WORDS; a callable has none.  SAVE now
  shows the shape an answer can take -- carry the recipe, not the words -- but
  GROUP-DUMP writes an era-format NBIN that another MDL is supposed to read,
  which a Python recipe is not.  Needs a decision before a native compiler can
  claim ch19 parity.
- **Not native, by nature:** DDT/RDB.
