"""Registry of built-in SUBR/FSUBRs.

Each builtin module decorates its functions with ``@subr("NAME")`` /
``@fsubr("NAME")``; ``register_all(interp)`` installs them as GVALs.

Calling conventions:
    SUBR  fn(interp, args)       -- args already evaluated (a Python list)
    FSUBR fn(interp, forms)      -- forms are the raw, unevaluated arguments
"""

from __future__ import annotations

from .. import types as T

REGISTRY: dict[str, T.Object] = {}


def subr(name):
    def deco(fn):
        # argcheck.wrap is a no-op for every SUBR its measured table does not
        # name, so an unlisted SUBR keeps a call path with nothing added
        from .argcheck import wrap

        REGISTRY[name] = T.Subr(name, wrap(name, fn))
        return fn

    return deco


def fsubr(name):
    def deco(fn):
        from .argcheck import wrap

        # an FSUBR's arguments are unevaluated FORMs: count them, do not test
        # their TYPE
        REGISTRY[name] = T.Fsubr(name, wrap(name, fn, shapes=False))
        return fn

    return deco


# The "prim" environment: high-level MDL in the real sources (prim.mud/defs.mud)
# that we ALSO provide as Python for the hybrid 1977 load.  The multi-version
# loader sets core_only=True to skip these and load them from authentic MDL
# source instead (see zork/versions.py).
#
# TELL is NOT here any more.  It is assembly in every Zork version and no
# corpus MDL calls it -- it is the GAME's routine, so the game's pymac defines
# it.  The engine used to, which made an MDL interpreter carry a Zork output
# routine; getting Zork to run is a separate project now (~/zork-mdl), and the
# game is a frozen test CORPUS here rather than something this repo maintains.
_PRELUDE_SHIMS = {"NEWSTRUC", "FLAGWORD", "PSETG", "MSETG"}

# Era-shim SUBRs that are NOT MDL interpreter surface: the DSKDATE family is
# TAA's assembled routine (the era got it from TAA;TELLB NBIN / LIBMUD), kept
# here for pymdl-side consumers (nlup's LIB-STAT, the game's version command)
# but withheld from a CORE-ONLY interpreter -- the era-assembly environment.
# An assigned GVAL outranks a file's own forward-referenced label in ASSEM's
# resolution, so these shadowed tell.37's <INTERNAL-ENTRY IDSKDATE 0> and
# July 1977's TELL could not assemble (zork-player, 2026-08-29).  On the era
# these names were simply unassigned until TELLB loaded, which is the state
# core_only now reproduces.
_ERA_SHIMS = {"DSKDATE", "IDSKDATE", "TDSKDATE"}

# ...of which this one is not MDL's under any configuration:
_NOT_MDLS = {"DSKDATE"}

# ...and they are withheld ALWAYS, not only from a core-only build: DSKDATE is
# not MDL's to give.  A bare MDL 55 has no such global (measured 2026-08-31 by
# sweeping pymdl's 426 default-oblist globals against the era: DSKDATE is one
# of 76 absent, and one of only four the corpus actually PROBES for).  Zork
# opens every boot file it has -- July, Dec 04, Dec 12, Jan 78 -- with
#     <OR <GASSIGNED? DSKDATE> ...its own stand-in...>
# precisely because the interpreter does not supply it; TAA assembled it in
# tell.35 beside TELL, and tell.37 still assembles it.  Registering it made
# that <OR> short-circuit, so the game's own fallback never ran, and worse, an
# assigned GVAL outranks a file's forward-referenced label in ASSEM, which is
# what stopped July 1977's TELL from assembling at all.
#
# Of the family, only the BARE name is withheld unconditionally.  TDSKDATE and
# IDSKDATE are LIBMUD's own assembly SUB-ENTRYs -- nlupcr.8 declares both --
# so supplying them in Python is the ordinary pymac substitution for a
# hand-assembled block, and the vendored library needs them to load at all
# (withholding all three fails nlib's four library tests).  It is DSKDATE, the
# name TAA assembled and Zork probes, that MDL never had.  The era-assembly
# environment still withholds all three, which is what core_only is for.
#
# THE TEST THIS APPLIES, since the same question recurs: does the name belong
# to MDL (or to MDL's own library machinery), or to the GAME?  Sweeping pymdl's
# 426 default-oblist globals against a bare MDL 55 (2026-08-31) found 76 the era
# lacks, but only FOUR that era or corpus code PROBES for -- and the other three
# all pass the test and stay:
#
#   PACKAGE-FIND      the LIB package's library reader.  npck.26 guards it with
#                     <AND <GASSIGNED? PACKAGE-FIND> ...> and its own comment
#                     says "Don't run it if it's not around" -- so an assigned
#                     PACKAGE-FIND means "a library reader is available", which
#                     in pymdl is TRUE (pymaclib supplies one, and it answers
#                     #FALSE for a package it does not have, so the guard's
#                     downstream logic is unchanged).
#   L-USE-DATFILE     npck.26's own §4.1 loader switches, declared by npck and
#   L-ALWAYS-DATFILE  SETG'd to their defaults by pkgsys's scaffold -- the
#                     component that owns them, which is what an era session
#                     with the library loaded has too.
#
# DSKDATE fails the test where those pass: it is not MDL's library machinery
# supplying its own switch, it is the GAME's routine, and supplying it made the
# game's own <OR ...> fallback dead code.
#
# Consumers that genuinely want them ask: register_era_shims(interp).  The
# vendored library's datime.mud CALLS <DSKDATE> and no vendored MDL defines
# it -- on the era that definition came from TAA;TELLB / LIBMUD, which this
# repo does not vendor -- so a caller wanting era date formatting supplies it.


def register_all(interp, core_only: bool = False) -> None:
    # importing the modules populates REGISTRY via the decorators
    from . import (
        arith,
        assoc,
        builtins2,
        channels,
        control,
        core,
        ddtsubs,
        embed,
        errctl,
        interrupts,
        io,
        ipc,
        nlibdb,
        oblist,
        pred,
        prelude,
        process,
        rsubrs,
        spec_subrs,
        squoze,
        storage,
        struc,
        system,
        template,
        transcend,
        type_ops,
    )

    for name, obj in REGISTRY.items():
        if name in _NOT_MDLS or (core_only and name in (_PRELUDE_SHIMS | _ERA_SHIMS)):
            continue  # comes from MDL source / a pymac / the era's own NBIN
        interp.gvals[(name, None)] = obj  # builtins live in the default oblist


def register_era_shims(interp, names=None) -> None:
    """Give *interp* the DSKDATE family (_ERA_SHIMS), which register_all
    withholds because it is TAA's, not MDL's -- see the note there.

    For a caller that wants the era's date formatting without loading TELLB:
    mdllib's datime.mud calls <DSKDATE> and nothing this repo vendors defines
    it.  Adding it is a deliberate act with a consequence -- an assigned GVAL
    shadows a same-named forward-referenced label in ASSEM -- so it is spelled
    out rather than defaulted."""
    for name in names if names is not None else _ERA_SHIMS:
        obj = REGISTRY.get(name)
        if obj is not None:
            interp.gvals[(name, None)] = obj
