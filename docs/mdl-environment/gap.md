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
  - `<DEBUG>`'s one-step debugger (§3.5) evaluates its target but does not surface the
    interactive step *display* (no `=> object` trace, no per-step stops): MAIN-LOOP's per-step
    level accounting (FRAME-COUNT/CURLEV vs the DISMISS floor across the greenlet PROCESSes)
    keeps DSTATE off the IPRINTER branch. See [[project-debugr-resume]].
  - `RDFL` (§3.10.2): reloads compiled RSUBRs from `<SETG` — RSUBR / PDP-10 machine-level.
  - `UN-DFL` (§3.10.3): writes DFLed functions back — 18-bit packed file pointers via
    `GETBITS`/`BITS`.
  - `UNLINK` (§3.10.4, the `UNLINK` package): reference-VECTOR relinking.
  - `PURE?` (§3.10.4, the `UNLINK` package): purity predicate.
  - `UNPURIFY` (§3.10.4, the `UNLINK` package): pure-page unmapping.
- **Chapter 4 (the library system).** Differences:
  - Dynamic loading (§4.1.2) of an entry advertised by *more than one* PACKAGE picks the
    first rather than prompting the user to choose (no interactive console).
  - `PACKAGE-FIND` (§4.1.9): still the binary-library version, unused (`USE`, dynamic loading,
    `USE-DEFER`, and `USE-DATFILE` go through the catalog/datfile instead).
  - `ENTRY-FIND` (§4.1.9): binary-library version, unused (as `PACKAGE-FIND`).
  - `DEFER-FIND` (§4.1.9): binary-library version, unused (as `PACKAGE-FIND`).
  - The binary `.nlib` hash index (§4.1.6) isn't read — the text `.dat` datfile is used for the
    catalog instead; a function entry loaded from the datfile defers to a pymac for its body
    (the original compiled RSUBR can't run).
  - `LUP-ADD-PACK` (§4.1.10, PACKAGE "LUP"): binary-library writer — no analog for a
    source/datfile directory.
  - `LUP-DEL` (§4.1.10, PACKAGE "LUP"): binary-library writer, no analog.
  - `LIB-GC` (§4.1.10, PACKAGE "LUP"): binary-library writer, no analog.
  - Pure-mapping library (§4.2): FBIN/SAV/FIXUP memory-mapped RSUBR *machine code* and
    `DBMAIN` — PDP-10 code with relocation, no pymac analog.
- **Chapter 5 (the compiler).** Differences (no compiler / RSUBR code generation / object
  files — out of scope as machinery; the type info it optimizes with, DECL/NEWTYPE/SPECIAL,
  is enforced at runtime instead, and FLOAD is present).  These are deliberately **not
  interned on any oblist**: the game corpus uses the *absence* of the `COMPILE` atom in
  `<ROOT>` as its compile-vs-interpret flag (`<COND (<NOT <LOOKUP "COMPILE" <ROOT>>>
  …interpret-path…)>`, also `GROUP-GLUE` in INITIAL, §6), so interning a `COMPILE` SUBR
  would flip that gate and drive the corpus down its compile-only branches.  Instead the
  top-level drivers are recognized at eval's "unbound head" site (`env._COMPILER_DIRECTIVES`)
  and raise a clear "pymdl has no compiler" diagnostic when *applied*, without ever going
  where `LOOKUP` finds them.
  - `COMPILE` (§5.1.1, driver) — applying it raises the clear diagnostic.
  - `FILE-COMPILE` (§5.1.1, driver) — clear diagnostic.
  - `FCOMP` (§5.1.1, driver) — clear diagnostic.
  - `PCOMP` (§5.1.1, driver) — clear diagnostic.
  - `NPCOMP` (§5.1.1, driver) — clear diagnostic.
  - `COMBAT` (§5.2, plan-file front-end) — clear diagnostic.
  - `STATUS` (§5.1.1, driver): left to the generic unbound error, not the compiler
    diagnostic — the name is too generic to claim unambiguously.

  (`RSUBR`/`RSUBR-ENTRY` do exist as TYPEs for reading compiled-file structure; their
  PDP-10 code bodies aren't executed.)
- **Chapter 6 (making it run faster).** Differences (compiled-code performance / GC pressure;
  no analog — pymdl uses Python's memory management; the runtime `TEMPLATE` type is implemented
  and `PURIFY` is a correct no-op):
  - A `TEMPLATE`'s bit-packing widths (§6.6) carry no interpreter meaning, so a sized field
    like `(FIX 18)` isn't overflow-checked.
  - `GROUP-GLUE` (§6.1–6.2, GLUE / GLUE bits).
  - `PDUMP` (§6.3).
  - `FBIN` (§6.3).
  - `SUBRFY` (§6.4).
  - `GROUP-PURIFY` (§6.5, purification machinery).
  - the `"CLEAN"` package (§6.5, purification machinery).
  - `TEMPLATE-DUMP` (§6.6.2, TEMHAK).
  - `FILE-TEMPLATE` (§6.6.2, TEMHAK).
- **Chapter 7 (the assembler).** Differences (the PDP-10 MDL assembler turns MDL assembly
  FORMs into RSUBRs; pymdl never assembles to machine code, so the whole chapter is deferred —
  `RSUBR`/`RSUBR-ENTRY` exist only as readable TYPEs, their code bodies never executed):
  - `FILE-ASSEMBLE` (§7.1, driver) — like the ch5 drivers, applying it raises the clear
    "pymdl has no compiler/assembler" diagnostic (`env._COMPILER_DIRECTIVES`).
  - `ASSEMBLE` (§7.1, driver) — clear diagnostic.
  - `ASSEM` (§7.1, driver) — clear diagnostic.
  - Source model + pseudo-ops (§7.1.3–7.1.9): FORMs→instructions, `OPCODE`/`ADDRESS`, the
    assembly OBLIST path, `TITLE`/`END`/`BYTE`/`SQUOZE`/`MQUOTE`/… and the GLUEable-RSUBR
    code layout.
  - `RFREEZE` (§7.2, DDT "RDB").
  - `RBREAK` (§7.2, DDT "RDB").
  - `ADR` (§7.2, DDT "RDB").
  - `RUNBREAK` (§7.2, DDT "RDB").
  - `UNASSEMBLE` (§7.3, unassembler "UNASSM").
- **Chapter 8 (informational aids).** Differences:
  - `MUDCHK` (§8.1, MUDCOM): source diff / syntax checker — a PDP-10 assembly program with no
    high-level MDL source (the archive's `mudcom.utt045` is an unrelated list-utility library),
    so out of scope.
  - `MUDLST` (§8.1, MUDCOM): as `MUDCHK`.
  - `MUDFND` (§8.1, MUDCOM): as `MUDCHK`.
  - MAT (§8.2): XGP output (`/X`, `/F` fonts) targets the physical Xerox Graphics Printer, so
    listings are lineprinter-form only.
  - MUDINQ (§8.3): the standalone `STATUS`/`WHOM` command aliases.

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
- **Chapter 5 (simple functions).** No gaps.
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
  - `LEGAL?` always returns `T` for a `TUPLE` returned from its generating Function
    (§9.2.1): pymdl keeps the TUPLE alive (Python GC), so it never goes "illegal". (An
    `ACTIVATION` and a `LOCD` to an LVAL *do* go illegal — their owning frame is marked dead
    on return.)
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
- **Chapter 12 (locatives).** No gaps.
- **Chapter 13 (association / properties).** No gaps.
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
  - Recursive trailers `B!-A!-OB` (B in the OBLIST named by the ATOM A in OB, §15.3) aren't
    read. The reader change is small, but the only occurrences are library-internal
    (`npck.mud`'s `<BLOCK (<MOBLIST IPKG!-PKG!-PACKAGE 23> …)>`, `nlupcr`'s
    `OPCODE!-OP!-PACKAGE`); parsing them activates that BLOCK, which rebinds `.OBLIST` and
    relocates npck's definitions into its real package OBLISTs — conflicting with pymdl's
    reimplemented package system (`pkgsys.py`), which relies on those forms being skipped. So
    it's entangled with the package-system reimplementation, not a standalone reader fix; no
    game/user code uses recursive trailers.

- **Chapter 16 (errors / frames / control).** No gaps.

- **Chapter 17 (macro-operations).** No gaps.

- **Chapter 18 (machine words / bits).** No gaps.

- **Chapter 19 (compiled programs).** The RSUBR TYPE family and its constructors are present
  as data-level analogs — `RSUBR`/`RSUBR-ENTRY`/`ENTRY-LOC`, the `CODE`/`PCODE` types + the
  `PCODE` builder, `TYPE-C`/`TYPE-W`/`PRIMTYPE-C`, `RGLOC`, `RSUBR-LINK`,
  `QUICK-RSUBR`/`QUICK-ENTRY` — so structures construct, `CHTYPE`, and round-trip. The genuine
  gaps all trace to "no PDP-10 machine code":
  - No machine-code execution: applying an RSUBR whose code slot is a `#CODE`/`#PCODE`
    *machine-code* vector errors. The game's compiled routines are instead supplied as
    applicable host substitutes in the code slot (version-co-located `py/`), which *do* apply —
    implemented differently, not run as PDP-10 code (§19.1-19.4).
  - No RSUBR linking: `RSUBR-LINK` toggles/returns the flag, but no call is actually linked (no
    UUO handler / reference-vector indexing) (§19.3).
  - No pure code: `FREEZE` and `PCODE` mapping/unmapping are no-ops (nothing moves or is
    page-mapped), and `RGLOC` returns a `LOCD`, not the `LOCR` §19.4 specifies (§19.4).
  - No fixups / object files: `KEEP-FIXUPS` and the BINARY/NBIN/FBIN fixup formats aren't
    implemented, so RSUBR object files aren't loaded as machine code (§19.8-19.9).
  - `TYPE-C`/`TYPE-W` print in the generic `#TYPE value` form, not the round-trippable
    `%<TYPE-C type primtype>` (§19.5). (`PCODE` does print its `%<PCODE …>` form.)

- **Chapter 20 (coroutines).** No gaps.

- **Chapter 21 (interrupts).** No gaps.

- **Chapter 22 (storage management).** No real garbage collector (pymdl relies on
  Python's), so the storage SUBRs are stubs. One bullet per SUBR:
  - `GC` always returns `0` words reclaimed and ignores its `min`/type arguments -- no
    collection happens (§22.5).
  - `BLOAT` returns the requested amount without expanding or collecting anything (§22.6).
  - `BLOAT-STAT` fills the 27-element `UVECTOR` with mostly stub values (§22.6).
  - `PURIFY` returns its last argument but nothing actually becomes pure/shared (§22.7).
  - `SUBSTITUTE` returns *old* faithfully but the documented side effect is **not
    implemented** (§22.9.1): real MDL runs a miniature GC that repoints *every* pointer
    referencing *old* to *new*, leaving *old* garbage; pymdl does no such redirect. This
    is a genuine deviation for pointer types (the atom-fixup and RSUBR-unlink uses). It
    happens not to bite the corpus: the two uses (npck atom-relocation, Zork's
    `<SUBSTITUTE 2 1>`) both discard the result and don't rely on the redirect, and Zork's
    case is over FIXes (PRIMTYPE WORD immediates), which have no pointers to repoint, so
    the redirect is a no-op there on real MDL too.

- **Chapter 23 (MDL as a system process).** One difference:
  - No built-in ITS daemons: `<DEMSIG name>` returns `#FALSE` for the daemons ITS ships
    (`COMSYS`/etc.); a host supplies its own via `interp.daemons` (§23.4.5).

- **Chapter 24 (efficiency and tastefulness).** No gaps. (Advisory/style chapter — no new
  primitives.)

- **Appendix 1 (a look inside).** PDP-10 internal storage model only; pymdl uses Python
  objects. No observable difference beyond the chapter entries above.

- **Appendix 2 (predefined subroutines).** No gaps.

- **Appendix 3 (predefined types).** No gaps.

- **Appendix 4 (error messages).** One difference:
  - Internal (interpreter-raised) errors are Python exceptions carrying an ad-hoc English
    message `STRING`, not the canonical error-naming `ATOM`, and they don't fire the `"ERROR"`
    interrupt — so an `<ON "ERROR">` handler can neither catch them nor dispatch on the
    documented name (e.g. `<+ "a" 1>` → `"arithmetic on non-number"`, not `ARG-WRONG-TYPE`).
    Routing them faithfully is invasive: ~108 raise sites use English messages, and the active
    library handler `L-HANDLER` (dynamic loading) would then intercept them, conflicting with
    pymdl's Python `_dyn_load`. Explicit `<ERROR canonical-atom …>` dispatches correctly, and
    the 152 canonical names are interned in `ERRORS`.

- **Appendix 5 (initial settings).** No gaps.

- **Appendix 6 (references).** No gaps. (Bibliography — nothing to implement.)

- **Appendix 7 (topic index).** No gaps.

- **Appendix 8 (name index).** No gaps.

- **Appendix 9 (official distribution list).** No gaps. (1979 ONR mailing list — no technical
  content.)
