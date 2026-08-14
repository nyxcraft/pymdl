# Gaps — not done, unable to do, or significantly different

Structural limits behind most entries:

- Machine-code RSUBRs execute on the in-process PDP-10: the census's
  interpreter-service core (CILVAL through SPECBIND), MCALL into pymdl's
  own SUBRs, reference-vector calls, purified RSUBRs (a %<PCODE sav-file
  offset> slot is resolved out of the era SAV database and entered at its
  offset), the MCALL and ACALL UUOs (ACALL's run-time count from the
  register, witnessed by the compiled MDLLIB CASE test), and era-layout
  rendering of strings, uvectors, lists, forms, vectors, and atoms.  Not
  yet: most of the JSYS/.CALL OS layer (only ITS .CALL RQDATE is bridged,
  for the compiler's record file), and channel/oblist/template internals
  walked inline.  The call frame is modelled on both stacks: the callee
  builds the TP-side frame (CASE does MOVE FRM,TP, FRM being AC 14 octal),
  execute_rsubr builds the interpreter's 7-word TP frame from uuoh.mcr147,
  and RCALL is RMCALL verbatim -- its PUSHJ P,@0 is the second P word that
  puts SEGMNT's AOS (P)-2 on the caller's argument count.  The SP
  register/stack is not modelled: shallow-bind cells serve bindings, and
  frame SPSAV slots take deterministic zeros where the era saved SP (a
  compiled flow comparing CAME SP,SPSAV(TB) has no witness in any gated
  path; BFRAME's comment records the choice).  The marshal heap is a
  session-lifetime bump allocator over [_DATA_BASE, _GCTOP) with NO
  collector -- the era answer to a full heap was AGC -- so an unusually
  large single compile (CACS's MERGE-STATE is the witness) stops at
  FRETOP where the era would have collected and continued.  Nothing
  is page-mapped.  Python remains THIS machine's compiled code -- pymac
  package bodies are peers of era assembly, not deviations.
- pymdl's OWN `COMPILE` does not generate code (it wraps FUNCTIONs into
  RSUBRs that run interpreted).  The era §5.3 compiler is a different
  matter: it loads and runs here and its output executes -- see
  `tools/era_compiler.py`.

---

## The MDL Programming Environment (Lebling) — `docs/mdl-environment/`

- **Chapters 0–4.** No gaps.
- **Chapter 5 (compiler).**
  - CACS's `RET-TMP-AC` reads its unsupplied OPTIONAL `D` unconditionally,
    which errors under ch9.1 interpreter semantics -- in the era too.  The era
    ran CACS **compiled** (`'<PCODE "3CACS">`), where the prologue synthesizes
    the UNBOUND marker for the missing slot.  pymdl now RUNS that compiled CACS:
    the fbin loads against the staged 9006255 SAV, RSUBR-ENTRYs enter at their
    ENTRY-LOC with M at the parent's base and R at the parent's vector, and the
    one-argument RET-TMP-AC call returns its AC as era machine code.  What
    remains is a mixed-mode wrinkle: an interpreted SYMANA analyzing calls to
    fbin RSUBRs (compiling MERGE-STATE declines at `BAD ARGUMENT TO
    SINACS`), a configuration the era never ran -- its compiler was all-fbin.
    Re-verified 2026-08-13 under the raw all-fbin session (the era's own
    configuration, now at 14/14 on the sample bar): the SINACS decline does
    NOT occur there -- compiling MERGE-STATE proceeds through analysis and
    stops only at the bridge's marshal-heap ceiling (FRETOP), a resource
    limit on that unusually large compile, not a semantic gap.
  - pymdl's native `COMPILE`/`FILE-COMPILE` generate no code: they wrap
    FUNCTIONs into RSUBRs that run interpreted.  (The era compiler itself
    loads and runs under pymdl, all three major passes, emitting PDP-10 code
    that the emulator executes -- `tools/era_compiler.py`.  It is era MDL,
    not a pymdl reimplementation, so it closes nothing here.)
  - `PCOMP`/`NPCOMP` collapse into the one compiler.
  - `COMBAT` (§5.2) not implemented.
- **Chapters 6, 8.** No gaps.
- **Chapter 7 (assembler).**
  - RDB (§7.2) needs ITS DDT over a live core image — not implemented.
  - `MUDSAV;SQUOZE TAB55` and the SUBR pnames: RESOLVED as understanding,
    with no merge needed (2026-08-13).  The earlier note recorded that of
    261 squozable SUBR pnames only 179 are in the export, and that
    newmud.save's SUBR-valued atoms disagreed with the export on VECTOR,
    UVECTOR and REP -- blocking any merge.  The three are now explained:
    the save's addresses are tab55's own EVECTO, EUVECT and REPER, because
    an MFUNCTION's DDT label is not always its PNAME
    (`IMFUNCTION EVECTOR,SUBR,[VECTOR]`, `IMFUNCTION REPER,SUBR,REP`,
    `IMFUNCTION REP,FSUBR,[REPEAT]` -- and REPEAT's entry is indeed
    tab55's `REP`).  Re-extracting the save with the image reader: 46
    SUBR/FSUBR atoms, 31 agreeing under their own name, the 3 under
    aliases, and every "missing" pname landing on a real exported label
    (`*`=TIMES, BLOCK=BLK, DEFINE=DFNE, ERROR=ERROR%,
    RSUBR-ENTRY=MENTRY, FLOAD@=FLOAD); only BYTE-SIZE/LSH/ROT/XJNAME/
    XUNAME (one unexported 702xxx module) have no label anywhere.  The
    two sources describe ONE build, cross-validated.
    The load-bearing conclusion: pname-keyed lookups failing is ERA
    behavior, not a pymdl gap -- those pnames never were DDT symbols, era
    source references the labels (which tab55 carries), and adding
    pname->address entries would BREAK the assembler's fallthrough (LSH
    the missing "SUBR name" is also LSH the opcode GVAL: a table answer
    would shadow it).  What tab55 genuinely lacks vs the era's in-core
    DDT is LOCAL labels (APLDIS-class interior addresses) -- a narrow,
    known limitation, and the fixup records never reference those.

---

## The MDL Programming Language (the first manual)

- **Chapters 0–10, 12–18, 20, 21, 23, 24; appendixes 1–9.** No gaps.
- **Chapter 11 (input/output).**
  - `SAVE` writes a pymdl-native snapshot, not a 36-bit address-space image;
    a save made mid-program restores to top level instead of resuming inside
    its `SAVE` call (no saved control stack).  An era SAVE image cannot be
    `RESTORE`d (the interpreter high segment isn't in the file).
- **Chapter 19 (compiled programs).**
  - Era binaries needing the JSYS/.CALL OS layer or inline
    channel/oblist internals don't run (see the preamble).
- **Chapter 22 (storage management).**
  - Storage quantities are Python heap objects, not PDP-10 words;
    `BLOAT-STAT` slots for spaces that don't exist here read 0; "used since
    start" is a high-water mark, not cumulative.
  - No mark-sweep collector: `GC-MON` never prints `MSGIN`/`MSGOUT`
    (§22.5–22.8).
- **Chapter 9 (TUPLEs, §9.2.1).**
  - A dead TUPLE (its frame returned) answers `LEGAL?` `#FALSE` and
    refuses PRIN1 with `ILLEGAL-ARGUMENT-BLOCK`, matching the oracle's
    witnessed rows.  ELEMENT ACCESS through a dead TUPLE is permissive
    (the original values) where the era read whatever REUSED stack words
    happened to be there -- garbage, not an error.  Since the era result
    is undefined, any answer is a valid instance of it; recorded as a
    difference INSIDE era-undefined behavior, not a gap with a faithful
    implementation to write.  2026-08-12 oracle report.
- **Floats (printing edge).**
  - `<CHTYPE 1 FLOAT>` prints as a denormal double, not the era's
    `#FLOAT *octal*` punt -- blocked on floats-are-doubles (the recorded
    deliberate divergence, 2026-08-11 report); revisit together.  The 2026-08-12 printer
    report generalizes both: the era prints `*oooooooooooo*` whenever the
    natural form would not READ back (the most negative FIX too).  ONE rule
    to implement if the 36-bit substrate is ever built.
- **Chapter 9 (TUPLE construction, §9.2.1).**  CLOSED 2026-08-13: TUPLE and
  ITUPLE are now the era's dummy SUBRs (both error `NOT-IN-AUX-LIST`,
  eval.mcr111:1294's "DUMMY TUPLE AND ITUPLE"), and the binder builds the
  tuple when the call is the WHOLE OPTIONAL/AUX (or PROG-binding)
  initialiser -- manual 9.2.2's scoping exactly, including the invalid
  `<REST <TUPLE ...>>` nesting and the valid `<TUPLE !.A 1 2 3>` splice.
  No "state" was needed: the era's own shape is a syntactic intercept in
  the binder plus an unconditional dummy, and that is what pymdl does.

## PPRINT's `,FUNF` (era bug, deliberate 1-char deviation kept)

Every surviving era PPRINT (mudbug pprint.36 = 7005458/9006255,
5609/mdllib/pprint.mud.7, 9000697/mdllib/pprint.mud.2) has, at the FSUBR
test:

    <OR <AND <GASSIGNED? .FUNF> <TYPE? ,FUNF FSUBR>> ...

`,FUNF` GVALs the literal atom FUNF -- unassigned -- where the guard just
checked `<GASSIGNED? .FUNF>` (the atom IN the local).  Era MUDDLE would
have errored the same way had the branch run; it evidently rarely did.
Our frame-walking tests (FRAMES/FRMSP over SUBR frames) hit it every
time, so pymdl's administered copies keep the one-character fix
`,.FUNF`.  The 2026-08 library audit briefly restored the era text and
test_mudbug failed exactly as era would have -- restoring the deviation
is deliberate, and this note is its documentation (mdllib is ours to
administer; see also mend.mud's REOPEN stand-in, whose pristine source
is now kept as mend.mud.orig).
