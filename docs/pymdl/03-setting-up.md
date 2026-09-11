# 3. Setting up

*Source: `README.md`, `tools/build_mdllib.py`, `src/pymdl/__init__.py`,
`tests/conftest.py`.*

## 3.1 Requirements

pymdl is the Python standard library and nothing else.  Python 3.13 or later
is recommended: `SUBSTITUTE`'s miniature garbage collection (chapter 24)
sweeps live call-frame locals through the write-through `f_locals` that
PEP 667 introduced; on an older Python everything else sweeps and an identity
morph covers the rest.  `pytest` runs the test suite.

One optional package: **greenlet** (`pip install greenlet`) gives the
coroutine SUBRs of chapter 22 -- `RESUME`, `SUICIDE`, `BREAK-SEQ`, `1STEP`,
`FREE-RUN` -- their faithful cooperative stack-swapping.  Without it the rest
of the chapter works (`PROCESS`, `STATE`, `ME`, `MAIN`, `RESUMER`) and the
swapping SUBRs raise an error that says what is missing.

## 3.2 The system library

MDL's package system finds packages through a library: on ITS `LIBMUD;`,
on Tenex `PS:<MDLLIB>`, the same library under two names (chapter 30).  pymdl
ships the SOURCES of that library's packages and BUILDS the library from
them, the way the era's librarian did, by running the era's own Library
Update Program over them:

```sh
PYTHONPATH=src python tools/build_mdllib.py     # about forty seconds
```

The output is `src/pymdl/mdl/mdllib/`: a copy of every package source beside
a real `.nlib` and `.dat` pair, the ch4.1.10 workflow to the letter.  It is a
build output and is not tracked; the test suite builds it when it is missing.
pymdl runs without it -- `USE` falls through to the package sources -- but
with it `USE` resolves through the era's own `ENTRY-FIND` and `DEFER-FIND`,
which is the faithful path.

## 3.3 The test suite

```sh
PYTHONPATH=src python -m pytest -q
```

About 1,400 tests.  Among them are the manuals' own worked examples, this
book's examples (every fenced form in `docs/pymdl/`), the era batteries
(`tests/era_battery/`, forms measured on MDL 55 with the answers recorded),
the compiler gate (`-m gate`: the era compiler compiling and running its
samples in four configurations) and the assembler reconstructions.  Tests
that need the archive or apsim skip when they are absent and say so.

## 3.4 Personalities

```mdl
,MUDDLE                       ⇒ 55
```

A session is release 55 on ITS unless told otherwise.  `PYMDL_OS=tenex` or
`PYMDL_OS=tops20` in the environment, or `os_name=` to `new_interpreter`,
makes it release 105, and `,MUDDLE` answers 105.  The splits that follow the
switch are the ones the manual marks:

- 11: the default second name is `>` on ITS and `MUD` on Tenex; the `DSK:
  INPUT.MUD` form of default filespec; CHANNEL slot 1 is a channel number
  or a JFN; SAVE's crash protection by rename versus by version number;
  the end-of-file convention; `NETS`; `OPEN` of a socket number.
- 21: `ACTIVATE-CHARS` exists only on Tenex and TOPS-20, the one marked line
  of Appendix 5; the ITS-only interrupt classes (IPC, the slow clock, the
  ITS-delivered signals); MPV-class interrupts go to the superior on Tenex.
- 23: `XUNAME` is `UNAME` and `XJNAME` is `JNAME` on Tenex; `LOGOUT` is a
  `^C`-equivalent there; `<QUIT fix>` passes the FIX to the superior on
  TOPS-20.
- 1 and Appendix 5: the init file is `MUDDLE INIT` or `MUDDLE.INIT`; the
  listen quit character is `^G` or `^A`.

## 3.5 The era corpus and the era machine

Two things outside the repository make the measurements possible, and
neither is needed to run MDL.

The **archive**, `~/mdl-1971-1987` by default (`PYMDL_ERA_CORPUS` names
another location), is the MIT MDL tapes.  The tools that derive provenance
(`tools/mdl_manifest.py`), stage the compiler's binaries, and run the
self-host measurements read it.  A slice the test suite needs is vendored
under `tests/data/era` and verified against the archive by
`tools/vendor_era_data.py --verify`.

**apsim** runs the real MDL 55 for the questions the manuals do not answer
(chapter 37).  `PYMDL_APSIM` names the simulator and `PYMDL_ERA_ROOT` a
writable copy of its ITS root; `tools/era_session.py` asks a form and prints
the answer.

## 3.6 Knobs

Every environment variable pymdl and its tools read is in Appendix D, with
its default and its purpose.  Three matter to an ordinary session:
`PYMDL_OS` above, `PYMDL_NO_PDP10` (chapter 36: run with the emulator off),
and `PYMDL_DSKDATE`, which pins the clock so that a program that consults the
date is reproducible.
