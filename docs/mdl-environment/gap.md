# Gaps — deferred / out-of-scope items to revisit

A running record of things the MDL-manual audits have deliberately **not** implemented,
so they can be reconsidered later. Each entry says *what*, *where it's documented*, *why
it was deferred*, and *what revisiting it would take*. "Out of scope" here means "not
needed to run 1977 Zork and not cheaply faithful in pymdl's model" — not "never".

Most deferrals trace to a few structural facts about pymdl:

- **No compiler / RSUBRs / object files.** pymdl interprets MDL source directly; there are
  no compiled RSUBRs, FBIN/NBIN/SAV files, or a code generator.
- **No on-disk binary library.** Packages load from vendored source, not from a LIBMUD
  binary library file with its hash-bucket directory format.
- **No datfiles.** The compiler's data-file optimization (MANIFEST/NEWTYPE/DECL extraction)
  has nothing to optimize.
- **Line-buffered TTY, no raw single-key / true interactive stepping.** Host stdio; scripted
  input. Interactive char-at-a-time tools can't be driven to completion headlessly.
- **greenlet optional.** PROCESS/coroutine features need it (now installed in this env).

When you implement one of these, move it to a "Resolved" note at the bottom (or delete it)
with the commit, the way the bug reports in `docs/reports/` are closed.

---

## The MDL Programming Environment (Lebling) — `docs/mdl-environment/`

This manual describes packages and tools layered *on* MDL (package system, debugger,
library, compiler, assembler, standalone aids). Most of it is compiler/assembler/library
machinery with no analog in a pure interpreter (see the structural facts above); only gaps
are listed.
- **Chapter 0 (front matter).** No gaps. (No technical content.)
- **Chapter 1 (overview).** No gaps. (A roadmap of the later chapters.)
- **Chapter 2 (the package system).** No gaps. (Full on-disk LIBMUD library file format /
  datfiles remain the ch4 deferral.)
- **Chapter 3 (program writing / debugging aids).** Differences:
  - `<DEBUG>`'s one-step debugger (§3.5) now runs its target to the correct result on
    function-calling code (`<DEBUG <SQ 3>>` → 9), and the single-step machinery engages: the
    `^B` BEGIN-CHAR handler arms `1STEP`, and each EVAL of the target RESUMEs the debugger
    PROCESS with an EVLIN/EVLOUT TUPLE (thousands of step-hook fires). What does *not* surface
    is the interactive step *display*: MAIN-LOOP's per-step level accounting (FRAME-COUNT /
    CURLEV vs the DISMISS floor, tracked across the greenlet PROCESSes) keeps DSTATE off the
    IPRINTER branch, so no `=> object` trace is printed and there are no per-step stops to
    drive. So the debugger evaluates correctly but doesn't show its one-step trace headlessly.
    (Was previously a hard hang — a HANDLER re-add self-cycle, fixed 2026-07-01.) See
    [[project-debugr-resume]].
  - `DFL` source-file reload (§3.10) is staged, gated on a reload-from-source model feature.
- **Chapter 4 (the library system).** Differences:
  - Dynamic loading (§4.1.2) of an entry advertised by *more than one* PACKAGE picks the
    first rather than prompting the user to choose (no interactive console).
  - Internal library functions (§4.1.9): `PACKAGE-FIND`/`ENTRY-FIND`/`DEFER-FIND` are still the
    binary-library versions (unused — `USE`, dynamic loading, `USE-DEFER`, and `USE-DATFILE`
    go through the catalog/datfile instead).
  - The binary `.nlib` hash index (§4.1.6) isn't read — the text `.dat` datfile is used for the
    catalog instead; a function entry loaded from the datfile defers to a pymac for its body
    (the original compiled RSUBR can't run).
  - Library maintenance — PACKAGE "LUP" (§4.1.10): `LUP-ADD-PACK`/`LUP-DEL`/`LIB-GC` — the
    binary-library writer (no analog for a source/datfile directory).
  - Pure-mapping library (§4.2): FBIN/SAV/FIXUP memory-mapped RSUBR *machine code* and
    `DBMAIN` — PDP-10 code with relocation, no pymac analog.
- **Chapter 5 (the compiler).** Differences (no compiler / RSUBR code generation / object
  files — out of scope as machinery; the type info it optimizes with, DECL/NEWTYPE/SPECIAL,
  is enforced at runtime instead, and FLOAD is present):
  - Compiler drivers (§5.1.1): `COMPILE`/`FILE-COMPILE`/`FCOMP`/`STATUS`/`PCOMP`/`NPCOMP`.
  - Compiler switches (§5.1.2): `DEBUG-COMPILE`/`PRECOMPILED`/`REDO`/`PACKAGE-MODE`/…/
    `HAIRY-ANALYSIS`, and `GROUP-LOAD` (`EXPFLOAD`/`EXPSPLICE`).
  - COMBAT (§5.2): the plan-file compiler front-end.
  - Compiler internals (§5.3): the passes and internal TYPEs (`NODE`/`DATUM`/`AC`/`ADDRESS`/
    `OFFPTR`), AC allocation, peephole, GLUE. (`RSUBR`/`RSUBR-ENTRY` exist as TYPEs for reading
    compiled-file structure; their PDP-10 code bodies aren't executed.)
- **Chapter 6 (making it run faster).** Differences (compiled-code performance / GC pressure;
  no analog — pymdl uses Python's memory management; the runtime `TEMPLATE` type is implemented
  and `PURIFY` is a correct no-op):
  - A `TEMPLATE`'s bit-packing widths (§6.6) carry no interpreter meaning, so a sized field
    like `(FIX 18)` isn't overflow-checked.
  - GLUE / GLUE bits (§6.1–6.2): `GROUP-GLUE`.
  - PDUMP / FBIN (§6.3); SUBRFY (§6.4).
  - Purification machinery (§6.5): `GROUP-PURIFY`, the `"CLEAN"` package.
  - TEMHAK (§6.6.2): `TEMPLATE-DUMP`/`FILE-TEMPLATE`.
- **Chapter 7 (the assembler).** Differences (the PDP-10 MDL assembler turns MDL assembly
  FORMs into RSUBRs; pymdl never assembles to machine code, so the whole chapter is deferred —
  `RSUBR`/`RSUBR-ENTRY` exist only as readable TYPEs, their code bodies never executed):
  - Assembler drivers (§7.1): `FILE-ASSEMBLE`/`ASSEMBLE`/`ASSEM`.
  - Source model + pseudo-ops (§7.1.3–7.1.9): FORMs→instructions, `OPCODE`/`ADDRESS`, the
    assembly OBLIST path, `TITLE`/`END`/`BYTE`/`SQUOZE`/`MQUOTE`/… and the GLUEable-RSUBR
    code layout.
  - DDT "RDB" (§7.2): `RFREEZE`/`RBREAK`/`ADR`/`RUNBREAK`.
  - Unassembler "UNASSM" (§7.3): `UNASSEMBLE`.
- **Chapter 8 (informational aids).** Differences:
  - MUDCOM (§8.1): source diff / syntax checker (`MUDCHK`/`MUDLST`/`MUDFND`) — a PDP-10
    assembly program with no high-level MDL source (the `mudcom.utt045` in the archive is an
    unrelated list-utility library, not this program), so out of scope.
  - MAT (§8.2): the authentic MDL listing program runs on pymdl — vendored verbatim
    (`src/pymdl/mdl/mat.mud`) and driven end-to-end (`tests/test_mat.py`): title banner,
    numbered source with per-line cross-references, symbol table (`/U` per-type), and the
    `/C` cross-reference listing. Residual difference: XGP output (`/X`, `/F` fonts) targets
    the physical Xerox Graphics Printer we don't have, so listings are lineprinter-form only.
  - MUDINQ (§8.3): the IPC client (INQUIRE) runs **end-to-end** on pymdl's IPC device —
    vendored verbatim (`src/pymdl/mdl/inquire.mud`) and driven through the full round-trip
    (`tests/test_mudinq.py`): the client INQUIREs an expression at a target MDL, the target
    `PARSE`+`EVAL`s it and mails the result to a file, and the client `OPEN`s that file and
    `FILECOPY`s it to output. Closing it needed `OPEN` to parse ITS/TOPS-20 filespecs
    (`DEV:SNAME;FN1 FN2`, `DEV:<DIR>FN1.FN2`) reversibly into the CHANNEL name slots, so the
    reply filespec the target builds from `<10 ch>;<7 ch> <8 ch>` reopens the same file; the
    message's `<FRAME <FRAME <FRAME>>>` shield is satisfied by inquiring a *busy* target (the
    real use — MDL interrupts poll during a running `EVAL`, so the handler fires with frames
    beneath it). Not implemented: the standalone `STATUS`/`WHOM` command aliases.

---

## The MDL Programming Language (the first manual)

This manual describes **the interpreter itself** (which pymdl is), so chapters are mostly
already implemented; the audit is verify-and-find-residual-gaps. Only gaps are listed.

- **Chapter 0 (front matter) / `index.md` (title, transcriber's notes, copyright).** No gaps.
  (No technical content.)
- **Chapter 1 (basic introduction).** Interrupting/aborting a *running* eval differs from
  real MDL (the typing-phase editing — ESC, `!$`, rubout, `^@`/`^D`/`^L` — is faithful):
  - `^S`/`^O` (abort): the `^S` byte never reaches pymdl. The listener runs the tty in
    **cbreak**, which leaves terminal flow-control (`IXON`) on, so the OS intercepts `^S`
    as XOFF (pause output). Real MDL put the tty in raw mode with flow-control off and
    read `^S` itself. pymdl substitutes `^C`/SIGINT as the abort key.
  - `^G` (recoverable interrupt — stop, inspect, `<ERRET T>` to resume): pymdl evaluates
    **synchronously** in Python, so it isn't reading the keyboard mid-eval; there's no
    async hook to raise into the evaluator at a safe point and resume. `^C` can abort a
    run but not the *reversible* interrupt-and-continue that `^G` provides.
  - Closing these would mean: raw mode (`~IXON`, `~ISIG`) so MDL sees `^S`/`^G` directly,
    plus a signal/poll hook in `eval` to interrupt-and-resume. Terminal-only; nothing the
    game or tests exercise (they feed complete expressions).
- **Chapter 2 (read/eval/print).** One difference:
  - FLOAT is a Python double, not a 36-bit PDP-10 float: wider range/precision, and it
    PRINTs via Python repr (`1.2345`) rather than MDL's fixed significant-figure form
    (`1.2345000`). *Revisit:* an MDL float-formatter (needs the exact algorithm — e.g.
    `1.2345`→`1.2345000` but `1.0`→`1.0`).
- **Chapter 3 (built-in functions / arithmetic).** Two differences:
  - Deliberate deviation: `<MIN>`/`<MAX>` (0 args) return the largest/smallest **FIX**,
    though §3.5 (PDF-confirmed) says the greatest/least FLOAT. The game does
    `</ <CHTYPE <MIN> FIX> 2>` (defs.mud) — it bit-reinterprets the greatest FLOAT
    (`0377777777777`) to the FIX `2³⁵−1`; pymdl FLOATs are Python doubles and can't do that
    36-bit reinterpretation, so returning the FIX extreme directly gives the identical
    result (BIGFIX = `(2³⁵−1)/2`). Observably equivalent.
  - `RANDOM` is not bit-compatible with real MDL's generator, so its sequence isn't
    authoritative (deterministic by default; `seed_random` / `repl --random` vary it).
- **Chapter 4 (values of atoms).** No gaps.
- **Chapter 5 (simple functions).** One difference:
  - READ discards comments (`;obj`) rather than remembering/associating them with their
    position (§5.5 / ch13 associations). Deferred to the ch13 audit (associations).
- **Chapter 6 (data types).** Differences:
  - `EVALTYPE` is a no-op (§6.4.4): a custom evaluation rule isn't honored
    (`<EVALTYPE GRITCH LIST>` then `#GRITCH (A <+ 1 2>)` stays unevaluated), and the 1-arg
    query returns the type itself instead of `#FALSE ()` / the current *how*.
  - `PRINTTYPE` is a no-op (§6.4.4): a custom PRINT rule isn't honored (the ROMAN-PRINT
    example doesn't take effect), and the 1-arg query returns the type instead of
    `#FALSE ()` / the current *how*.
  - The reader's `#type` notation CHTYPEs via a direct, un-checked `.chtype()`, so a `#type`
    literal whose primtype doesn't match (or names an undefined TYPE) is read without the
    §6.3.4 error that `<CHTYPE>` now raises.
  - `ALLTYPES` returns a fresh VECTOR, not the interpreter's own TYPE vector (§6.4.1 "look,
    but don't touch"), so the game's `<PUT <ALLTYPES> 6 …>` is a no-op.
- **Chapter 7 (structured objects).** Differences:
  - Deliberate deviation: `REST` does **not** CHTYPE its result to the `PRIMTYPE` (§7.1.3) —
    `<REST '<A B C>>` stays a `FORM`, and `<REST x 0>` (whose only documented effect is that
    `TYPE`→`PRIMTYPE` change) is a no-op. Making it faithful strips the game's `NEWTYPE`/
    `TUPLE` structures to their primtype and trips the game's DECLs (`SET FS is a VECTOR`,
    `SET PAIRS is a VECTOR`) — incompatible with pymdl's hybrid load, like the DEFINE guard.
  - `CHUTYPE` of a `LOSE` `UVECTOR` doesn't replace the elements with "empty" objects of the
    new type (§7.6.5.2 exception): `<CHUTYPE <IUVECTOR 2> FORM>` keeps the `#LOSE`s instead
    of giving `![<> <>!]`.
  - A `PRIMTYPE` `WORD` object other than `FIX` (`LOSE`, a `NEWTYPE` like `GARGLE`, a
    `TYPE-C`) prints its word in decimal (`#LOSE 0`), not the octal `#LOSE *000000000000*`
    form (§6.2 / appendix-1).
  - Deliberate deviation: `PRINT`/`LENGTH` of a self-referencing structure terminate
    (the printer caps at depth 200 with `…`) rather than recursing forever as real MDL does
    (§7.8). Faithfulness here means an infinite loop; pymdl fails safe instead (the corpus
    round-trip and rooms↔exits cycles rely on this).
- **Chapter 8 (truth).** No gaps.
- **Chapter 9 (functions / argument lists).** Differences:
  - An `ACTIVATION` is represented as a magic `ATOM` (PNAME `ACTIVATION` with a hidden
    attr), not its own TYPE: `"NAME"`/`"ACT"`/the `ACT`-before-arglist atom has `<TYPE>`
    `ATOM`, not `ACTIVATION` (§9.8). `AGAIN`/`RETURN` still work (they read the attr).
  - `ENVIRONMENT` is unsupported: `"BIND"` binds the activation rather than the call-time
    `ENVIRONMENT`, and `EVAL`/`SET`/`LVAL`/`VALUE`/`BOUND?`/`ASSIGNED?`/`UNASSIGN` ignore a
    final `ENVIRONMENT` argument (§9.7, §9.7.1) — so `<EVAL obj env>` evaluates in the
    current environment (the WRONG/RIGHT and "correct INC" idioms don't distinguish envs).
  - `LEGAL?` always returns `T` for a `TUPLE`/`ACTIVATION` returned from its generating
    Function (§9.2.1, §9.8): pymdl keeps stack objects alive (Python GC), so they never go
    "illegal". Architectural.
- **Chapter 10 (looping).** No gaps.
- **Chapter 11 (input/output).** Differences, all environment-class (pymdl has no
  PDP-10/ITS host):
  - `SAVE`/`RESTORE` round-trip interpreter state via a host mechanism rather than a 36-bit
    address-space image, and `RESTORE` returns `T` inline instead of never-returning and
    causing the original `SAVE` to return `"RESTORED"` and resume mid-program (§11.6).
  - The `"NET"` device is a modern TCP substitute, not ARPAnet NCP — addressing uses the
    Tenex `"NET:host:port"` form and `NETSTATE`/`NETACC` codes aren't the original (§11.10).
  - `ECHOPAIR` (tying an input/output channel pair for rubout echo), display modes, and
    the ITS pseudo-terminal `READCHR`→`-1` convention have no analogue (§11.8).
- **Chapter 12 (locatives).** One difference:
  - `LEGAL?` of a `LOCD` to an `LVAL` whose binding has been popped returns `T` (and `IN`
    still works) rather than going illegal (§12.1.1) — same architectural cause as the ch9
    `TUPLE`/`ACTIVATION` note: pymdl keeps stack bindings alive (Python GC).
- **Chapter 13 (association / properties).** One difference:
  - READ doesn't remember comments: a `;comment` isn't attached to the following object's
    position as a `COMMENT` association (`<GET <REST .N 2> COMMENT>`), and a top-level
    comment isn't `PUT` on the CHANNEL (§13.3; the ch5-deferred feature).
- **Chapter 14 (data-type declarations).** Differences:
  - The runtime SET/arg DECL enforcement checks `[REST …]`/`[OPT …]` tails *shallowly*
    (only the first repetition), so a wrong-typed later element passes during a `SET` or
    function call (§14.2/14.8). Deliberate: deep checking is slower and the game's own DECLs
    aren't all deeply satisfied, so the sources only load clean shallow. (`DECL?` itself is
    deep, per §14.8.)
  - An `OFFSET` applied to a structure doesn't check the structure against the OFFSET's
    Pattern (§14.8): `<<OFFSET 1 '<VECTOR FIX>> '[A B]>` returns `A` instead of erroring.
  - `GET-DECL` of a *local* doesn't return its declared Pattern (returns `#FALSE`); it works
    for a global and for an `OFFSET`. `PUT-DECL` isn't honored — it returns the atom but leaves
    the Pattern and the DECL check unchanged (§14.7.3).
  - A `NEWTYPE`'s optional DECL isn't enforced on `CHTYPE` (§14.6): `<CHTYPE [1.0 2] CNUM>`
    succeeds though `CNUM`'s decl requires two `FLOAT`s. Closing it needs a recursion/cycle
    guard in the matcher — the game's NEWTYPEs are recursively DECLed, so naive enforcement
    RecursionErrors during load.
- **Chapter 15 (lexical blocking / OBLISTs).** Differences:
  - Recursive trailers `B!-A!-OB` aren't parsed — the reader errors ("SEGMENT did not
    evaluate to a structure") instead of reading B in (A in OB) (§15.3).
  - An `OBLIST` prints as bare `#OBLIST` (no bucket contents) (§15.4) — abbreviated to avoid
    the huge/self-referential dump.

- **Chapter 16 (errors / frames / control).** Differences:
  - Standard `LISTEN`-loop niceties absent (pymdl runs batch): no `REP` SUBR/binding to
    `APPLY`, the `L-INS`/`L-OUTS` history `LIST`s aren't maintained, and `LAST-OUT` is never
    `SET` to the last value `EVAL`ed (§16.1).

- **Chapter 17 (macro-operations).** No gaps.

- **Chapter 18 (machine words / bits).** No gaps.

- **Chapter 19 (compiled programs).** Differences (most trace to "no compiler / RSUBRs /
  object files" at the top of this file):
  - No machine-code execution. An `RSUBR`/`RSUBR-ENTRY` built from a `#CODE`/`#PCODE` vector
    constructs and `CHTYPE`s, but applying it errors ("not applicable"). Where the game needs
    a compiled routine it is supplied as a Python substitute (version-co-located `py/`),
    i.e. implemented differently, not run as PDP-10 code (§19.1-19.4).
  - No code generation: `CODE`/`PCODE` are valid TYPE names and read as data, but aren't
    callable `SUBR`s that build code vectors (§19.4).
  - No RSUBR linking: `RSUBR-LINK` toggles/returns the flag faithfully, but no call is ever
    actually linked (no UUO handler / reference-vector indexing) (§19.3).
  - No pure code: `PCODE` mapping/unmapping and `FREEZE` are no-ops (nothing moves or is
    page-mapped), and `RGLOC` returns a `LOCD`, not the `LOCR` §19.4 specifies (§19.4).
  - No fixups: `KEEP-FIXUPS` and the BINARY/NBIN/FBIN fixup formats aren't implemented;
    RSUBR object files aren't loaded as machine code (§19.8-19.9).

- **Chapter 20 (coroutines).** No gaps.

- **Chapter 21 (interrupts).** No gaps.

- **Chapter 22 (storage management).** Differences:
  - No real garbage collector (pymdl relies on Python's): `GC` always returns `0` words
    reclaimed and ignores its `min` parameter; `BLOAT` returns the requested amount without
    expanding/collecting anything; `BLOAT-STAT` fills the 27-element `UVECTOR` with mostly
    stub values; `PURIFY` returns its last argument but nothing actually becomes pure/shared
    (§22.5-22.7, §22.9.2).
  - `SUBSTITUTE` is non-functional: it returns its *new* (first) argument instead of *old*,
    and changes no references — §22.9.1 says it returns *old* after redirecting all references
    from *old* to *new*.

- **Chapter 23 (MDL as a system process).** Differences (IPC is emulated over Unix-domain
  datagram sockets, so most of §23.4 works cross-process):
  - `SEND-WAIT` is capped (~5 s, then `#FALSE`) instead of hanging until the message is
    accepted (§23.4.1) — a deliberate deviation so a session can't hang forever.
  - `DEMSIG` always returns `#FALSE` — there is no ITS daemon-signalling mechanism (§23.4.5).

- **Chapter 24 (efficiency and tastefulness).** No gaps. (Advisory/style chapter — no new
  primitives.)

- **Appendix 1 (a look inside).** Differences:
  - The whole internal storage model documented here is implemented differently: pymdl uses
    Python objects, not 36-bit TYPE/value pairs, vector dope words, byte pointers, control-stack
    frames/binding blocks, the global stack, accumulators, or UUO call mediation. Internal
    only — observable consequences are covered by the chapter entries above.

- **Appendix 2 (predefined subroutines).** No new gaps. Coverage cross-check: of the 275
  catalogued F/SUBRs, pymdl implements 273; the two missing — `PCODE` (the pure-code-vector
  builder) and `REP` (the `LISTEN`-loop function) — are already tracked under Chapter 19 and
  Chapter 16 respectively. (`CODE` is a TYPE, not a catalogued SUBR.)

- **Appendix 3 (predefined types).** Differences (cross-check: all 62 catalogued TYPEs are
  `VALID-TYPE?`, and the S/E/A flags are faithful; `EVALTYPE`/`PRINTTYPE` no-ops are tracked
  under Chapter 6):
  - `TYPEPRIM TUPLE` is `VECTOR`, but the table makes `TUPLE` its own `PRIMTYPE`. Deliberate:
    a `TUPLE` shares `VECTOR` storage throughout pymdl (structure dispatch, `FREEZE`), so
    giving it a distinct primtype is invasive.

- **Appendix 4 (error messages).** Differences (all 152 catalogued error-naming ATOMs are
  interned in the `ERRORS` OBLIST — a 163-entry superset — so `NAME!-ERRORS` references
  resolve):
  - Most errors are signalled with an ad-hoc English message `STRING` rather than the
    canonical error-naming `ATOM` (e.g. `<+ "a" 1>` raises `"arithmetic on non-number"`, not
    `ARG-WRONG-TYPE`; `<SUICIDE <ME>>` raises `"SUICIDE: MAIN cannot die"`, not
    `ATTEMPT-TO-SUICIDE-TO-SELF`). So an `"ERROR"`-interrupt handler can't reliably dispatch
    on the documented error name.
  - `<CLOSE ,INCHAN>` is allowed (should be `ATTEMPT-TO-CLOSE-TTY-CHANNEL`). Left as-is:
    pymdl's TTY is host stdio (line-buffered), `_is_terminal_chan` is too coarse to single out
    the real INCHAN safely, and erroring risks a clean-shutdown path.

- **Appendix 5 (initial settings).** Differences (most initial settings match: `DECL-CHECK`
  T, `OVERFLOW` T, `RSUBR-LINK` T, `GC-MON`/`SPECIAL-CHECK` off, `SPECIAL-MODE` UNSPECIAL,
  `.OBLIST` = `(INITIAL ROOT)`, INCHAN/OUTCHAN bound, DEV/KEEP-FIXUPS/NM1/NM2/REDEFINE
  unassigned):
  - `SNM` isn't globally assigned; the initial MDL `SETG`s it to a working-directory `STRING`.
    (pymdl serves files via `interp._file_root` instead.)
  - `.THIS-PROCESS` (the *local*) is unbound — the initial MDL `SET`s it (as well as the
    global) to `<MAIN>` (§20.7.3). The global is bound and `ME` works regardless.
  - No initial `"CHAR"` handler (`<ON "CHAR" ,QUITTER 8 0 ,INCHAN>`) and `ACTIVATE-CHARS` is
    empty rather than `^G ^S ^O` — pymdl's batch/line-buffered TTY doesn't pre-arm the
    ^G/^S quit interrupt.
  - The `"IPC"` handler isn't pre-installed (`<ON "IPC" ,IPC-HANDLER 1>`); pymdl installs it
    on `<IPC-ON>` instead (ITS-only feature).

- **Appendix 6 (references).** No gaps. (Bibliography — nothing to implement.)

- **Appendix 7 (topic index).** No gaps. (Non-normative cross-reference; the name cross-check
  surfaced no missing primitive — the non-`GASSIGNED?` names are TYPE names, by-design
  unassigned variables, and concept words.)

- **Appendix 8 (name index).** No gaps. (Non-normative; the 353-name cross-check surfaced no
  new missing name — the unresolved entries are DECL keywords, by-design variables,
  PROCESS-state/marker/dummy-FRAME atoms, and file/OS concept words. The only real missing
  names, `REP` and `L-INS`/`L-OUTS`/`LAST-OUT`, are already tracked under Chapter 16.)

- **Appendix 9 (official distribution list).** No gaps. (1979 ONR mailing list — no technical
  content.)
