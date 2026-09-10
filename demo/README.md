# MDL demos

Five era MDL programs that load, compile and run on pymdl, kept byte for byte
as the archive has them.  Everything here is a copy; the originals live in
`~/mdl-1971-1987` (the `mdl/` paths below) and nothing in this directory is
modified -- if one ever has to be, the change goes in a `CHANGES.md` beside it
with the diff, as `src/pymdl/mdl/compil/CHANGES.md` does for the compiler.

| file | archive original | sha1 | what it is |
| --- | --- | --- | --- |
| `doctor.mud` | `mdl/9006255/muddle/doctor.ugp021` | `f559cb1fc2b3` | DOCTOR, the MDL ELIZA (also on the 7005458 and 9006231 tapes, identical) |
| `muddle/scr` | `mdl/9006255/muddle/scr.ugp010` | `97a729f3ad85` | DOCTOR's script -- keywords, ranks and replies; FLOADed by doctor.mud as `MUDDLE;SCR`, which is why it sits in `muddle/` under its bare name |
| `celest.mud` | `mdl/5609/mdllib/celest.mud.73` | `bd360006ee2c` | CELEST: moon phase, seasons, sunrise, sunset, moonrise, moonset (also 7387, 7515) |
| `actor.mud` | `mdl/3100015/muddle/actor.45` | `c6765075cda5` | ACTORs, 1972 MUDDLE: an actor/message system in the old `<DEFINE name <FUNCTION ...>>` form |
| `match.mud` | `mdl/3100015/muddle/match.18` | `5c5ea496b971` | IS / IS? / MATCH, 1972 MUDDLE: a pattern matcher over FAILPOINT |

## Running them

Start pymdl with this directory as its file root, then:

    <FLOAD "doctor.mud">          ; the file's last form starts the session
    <FLOAD "celest.mud"> <PHASE>  ; the moon's phase now; <SUNRISE> <MOONSET> ...
    <FLOAD "actor.mud">
    <FLOAD "match.mud">

DOCTOR ends each sentence on ESC, as its introduction says, and writes a
transcript to `muddle/docscr`.  CELEST `<USE>`s TIMFCN and DATIME from pymdl's
system library, and wants `<DECL-CHECK <>>` first: it ran COMPILED on the
era, with no DECL checking, and its SUNRISE/SET builds a two-element date-time
(no zone) that TIMFCN's DECLs do not admit -- interpreted with checking on,
`<SUNRISE>` is TYPE-MISMATCH.  That is the file's own property, left as it is.
With checking off it answers Boston's sunrise, noon and moonrise for today.

## Measured (2026-09-10)

Every file loads.  Compiled two ways: with pymdl's native compiler
(`<USE "COMPILE"> <FILE-COMPILE ...>`) and with the era's own MDL compiler
running interpreted (`tools/era_compiler.py`), one `<COMPILE>` per DEFINE.

| file | DEFINEs | native FILE-COMPILE | era compiler |
| --- | --- | --- | --- |
| `doctor.mud` | 16 | compiles | 16/16 RSUBRs |
| `celest.mud` | 77 | compiles | 77/77 RSUBRs |
| `actor.mud` | 39 | compiles | 0/39 -- 1972 MUDDLE, not MDL 55: the era compiler makes no RSUBR of any |
| `match.mud` | 14 | compiles | 0/14 -- likewise |

`tests/test_demos.py` keeps the loads, the native compiles, a scripted DOCTOR
conversation and a CELEST call green.

## What was here before, and where it went

This directory used to be `mdl-archive/`, 137 files copied from the archive
and from the PDP-10 ITS repository as a browsing set.  Reviewed 2026-09-10:

- `tools/mudbug/` -- 13 of its files were byte-identical to what
  `src/pymdl/mdl/mudbug` already vendors with provenance; the rest were
  other revisions of the same tools.  Removed.
- `compiler-runtime/` -- older revisions of five compiler modules the tree
  carries under `src/pymdl/mdl/compil`.  Removed.
- `applications/zork/` -- the game is out of this repository by decision
  (it lives in `~/zork-mdl`); `applications/comsys/` is an ITS mail system
  that cannot run here.  Removed.
- `docs/` -- 65 era documentation files (`mdl/9006255/mudman`,
  `mdl/*/mdl/documentation`).  Not demos; they stay in the archive at those
  paths.  Removed.
- `libraries/timfcn.mud.45` -- TIMFCN is a library package, so its MDL now
  lives in `src/pymdl/mdl/mprog/timfcn.mud` (the tape-matched
  `9006255/mprog/timfcn.umss44`) and the system library is built from it.
  `libraries/chaos`, `netftp` are ITS network code; `pprint.mud.7` an older
  PP than the vendored one.  Removed.
- `demos/elmer.ubt150` is the GLUE package, not a demo (vendored as
  `mudbug/glue.mud`); `demos/ugrf.demo` needs a graphics package no tape
  carries.  `small-examples/editor.8` and `nutil.1` are 1972 MUDDLE that MDL
  55 semantics refuse (`<MOBLIST 7>`, `"STACK"` parameters).  Removed.
