# Gaps — not done, unable to do, or significantly different

Structural limits behind most entries:

- Machine-code RSUBRs execute on the in-process PDP-10: the census's
  interpreter-service core (CILVAL through SPECBIND), MCALL into pymdl's
  own SUBRs, reference-vector calls, purified RSUBRs (a %<PCODE sav-file
  offset> slot is resolved out of the era SAV database and entered at its
  offset), and era-layout rendering of strings, uvectors, lists, forms,
  vectors, and atoms.  Not yet: most of the JSYS/.CALL
  OS layer (only ITS .CALL RQDATE is bridged, for the compiler's record
  file), the ACALL UUO, and channel/oblist/template internals
  walked inline.  The call frame is modelled on both stacks: the callee
  builds the TP-side frame (CASE does MOVE FRM,TP, FRM being AC 14 octal),
  execute_rsubr builds the interpreter's 7-word TP frame from uuoh.mcr147,
  and RCALL is RMCALL verbatim -- its PUSHJ P,@0 is the second P word that
  puts SEGMNT's AOS (P)-2 on the caller's argument count.  Nothing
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
    fbin RSUBRs (compiling MERGE-STATE now declines at `BAD ARGUMENT TO
    SINACS`), a configuration the era never ran -- its compiler was all-fbin.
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
  - `MUDSAV;SQUOZE TAB55` is the release's 559-symbol export, not the full DDT
    table the era had in core, so `SQUOTA`/`ATOSQ` cannot name a SUBR absent
    from it and a fixup through that symbol fails.  Of the 261 SUBR/FSUBRs whose
    PNAME is squozable at all, 179 are in the export and 82 are not (BLOCK,
    DEFINE, ERROR, READSTRING, ...); assembling a call to one of those 82 fails
    where the era's in-core table would have answered.  No fuller table
    survives in the corpus -- squoze.tab, .tab104, mdl105.squoze and
    mdl106.squoze all decode to 475-493 entries, and tab55 answers more of
    these lookups than the 105/106 ones.  A SAV image *does* carry SUBR
    addresses (38 in newmud.save; 25 of the 28 overlapping ones agree with
    the export, and 10 names it lacks, BLOCK among them), but VECTOR,
    UVECTOR and REP disagree -- so the two cannot be assumed to describe one
    build, and merging them would risk silently wrong addresses instead of
    clean failures.  Explaining those three would unblock it.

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
    witnessed rows -- but ELEMENT ACCESS through a dead TUPLE remains
    permissive (Python keeps the storage alive; the era would read reused
    stack words).  2026-08-12 oracle report.
- **Floats (printing edge).**
  - `<CHTYPE 1 FLOAT>` prints as a denormal double, not the era's
    `#FLOAT *octal*` punt -- blocked on floats-are-doubles (the recorded
    deliberate divergence, 2026-08-11 report); revisit together.  The 2026-08-12 printer
    report generalizes both: the era prints `*oooooooooooo*` whenever the
    natural form would not READ back (the most negative FIX too).  ONE rule
    to implement if the 36-bit substrate is ever built.
- **Chapter 9 (TUPLE construction, §9.2.1).**
  - `<TUPLE 1 2 3>` outside an `"AUX"` initialiser builds a TUPLE where MDL
    55 refuses `NOT-IN-AUX-LIST` (eval.mcr111:1294).  Deliberate: pymdl has
    no "evaluating an AUX initialiser" state to test, and the check is more
    machinery than it is worth.  2026-08-12 oracle report.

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
