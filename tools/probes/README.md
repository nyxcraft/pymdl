# FBIN-recon probes

Debugging probes from the era-compiler fbin arc (rounds 39+ of
`docs/reports/2026-08-07-era-compiler-recon.md`).  Rescued from the session
scratchpad; each is a standalone script, run as:

    PYTHONPATH=src python3 tools/probes/<name>.py

Most stage the fbin tree first (`EC.stage` + `EC.stage_fbins` on
`/tmp/pymdl-era-fbin` -- `rm -rf` that directory first for a clean stage) and
then load and poke.  A full stage+load takes ~4-6 minutes; budget runs
accordingly (many use `signal.alarm` and `_pdp10_budget`).

## The instrumentation patterns (reusable)

Every hard frontier in rounds 85-86 fell to one of these shapes; compose
them rather than re-deriving:

- **probe_one.py / probe_fbinmode.py** -- the standard frontier probe: stage,
  load, run sample(s), print the first error.  `probe_one` runs only ONE.
- **probe_str.py** -- apply-stack trace: wraps `_apply_function`, prints the
  interpreted call stack (arglists + received args) at a chosen error.
- **probe_gfrmid.py / probe_gfrmid2.py / probe_gf3.py** -- bind/unbind event
  log (wrap `ip.bind`/`ip.unbind`), optionally interleaved with
  execute-entry/exit markers to place bindings against machine runs.
- **probe_exstack.py / probe_who.py** -- open-execute stack: wraps
  `execute_pcode`, names the (pcode block, offset, entry) still running at a
  failure.
- **probe_stack.py** -- Python traceback captured at a specific `ip.lval`
  miss: names the exact bridge path (CILVAL vs form eval vs decl).
- **probe_svctp.py** -- service-TP audit: wraps every registered machine
  service, logs TP in/out per call.  Found FMPOPJ's odd -31 in one line.
- **probe_tpwatch.py** -- register watchpoint: after every step, checks an
  invariant (TP in range) and dumps a PC ring at the first violation.
- **probe_wr6026.py** -- write-watch on one memory address under
  deterministic replay: logs every writer's PC.
- **probe_um.py / probe_lose.py** -- unmarshal-failure context: tw/vw/pc and
  surrounding stack image whenever `_unmarshal` sees a chosen pattern.
- **probe_mring.py** -- apply ring with GUARDED unparse (cyclic NODEs
  overflow a naive unparse -- see the `safe()` wrapper) showing the last N
  interp-level applies with args.
- **probe_badaddr.py** -- state snapshot keyed on a named MCALL: registers +
  TP window when a specific SUBR (here MESSAGE/INCONSISTANCY) is applied.
- **probe_ccdiag*.py / probe_reacs.py / probe_fi.py** -- CC-mode load
  diagnostics: which atoms are assigned, on which oblists, object identity.
- **probe_census.py / probe_profile.py** -- round 84's static bridge census
  (PUSHJ/RCALL/MCALL targets vs bridged set) and PC-sampling burn profile.

Squoze lookups (address -> era symbol name and back) appear inline in many
probes; the table is `MUDSAV;SQUOZE TAB55` via `pymdl.its36.decode`, and it
answers "what interpreter routine is at this PC" in seconds.

Older probes (probe_seg*, probe_sq*, probe_vec*, probe_node*, ...) date from
rounds 39-83 and may reference staging states that have since changed; they
are kept as the working record, not as maintained tools.

## errsweep.py — the error-banner differ (not an fbin probe)

Runs a battery of forms through BOTH listeners -- the live MDL 55 under
apsim and pymdl's own -- and diffs the `*ERROR*` banners, which are the era
observable.  A `<PRINC "@@n@@">` marker between probes keeps the output
splittable even when a form returns a value instead of erroring.

    python3 tools/probes/errsweep.py forms.txt      # one form per line

Built 2026-08-16 for gap.md's appendix-4 line: the 55 names the ARGUMENT
POSITION (`FIRST-ARG-WRONG-TYPE REST`) where pymdl uses a generic atom, and
it is per-SUBR, so the table has to be built from the oracle SUBR by SUBR.

## errforms.py — the battery generator

Reads `docs/mdl/appendix-2-predefined-subroutines.md` and emits the probe
forms for `errsweep.py`: for each SUBR, one arity probe (the call one
argument short) and one wrong-type probe per required position.  216 forms
for the whole appendix.

    python3 tools/probes/errforms.py > forms.txt      # everything
    python3 tools/probes/errforms.py NTH PUT REST     # named SUBRs

It only produces the QUESTIONS -- the era's atom is per-SUBR and has to be
measured (`<REST 5>` is FIRST-ARG-WRONG-TYPE, `<SUBSTRUC "AB" "X">` is a
plain ARG-WRONG-TYPE, BACK is always SECOND).

Argument types come from each signature's own `#DECL` block where the
appendix gives one, else from the parameter NAME.  A `SKIP` set leaves out
the SUBRs that would end the session -- QUIT, LOGOUT, SAVE, HANG, GC,
PURIFY, the network and the stepper -- since one of those mid-battery costs
the whole run; name one explicitly on the command line to probe it anyway.

## dispatch.py — the battery the other four could not write

`errforms`, `valforms`, `intforms` and `surplus` all emit `<NAME arg ...>`
where NAME is a **SUBR**.  None of them can produce `<5>`, `<5 1 2>` or
`<"AB">` -- an index applied to nothing, an index applied to a non-structure,
or a head that is not applicable at all -- so the whole DISPATCH layer,
everything that happens before a SUBR is reached, went unprobed for months.
Six such forms tried by hand on 2026-08-18 differed in five
(reports/2026-08-18-round46-*), one of them by leaking a Python IndexError
into MDL.

    python3 tools/probes/dispatch.py > forms.txt
    python3 tools/probes/errsweep.py forms.txt

81 forms: a literal of each type -- FIX, FLOAT, STRING, CHARACTER, LIST,
VECTOR, UVECTOR, FALSE, ATOM, FORM, OFFSET, WORD, CHANNEL, SUBR, FSUBR and a
NEWTYPE -- applied to nothing, to `0`, to `0 1`, to `(1 2 3)` and to
`(1 2 3) 9`.  The last two matter because they are where an index head
SUCCEEDS, which is what separates a dispatch error from a real answer.

Every head is a form that EVALUATES to a value of its type, so what is probed
is "apply a THAT": `'FOO` rather than `FOO`, since a bare atom head would
test GVAL instead.

**0/81 differ** as of 2026-08-18 -- and the battery has teeth by
construction, since it contains four of the five forms that DID differ before
that round's fix.  That is the check to make of any clean battery: not "did
it differ?" but "does it contain something that would have".

## pdp10census.py — which tests reach the PDP-10 layer (a pytest plugin)

Not a standalone probe: a plugin that wraps the emulator's production entry
points and records, per test, which were used.  It answers the second-axis
question `docs/mdl-environment/native.md` tracks -- how much of MDL runs
natively versus through the compatibility layer.

    PYTHONPATH=src:tools/probes python -m pytest -q -p pdp10census
    # writes pdp10-census.txt beside the plugin

The doors it watches are the only ones production code uses: `execute_rsubr`
and `execute_pcode` (applying era compiled code), `apply_fixups` (reading an
NBIN's binary portions), `_its_call` (the ITS OS bridge), and
`_machine_for`/`_load_block` (the per-application machinery, and DDT's view
of core).

Result 2026-08-18, recorded in `docs/reports/2026-08-18-pdp10-dependency-
census.txt`: 98 of 811 tests, in 7 files, all of them about era artifacts or
the machine itself.  Ordinary MDL evaluation and Zork never reach it.
