# Gaps — deferred / out-of-scope items to revisit

A running record of things the MDL-manual audits have deliberately **not** implemented,
so they can be reconsidered later. Each entry says *what*, *where it's documented*, *why
it was deferred*, and *what revisiting it would take*. "Out of scope" here means "not
needed to run 1977 Zork and not cheaply faithful in pymdl's model" — not "never".

Most deferrals trace to a few structural facts about pymdl:

- **No compiler / runnable RSUBRs.** pymdl interprets MDL source directly; there is no code
  generator and machine-code RSUBRs never execute.  (NBIN object files and `.nlib` library
  databases now *read* as data — see ch19/ch4 — but nothing loaded that way runs.)
- **No on-disk binary library for loading.** Packages load from vendored source via the text
  catalog; the LIBMUD binary database serves queries (ch4) but not `USE`.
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
- **Chapter 3 (program writing / debugging aids).** No gaps. (CRITIC runs under
  `<DECL-CHECK <>>` — its authentic source's `FATHER-LIST` `#DECL` predates its own `FATHER`
  `NEWTYPE`, so it never ran under checking on real MDL either.)
- **Chapter 4 (the library system).** Differences:
  - The working library is a plain-text catalog of package→source-file pointers (what the
    pymac "LUP" writes and `USE`/dynamic loading/the §4.1.9 finds read by default), and a
    function entry loaded from the datfile defers to a pymac for its body (the original
    compiled RSUBR can't run).  The era formats are fully read AND written: the authentic
    LIB package (`libmud/nlib.17`, `load_tool("NLIB")`) answers the finds against real
    `.nlib` databases in itstar's evacuated format (`its36.py`; fixture: the 1976 MIT-DM
    LIBMUD, 302 packages); `DATFILE-LOAD` runs npck's `LOAD-DATFILE` mechanics against the
    matching `.dat`; and the authentic LUP (`libmud/nlup.70`, all interpreted MDL, as
    `load_tool("NLUP")` with builtin NLUPCRF stand-ins — ZERO/STR-BLT/MYIOT/TDSKDATE)
    creates, adds to, deletes from, and commits era libraries through the full
    lock/version-copy dance — including against the real 1976 LIBMUD itself (a 303rd
    package spliced into the era hash chains and datfile, a real package deleted, its
    datfile record left orphaned for GC, era behavior) — with `CRDATE`/`TDSKDATE` speaking
    ITS disk-date words (host mtime/clock underneath) so the datfile freshness gate and
    `PDSKDATE` printing work, and `LIB-GC`/`LIB-STAT` run against the real 1976 LIBMUD
    (full copy-path GC preserves all 302 packages / 2491 entries and the datfile; the STAT
    report reads back through `DB-HASH-MAP`/`HASH-HACK`).  And `USE` loads through era
    databases: a STRING element of `L-SEARCH-PATH` names a binary library (§4.1.1), and
    packages then resolve via the authentic LIB reader — the recorded source file when it
    exists under the file root, the datfile record otherwise (preferred under
    `<SETG L-USE-DATFILE T>`, npck's USE-DATFILE), with the session personality untouched.
    The default (empty `L-SEARCH-PATH`) remains the text catalog.  Remaining: the
    ch4.1.2 dynamic-loading entry→package map still comes from source scanning, not
    library `DEFER-FIND`s (though npck's own `L-HANDLER` now fires on the era
    unbound-variable shapes — appendix 4 — and consults `ENTRY-FIND` over the path).
  - Pure-mapping library (§4.2): FBIN files FLOAD as data, SAV pure-code blocks are
    readable (`SAV-BLOCK`, ch19), and DBMAIN's own function library (mdllib/newlf.mud,
    pure MDL, `load_tool("NEWLF")`) runs the §4.2.2 user functions — STATUS, CLISTF,
    LISTF, FLIST, FIND-FILE, SPEC-FIND, GET-FILE, DELETE — against real
    `MUDSAV;SAV FILE`/`FIXUP FILE` databases over plain era binary channels (both
    database and FIXUP-record formats validated against the era's own recovery copies
    and squoze.tab55 symbol table).  Remaining: nothing is page-mapped or relocated
    (fixups are read, never applied — ch19), `<USE "DBMAIN">` stays the pymac front
    over the pymac library (its FIXUP base empty, free-storage zero, 'file' locations
    paths), and of the §4.2.1 maintainer demon (which survives only as MIDAS assembly,
    mudsys/ndem.46) only the ADD cycle runs — `pymdl/ndem.py`, reimplemented from that
    source: planning (first-fit from the free map, else extend), update (content blocks +
    sorted hashed-directory insert), ADDED FILES, the MUDRST recovery copy, and the
    era-format SCRIPT log; it completed the 1981 freeze's pending `4EDIT` add.  The
    delete and salvage passes and directory-overflow rehashing aren't implemented.
- **Chapter 5 (the compiler).** Differences (the type information it optimizes with —
  DECL/NEWTYPE/SPECIAL — is enforced at runtime instead):
  - No code generation: `<USE "COMPILE">` loads the §5.1.1 interface — `COMPILE`/
    `COMPILE-GROUP` wrap FUNCTIONs into RSUBRs whose code slots hold the applicable
    (interpreted) substitutes, ch19's compiled form; `FILE-COMPILE` writes the
    call-graph-ordered output file (failures left unchanged) with a RECORD file; `FCOMP`
    drives it; `STATUS` reports progress — but the result runs at interpreted speed and
    the §5.3 compiler passes don't exist.  Until USEd the drivers stay un-interned
    (applying one raises the no-compiler diagnostic), and the corpus's
    `<LOOKUP "COMPILE" <ROOT>>` interpret-vs-compile gate stays `#FALSE` either way —
    the package's ENTRYs live on its own OBLIST, as with a separately-loaded compiler MDL.
  - `PCOMP`/`NPCOMP` (the installed-vs-newer compiler *programs*): a single compiler here,
    both collapse into `FILE-COMPILE`/`FCOMP`.
  - `COMBAT` (§5.2, the interactive plan-file front-end and batch queue): not implemented;
    plan specifications go to `FCOMP` directly.
- **Chapter 6 (making it run faster).** Differences (compiled-code performance; pymdl's
  compiled form runs at interpreted speed — ch5 — and Python manages memory):
  - `GROUP-GLUE` (§6.1–6.2): the MCALL→PUSHJ code-vector concatenation and GLUE bits are
    PDP-10 machine linkage.
  - `PDUMP` / FBIN (§6.3): the binary SAV/FIXUP pure-code formats aren't written.
  - `SUBRFY` (§6.4): PUSHJ entries into machine code.
  - `TEMPLATE-DUMP` / `FILE-TEMPLATE` (§6.6.2, TEMHAK): assembler tables for compiled
    TEMPLATE access.
- **Chapter 7 (the assembler).** Differences (pymdl never assembles to or executes PDP-10
  machine code; an RSUBR's data-level `#CODE` words are readable structure — and now
  disassemblable, §7.3):
  - The assembler proper (§7.1): `FILE-ASSEMBLE`/`ASSEMBLE`/`ASSEM` and the source model +
    pseudo-ops (FORMs→instructions, `OPCODE`/`ADDRESS`, `TITLE`/`END`/`BYTE`/… and the
    GLUEable-RSUBR layout) generate machine code; applying a driver raises the clear
    no-assembler diagnostic.
  - RDB (§7.2): `RFREEZE`/`RBREAK`/`ADR`/`RUNBREAK` pass symbols and breakpoints to ITS DDT
    over a live core image — no DDT or core addresses exist (EDIT's interpreted-level
    breakpoints, ch3.2.2.8, cover the debugging role).
- **Chapter 8 (informational aids).** No gaps. (MAT's `/X`/`/F` accept and notice — there is
  no XGP device — and produce the lineprinter-form listing.)

---

## The MDL Programming Language (the first manual)

This manual describes **the interpreter itself** (which pymdl is), so chapters are mostly
already implemented; the audit is verify-and-find-residual-gaps. Only gaps are listed.

- **Chapter 0 (front matter) / `index.md` (title, transcriber's notes, copyright).** No gaps.
  (No technical content.)
- **Chapter 1 (basic introduction).** No gaps.
- **Chapter 2 (read/eval/print).** No gaps.
- **Chapter 3 (built-in functions / arithmetic).** No gaps.
- **Chapter 4 (values of atoms).** No gaps.
- **Chapter 5 (simple functions).** No gaps.
- **Chapter 6 (data types).** No gaps.
- **Chapter 7 (structured objects).** Differences:
  - Circular structures raise an error rather than looping forever as real MDL does (§7.8).
- **Chapter 8 (truth).** No gaps.
- **Chapter 9 (functions / argument lists).** No gaps.
- **Chapter 10 (looping).** No gaps.
- **Chapter 11 (input/output).** Differences, all environment-class (pymdl has no
  PDP-10/ITS host):
  - `SAVE`/`RESTORE` round-trip interpreter state via a host mechanism (a pymdl-native
    snapshot) rather than a 36-bit address-space image.  The §11.6 control flow is now
    era-shaped: `SAVE` returns `"SAVED"` (release number stamped and checked), `RESTORE`
    **never returns** — the discarded world's program unwinds entirely and the top-level
    driver completes the transfer with `"RESTORED"`, the saved `SAVE` returning again;
    a missing SAVE file is the one way `RESTORE` comes back (an error).  Residual: a save
    made *mid-program* restores to the world's top level rather than resuming inside its
    `SAVE` call — the manual's mid-program resumption needs the saved control stack, which
    the snapshot doesn't carry.  (1977 Zork is unaffected either way: it rolls its own
    game-save format, `SAVE-GAME`/`RESTORE-GAME` over `PRINTB`.)  Era SAVE *images* are
    readable, though (`pymdl/mdlsave.py`, format from mudsys/save.mcr159): the object
    world of a real image walks out -- oblists, atoms, the live TYPVEC with its NEWTYPEs,
    value slots, and full structure rendering -- but pymdl cannot RESTORE one (the
    interpreter high segment isn't in the file).
  - `OPEN`ing a `"NET"` channel addresses by TCP `host:port` (the Tenex `"NET:host:port"`
    form), not ARPAnet NCP host/socket numbers; the classic all-`FIX` `<OPEN mode local
    "NET" foreign>` can only express "listen" (foreign `-1`), as NCP host numbering is gone
    (§11.10).
  - Binary channels on era-format files are 36-bit-word-true (§11.4, §11.7.5): a file whose
    name marks it as itstar-evacuated (`.nbin`/`.nlib`/`.dat`/`.file`/`SAVnn`/`FIXnn`)
    reads and writes whole words — `READB`/`PRINTB` elements are signed FIXes of the real
    words, `ACCESS` counts words on a binary mode (characters on a text mode), and
    `FILE-LENGTH` answers in words (binary) or era characters (text).  Plain host files
    remain byte streams: their `PRINTB`/`READB` elements are single bytes (masked to 8
    bits) and lengths are exact host sizes, not rounded to the ITS 5-chars-per-word
    multiple — `DFL`'s `COPY-TO-CHR` relies on the exact count.
  - At a real terminal, MDL's character mode is genuine: the whole session (the
    listener AND programs run from files) holds the tty in cbreak, so `TYI` delivers each
    character as typed (§11.8.3), console line reads go through MDL's own editing
    (manual 1.2 — rubout deletes with display-style erase and echoes CRLF on an empty
    buffer, `^@` kills, `^D` retypes, `^L` clears and retypes, a typed CR enters CR+LF per
    the Teco rule, ESC echoes `$` and activates the listener), echo routes through the
    `ECHOPAIR`ing, `TTYECHO` state lives on the CHANNEL (outside a session it toggles
    the real terminal ECHO bit), and `^G` at the prompt acts as an error (the CONTROL-G
    banner, manual 1.2).  Remaining: piped/redirected stdin stays line-buffered (no
    terminal to put in character mode), and rubout re-echoes era *display*-style only
    (never the printing-terminal deleted-character echo).
- **Chapter 12 (locatives).** No gaps.
- **Chapter 13 (association / properties).** No gaps.
- **Chapter 14 (data-type declarations).** No gaps.
- **Chapter 15 (lexical blocking / OBLISTs).** Differences:
  - Recursive trailers `B!-A!-OB` (B in the OBLIST named by the ATOM A in OB, §15.3) aren't
    read. Not a standalone reader fix: atom oblist-tags are flat strings, and the only
    parse-position occurrences are library-internal (`npck.mud`'s `<BLOCK (<MOBLIST
    IPKG!-PKG!-PACKAGE 23> …)>`, `nlupcr`'s `OPCODE!-OP!-PACKAGE`) — the authentic npck
    source is loaded with those forms skipped by the resilient loader, its internals
    landing on the default oblists; parsing the trailers would activate that BLOCK and
    relocate npck's definitions, which everything downstream would have to follow. The
    one game occurrence (`act1.mud`'s `"<FLUSH-ME!-INITIAL!- >"` in ILO, the anti-tamper
    hook) is inside a STRING — reader-inert.
  - OBLIST bucket shape follows the version personality, era-faithfully both ways
    (mudsys/atomhk, both lineages; `docs/reports/2026-08-04-oblist-hash-*`): under
    `,MUDDLE < 100`, `MOBLIST` builds the §15.2 UVECTOR of n hash buckets (default 13,
    bucket = the atomhk XOR hash of the pname — validated bucket-for-bucket against the
    real oblists in the 1977 MADADV save images and release 55's newmud.save); under the
    Tops-20 lineage (the boot default, 105) the count is IGNORED — every oblist is ONE
    bucket, per atomhk.mid.150 itself.  Both cons new atoms onto the bucket head, so
    chains enumerate in reverse interning order (`MAPF` yields the bucket LISTs;
    `LENGTH`/`NTH` of an OBLIST see the bucket vector).  Residual: the boot-created
    ROOT/INITIAL stay single buckets even under the ITS personality (era ROOT was 151,
    INITIAL 19 — single-bucket is only Tops-20-correct, the boot default), and LOOKUP is
    dict-based rather than walking chains (same answers, different micro-cost).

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
  - No RSUBR linking: `RSUBR-LINK` toggles/returns the flag, but calls stay permanently
    late-bound (unlinked mode) — no UUO handler / reference-vector indexing, so linked-mode's
    "redefinitions not seen" behavior can't occur (§19.3).
  - No pure code: nothing is ever page-mapped or relocated, so `PCODE` mapping/unmapping has
    no referent (`FREEZE` does its observable part: a fresh non-`==?` copy, retyped to the
    PRIMTYPE) (§19.4).
  - Object files load as *data*, not runnable code: NBIN files READ (§19.8 — the control-C
    binary portion assembles the `#CODE` words, the textual `[0 name decl refs…]` tail, and
    the §19.9 fixup block into a real `RSUBR`, fixups kept under `KEEP-FIXUPS` via the
    (rsubr `RSUBR`) association), and the FBIN triad READS too: `.fbin` is ASCII and simply
    FLOADs (RSUBRs with `%<PCODE name offset>` code slots), while `SAV-BLOCK` pulls the
    named pure-code block from an era SAV file (directory layout per DBMAIN's own
    newlf.mud; the block is the GROUP-GLUEd package code) for the §19.6
    CHTYPE/PUT/RSUBR grafting idiom and UNASSM.  Fixups are never *applied* (no interpreter
    core to relocate against — a fixup record is [squoze-symbol, release-address,,offset,
    offsets…, 0] naming interpreter internals like GLOTOP/CIVEC), and applying any loaded
    RSUBR still needs a PDP-10.

- **Chapter 20 (coroutines).** No gaps.

- **Chapter 21 (interrupts).** No gaps.

- **Chapter 22 (storage management).** Differences (the storage SUBRs act on the live
  Python storage manager):
  - Storage quantities (`GC`'s reclaimed count, `BLOAT`/`BLOAT-STAT` figures) are in Python
    heap objects/blocks, not PDP-10 words; `BLOAT-STAT` slots for spaces that don't exist
    here (immovable storage, internal stack) read 0, and "used since start" is a high-water
    mark, not a cumulative allocation count.  Every collection is exhaustive — there is no
    separate mark-sweep algorithm, so `GC-MON` prints `GIN`/`GOUT` but never `MSGIN`/`MSGOUT`
    (§22.5–22.8).
  - `SUBSTITUTE`'s miniature GC sweeps the MDL-visible heap (GVALs, LVAL stacks, OBLISTs,
    associations, DECLs, frame argument TUPLEs, and structures reachable from them) but not
    references held only in the interpreter's in-flight internal frames, which real MDL's
    collector also scanned (§22.9.1).

- **Chapter 23 (MDL as a system process).** No gaps.

- **Chapter 24 (efficiency and tastefulness).** No gaps. (Advisory/style chapter — no new
  primitives.)

- **Appendix 1 (a look inside).** PDP-10 internal storage model only; pymdl uses Python
  objects. No observable difference beyond the chapter entries above.

- **Appendix 2 (predefined subroutines).** No gaps.

- **Appendix 3 (predefined types).** No gaps.

- **Appendix 4 (error messages).** Differences:
  - Internal (interpreter-raised) errors now OFFER themselves to the `"ERROR"` interrupt
    at the failing subexpression, exactly as an explicit `<ERROR …>` does: the canonical
    error-naming `ATOM` (interned in `ERRORS`) leads the spread arguments (a handler's
    `("TUPLE" JUNK)` collects them, ch21.8.11), unbound-variable errors carry the era
    irritant shapes (`UNASSIGNED-VARIABLE atom GVAL`, `UNBOUND-VARIABLE atom LVAL|CALLER`
    — what npck's `L-HANDLER` dynamic loading dispatches on), a handler's `<INT-LEVEL 0>`
    + `<ERRET value frame>` supplies the failing subexpression's value, and handlers run
    at the interrupt's level so their own errors can't re-fire it.  The listener's report
    is era-shaped too: `*ERROR*` / the canonical atom with irritants (e.g.
    `UNASSIGNED-VARIABLE!-ERRORS NOSUCH GVAL`) / the listening banner.  Remaining: only
    the common internal messages map to canonical names (unmapped ones offer their
    English message `STRING` first, which era handlers decline safely), and outside the
    listener an unhandled internal error surfaces as a Python-side `MDLError` with the
    English message.

- **Appendix 5 (initial settings).** No gaps.

- **Appendix 6 (references).** No gaps. (Bibliography — nothing to implement.)

- **Appendix 7 (topic index).** No gaps.

- **Appendix 8 (name index).** No gaps.

- **Appendix 9 (official distribution list).** No gaps. (1979 ONR mailing list — no technical
  content.)
