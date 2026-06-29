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

### ch03 — Program Development tools (MUDBUG)

- **DEBUGR interactive single-stepping (§3.5).** Loads clean (25/25) and the debug PROCESS
  initializes (greenlet now installed). NOT fully exercised: `<DEBUG>` drives a
  PROCESS/RESUME single-stepper reading `^B`/`^N` char interrupts from a TTY, and its
  `DTRACE` trace ring-buffer hits `NTH-REST-PUT-OUT-OF-RANGE` (circular PUTREST/REST on
  linked TRACE/TRACEND). *Revisit:* fix the ring-buffer rotation, then drive stepping from
  a pseudo-TTY (or a scripted char-interrupt feed). See [[project-debugr-resume]] and
  `docs/reports`-style notes.
- **DFL — source-file reload (§3.10).** Staged but gated on a file-reload model feature.
  *Revisit:* implement reload-from-source semantics.

### ch04 — The Library System

All file-/library-backed machinery; the runtime-relevant surface (USE family, TRANSLATE
family, L-OBL, L-PATH) is implemented and tested. Deferred:

- **Library searching by path (§4.1.1).** `L-SEARCH-PATH` / `L-SECOND-NAMES` directory
  search for package files. *Revisit:* needs a real library/file layout to search.
- **Dynamic (implicit) loading (§4.1.2).** The ERROR-interrupt handler that auto-loads a
  PACKAGE when an unbound INITIAL-oblist atom is called. *Revisit:* needs both a library to
  load from and the error-handler hook; `L-NO-MAGIC`/`L-ALWAYS-INQUIRE` switches go with it.
- **Library data file / USE-DATFILE (§4.1.6).** Loading only the compiler-relevant parts
  (MANIFEST/NEWTYPE/DECL/MACRO) of a PACKAGE from a datfile. *Revisit:* needs datfiles +
  compiler context.
- **Library-search utilities (§4.1.8) that need the binary library:** `L-FIND`, `L-FILE`,
  `L-WHERE`, `L-LISTE`, `L-LISTP`, `L-COUNTE`, `L-COUNTP`, `L-LISTPE` (the DB-backed entries
  of PACKAGE "L", which load but fail at runtime without `DB-OPEN`). *Revisit:* implement
  the LIBMUD data-base format (PACKAGE "LIB", `nlib.17`).
- **Internal library functions (§4.1.9):** `PACKAGE-FIND`, `ENTRY-FIND`, `DEFER-FIND`. Same
  dependency on the binary library.
- **Library maintenance — PACKAGE "LUP" (§4.1.10):** `LUP-ACT`, `LUP-DCT`, `LUP-ADD-PACK`,
  `LUP-ADD-DATUM`, `LUP-DEL`, `LUP-MOVE`, `LIB-GC` (`nlup.72`). Create/modify libraries.
  *Revisit:* needs the writable binary-library format + locking.
- **Pure-mapping Library (§4.2):** FBIN/SAV/FIXUP memory-mapped RSUBR code, the maintainer
  demon, `DBMAIN` (CLISTF/LISTF/FLIST/FIND-FILE/SPEC-FIND/DELETE/GET-FILE/STATUS), GC, and
  the on-disk data-base format. *Revisit:* only meaningful with a compiler producing RSUBR
  code; effectively N/A for an interpreter.
- **USE-DATUM edge.** Works structurally, but on a not-found datum it falls through to
  `L-DATUM` → a read with no input → pymdl's "scripted input exhausted" `SystemExit(0)`
  (`env.py:198`). A library function shouldn't terminate the interpreter. *Revisit:* make
  `L-DATUM` return FALSE when no datum/library is available (depends on the binary-library
  work above), or guard the no-input read.

---

## The MDL Programming Language (the first manual)

_(none recorded yet — add deferrals here as later chapters are revisited.)_
