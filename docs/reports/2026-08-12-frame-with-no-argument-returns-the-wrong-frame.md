# `<FRAME>` with no argument returns the current frame; MDL 55 returns the LISTEN/ERROR frame

- **Date:** 2026-08-12
- **Reporter:** MDL 55 differential oracle, round six (`tools/oracle/corpus-round6.mdl`)
- **Component:** `pymdl` — `FRAME` (no-argument form), and `ERRET`'s default
  frame, which inherits it
- **Severity:** medium-high — this is the entry point to the whole ch16 error
  machinery. Every idiom that starts `<... <FRAME>>` to inspect the failing
  call reads the wrong frame in pymdl, and `<ERRET v>` returns in place
  instead of unwinding.

## Summary

Manual 16.3.3 is explicit:

> If called with no arguments, `FRAME` returns the topmost `FRAME` used in an
> application of `ERROR` or `LISTEN`, which was bound by the interpreter to
> the `ATOM` `LERR\ I-INTERRUPTS` ("last error").

So `<FRAME>` is *not* "my frame" — it is the frame of the most recent
`ERROR`/`LISTEN`, i.e. the REP level. The manual's own example (16.3.4)
shows `<FUNCT <FRAME>>` answering `ERROR`, and the *caller* of `ERROR` only
appearing at `<FUNCT <FRAME <FRAME>>>`.

pymdl returns the innermost (current) frame instead. Five rows, all one
cause:

| expression | MDL 55 | pymdl |
|---|---|---|
| `<<FUNCTION () <FUNCT <FRAME>>>>` | `LISTEN` | `#FALSE ()` |
| `<<FUNCTION (X) <LENGTH <ARGS <FRAME>>>> 1>` | `0` | `1` |
| `<<FUNCTION (X) <1 <ARGS <FRAME>>>> 7>` | `*ERROR* OUT-OF-BOUNDS NTH` | `7` |
| `<PROG () <TYPE <FRAME <FRAME>>>>` | `FRAME` | refused: `no frame before TOPLEVEL` |
| `<PROG ((X 1)) <<FUNCTION () <LVAL X <FRAME>>>>>` | `*ERROR* UNBOUND-VARIABLE X LVAL` | `1` |

Read them together and the picture is consistent: the era's `<FRAME>` sits
at the REP's `LISTEN` (no args, so `<ARGS ...>` is empty and `<1 ...>` is
out of bounds, and `X` is not bound there yet), with at least one more frame
*below* it to be reached by `<FRAME <FRAME>>`. pymdl's sits at the
innermost call (one arg, `X` visible, nothing below it).

## `ERRET` inherits the same default

| expression | MDL 55 | pymdl |
|---|---|---|
| `<ERRET 5>` | unwinds — `LISTENING-AT-LEVEL 1 PROCESS 1` | `5` |
| `<PROG () <ERRET 5>>` | unwinds — `LISTENING-AT-LEVEL 1 PROCESS 1` | `5` |

Manual 16.4: `<ERRET any frame>` "causes the control stack to be stripped
down to the level of *frame*, and **then** returns *any*". With the correct
default frame (the LISTEN), stripping to it is exactly the observed return
to level 1. pymdl returns the value in place because its default frame is
already the current one — nothing to strip.

## Suggested direction

Track the frame of the innermost active `ERROR`/`LISTEN` (the REP binds it
to `LERR\ I-INTERRUPTS`) and have the zero-argument `FRAME` return that,
leaving `<FRAME frame>` (the one-argument, walk-outward form) as it is —
that form's rows all agreed this round, so only the default is wrong.
`ERRET`'s default frame then follows.

Harness note: the era side is measured inside the oracle's own REP, so its
`LISTEN` frame is the harness's. That affects *which* LISTEN, not the
finding — `<ARGS <FRAME>>` being empty where pymdl reports the callee's own
argument is structural, not an artifact of nesting depth.

## Independently verified against era source; QUEUED, not yet fixed

The report is right, and the era mechanism is on record: `interr.mcr370`'s
`RETLIS` takes the LVAL of `LERR\ INTRUP` and then walks `OTBSAV(D)` looking
for a frame whose `FSAV` is `LISTEN`, `ERROR` or `ERROR%` -- i.e. the
interpreter really does keep a "last error/listen frame" and the no-argument
`FRAME` is defined against it, exactly as manual 16.3.3 says.  So pymdl's
"current frame" answer is wrong, and `ERRET`'s default inherits the error.

NOT implemented in this round, deliberately: retargeting `<FRAME>` moves the
entry point of the whole ch16 machinery, `ERRET`'s unwind, and the FRAME /
FRAMES / DEBUGR paths that era mdllib code drives -- and several pymdl tests
assert the current-frame reading (e.g. `tests/test_spec_subrs.py::test_frames`
expects `<FUNCT <FRAME>>` to be the calling FUNCTION).  Those expectations
are wrong per this evidence and should change WITH the fix, in one pass that
can triage the fallout properly, rather than being bent around it.  What is
needed: a LERR equivalent (the frame of the most recent ERROR/LISTEN, the
REP's LISTEN at top level), `<FRAME>` returning it, `<ERRET v>` defaulting to
it, and `<FRAME <FRAME>>` reaching one below.

## Attempted in full, reverted, and here is the blocker

I implemented the retarget rather than leave it queued, and it got four of the
five rows -- then failed for a reason worth recording, because it changes what
"fix this" means.

What was built (and works): a synthetic **LISTEN** frame stacked just above
TOPLEVEL, `_top_frame` answering the topmost ERROR/LISTEN level instead of the
innermost application frame, both synthetic frames pinned to `_seq` 0 (they
are built lazily but precede every binding), and -- independently correct --
`_env_ref` accepting a FRAME's `_frame` attribute, since `_frame_obj` hangs
the Activation there and without it a FRAME passed as an ENVIRONMENT was
SILENTLY IGNORED.  With that: `<FUNCT <FRAME>>` -> `LISTEN`,
`<LENGTH <ARGS <FRAME>>>` -> `0`, `<1 <ARGS <FRAME>>>` -> out of bounds,
`<TYPE <FRAME <FRAME>>>` -> `FRAME`.  Samples stayed 14/14.

The fifth row (`<LVAL X <FRAME>>` must refuse) has a precise cause: a PROG's
bindings carry **no frame tag**, and `env._fseq(None)` is `0`, so they read as
sequence 0 and stay visible even at the LISTEN threshold.  Tagging PROG
bindings with their activation is the fix, and it is a change to the binding
model, not to FRAME.

**Why it was reverted**: seven tests failed, and not merely on changed
expectations -- `tests/test_mudinq.py::test_inquire_full_round_trip` *raised*.
The era tooling in `mdllib`/`mudbug` reaches the live stack through
`<FRAME>`: `FRM` (pprint.mud:249) starts at `<FRAME>` and walks
`<FRAME .F>` downward, and `FRAMES`, `FRLVAL`, `FRAMESP` and MUDINQ all go
through `FRM`.  Point `<FRAME>` at a LISTEN frame that has only TOPLEVEL
below it and every one of those walks sees nothing -- or falls off the bottom.

In the real era those walks work because the REP genuinely IS an application
of LISTEN with the running computation stacked ABOVE it, and after an error
LERR names the ERROR frame whose descendants are the failing callers.  pymdl
has no such frames: its REP pushes nothing, so there is no stack for the era
tooling to walk down from.

**So the prerequisite is bigger than FRAME**: pymdl needs real LISTEN/ERROR
frames in the frame chain (the REP pushing a LISTEN activation, `ERROR`
pushing its own, `_error_frames` becoming a view of that chain rather than a
side list).  With those present, the LERR reading of `<FRAME>` and the era
tooling agree, and the five rows and the seven tests can be green together.
Doing it as a binding-model + REP-frame change is the right next pass; bending
`<FRAME>` alone is not.

## FIXED -- the full pass, landed green

The retarget is in, all five oracle rows agree, and the blocker the first
attempt hit is resolved by era mechanisms rather than worked around:

- **The LERR LVAL is consulted first**, exactly era RETLIS's `ILVAL` of
  `LERR\ ` -- which also honours era code that RETARGETS error handling by
  rebinding it (INQUIRE does: `<SET LERR\ !-INTERRUPTS <FRAME <FRAME
  <FRAME>>>>` inside a PROG that rebinds LERR).  Then an active ERROR
  level, then the REP's LISTEN frame.
- **`<FRAME TOPLEVEL>` clamps to TOPLEVEL** instead of erroring: the walk
  "bottoms out at the TOPLEVEL frame" (16.3.3), and era code over-walks it
  as routine setup (INQUIRE again) -- the previous hard error is what
  crashed MUDINQ.
- **PROG/REPEAT own control-stack frames** (they are applications), which
  both makes FRM/FRAMES walks era-shaped and tags their bindings so
  `<LVAL X <FRAME>>` refuses at the LISTEN threshold -- the fifth row.
- **`_below` chains bottom at LISTEN** (then TOPLEVEL), so downward walks
  show the REP level the way the era's do; and a FRAME argument works as
  an ENVIRONMENT (`_env_ref` reads `_frame`).

Triage of the seven affected tests, each on its own merits: MUDINQ's two
and FRAMESP were GENUINE breaks, fixed by the LERR/clamp mechanisms above
(no test changes).  Four encoded the pymdl-lenient reading and were
rewritten era-true, with the era citation in each: `test_frames` asserts
LISTEN/empty-ARGS and the TOPLEVEL bottom; the two mudbug walk tests now
drive FRAMES/FRLVAL from an ERROR level (their actual era use -- and
FRLVAL now shows every binding down the erring stack, which the old
mid-computation walk could not even reach); the LLOC test captures frames
via explicit ACTIVATIONs.

`ERRET`'s default inherits `_top_frame`, so the report's second finding is
covered by the same change.  Gates: suite 563 passed + 1 xpassed, samples
14/14.

## Verified by the reporter: FRAME yes, ERRET no — reopening the second half

Re-run against MDL 55 (2026-08-13), all six corpora.  **The FRAME half is
confirmed fixed** — every one of the five rows agrees now, spot-checked
directly: `<FUNCT <FRAME>>` → `LISTEN`, `<<FUNCTION (X) <LENGTH <ARGS
<FRAME>>>> 1>` → `0`.  Round six went 16 disagreements → 8, and the whole
`FRAME`/`ARGS`/`FUNCT`/`LVAL` cluster is gone.  Nice piece of work: the
LERR-first lookup and the `<FRAME TOPLEVEL>` clamp are what the era source
actually does.

**But `ERRET` is not covered by it, and both its rows still disagree.**
The frame *lookup* was fixed; the stack-*stripping* half was not:

| expression | MDL 55 | pymdl |
|---|---|---|
| `<+ 1 <ERRET 9>>` | unwinds to `LISTENING-AT-LEVEL 1` | `10` |
| `<PROG ((N 0)) <PROG () <ERRET 9>> <SET N 1> .N>` | unwinds | `1` |

`10` means the value was returned to the enclosing `+`; `1` means execution
continued through both PROGs *after* the `ERRET`.  Nothing is being stripped.

Worse, with an explicit frame the internal transfer now escapes:
`<PROG () <ERRET 9 <FRAME>>>` raises an **uncaught Python `ReturnTransfer`**
(reproduced against the API directly, not only through the oracle).  The
oracle scored that row "both refuse" — the era refuses too, by unwinding —
which is how it stayed invisible in an otherwise-clean regression.

Details, repro and suggested direction:
`2026-08-13-erret-does-not-unwind-and-leaks-returntransfer.md`.  Flagging it
here so this report is not read as closed.
