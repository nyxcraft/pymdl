"""Resilient, assembler-aware source loading -- the loading work that belongs to
the MDL engine, not to every host that drives it.

Source bundled from the PDP-10 era mixes interpretable high-level MDL forms with
hand-assembled routines, each bracketed ``<TITLE name> ... <END>`` (MDL assembler
syntax -- MIDAS-style opcodes the interpreter cannot run).  :func:`load_source`
reads a file form by form and:

* skips each ``<TITLE>..<END>`` block as a unit, recording the routine name so a
  caller can check that a native stand-in (e.g. a Python sidecar) supplies it;
* skips any other form that won't parse or won't evaluate, instead of aborting;
* binds ``.REDEFINE`` for the duration (5.4), as the original MDL environment did
  when loading files, so a file that re-DEFINEs is not an error.

No table of PDP-10 opcodes is needed: the ``<TITLE>`` brackets delimit the
assembly, and a *stray* assembly form outside a block simply fails to evaluate
and is skipped like any other un-runnable form.  Hosts that used to carry an
``ASM_OPS`` mnemonic table and a ``TITLE``/``END`` state machine can delete both
and call this instead.
"""
from __future__ import annotations

import contextlib

from . import types as T
from .env import redefine_allowed


@contextlib.contextmanager
def _nullctx():
    yield


class LoadReport:
    """Outcome of :func:`load_source`.

    ``ok``/``total`` count interpreted high-level forms; ``asm`` counts forms
    skipped inside ``<TITLE>..<END>`` blocks; ``parse_skipped`` counts top-level
    forms that wouldn't parse (resynced past); ``routines`` lists the ``<TITLE>``'d
    assembly routine names skipped, in order; ``last`` is the last value EVAL
    returned.
    """

    def __init__(self):
        self.ok = self.total = self.asm = self.parse_skipped = 0
        self.routines: list[str] = []
        self.last = None

    def __repr__(self) -> str:
        return (f"<LoadReport ok={self.ok}/{self.total} asm={self.asm} "
                f"parse_skipped={self.parse_skipped} routines={self.routines}>")


def _head(form):
    """The ATOM name heading a FORM (``"HLRZ"`` for ``<HLRZ C* AB>``), else None."""
    items = getattr(form, "items", None)
    if items and isinstance(items[0], T.Atom):
        return items[0].name
    return None


def load_source(interp, text=None, *, path=None, fload=True, skip_assembly=True,
                skip_heads=frozenset(), redefine=True) -> LoadReport:
    """Load MDL source ``text`` (or the file at ``path``) into ``interp`` resiliently.

    ``fload`` selects how ``%`` (read-eval) and in-source ``<FLOAD>`` are timed:

    * ``True`` (default, real ``FLOAD`` semantics): READ and EVAL one form at a
      time, so a later form's ``%,FOO`` sees ``FOO`` set by an earlier, already
      evaluated form.  Parse errors resync to the next top-level ``<`` form.
    * ``False``: READ every form up front (``read_all``) then EVAL -- ``%`` is
      deferred.  No parse resync (a malformed file raises, as ``read_all`` does).

    ``skip_assembly`` (default on) skips ``<TITLE>..<END>`` blocks as units.
    ``skip_heads`` is an optional set of FORM-head names to drop silently without
    counting (host policy -- e.g. PACKAGE/USE forms to keep one flat namespace).
    ``redefine`` binds ``.REDEFINE`` for the load (5.4); set False to keep the
    redefine guard active.

    Returns a :class:`LoadReport`.
    """
    if text is None:
        if path is None:
            raise ValueError("load_source needs text or path")
        with open(path, encoding="latin-1") as f:
            text = f.read()
    text = text.replace("\x00", "")
    report = LoadReport()
    in_asm = [False]

    from . import eval as _ev

    def handle(form):
        head = _head(form)
        if skip_assembly and head == "TITLE":     # (re)start an assembly routine
            in_asm[0] = True                      # a block may hold several <TITLE>s
            report.asm += 1                       # before a single closing <END>
            items = getattr(form, "items", None)
            if items and len(items) > 1 and isinstance(items[1], T.Atom):
                report.routines.append(items[1].name)
            return
        if skip_assembly and in_asm[0]:           # inside a <TITLE>..<END> block
            report.asm += 1
            if head == "END":
                in_asm[0] = False
            return
        if head in skip_heads:                    # host policy: drop, don't count
            return
        report.total += 1
        try:
            report.last = _ev.evaluate(interp, form)
            report.ok += 1
        except Exception:
            pass                                  # resilient: skip, keep loading

    ctx = redefine_allowed(interp) if redefine else _nullctx()
    with ctx:
        if not fload:
            from . import read_all
            for form in read_all(text):
                handle(form)
            return report
        # fload: interleave read + eval so read-time % sees prior forms' effects
        from .reader import Reader
        r = Reader(text, interp)
        n = len(text)
        while True:
            try:
                r._skip_ws()
            except Exception:
                break
            if r.i >= n:
                break
            start = r.i
            try:
                form = r.read()
            except Exception:                     # unparseable -> resync to next form
                nxt = text.find("\n<", start + 1)
                if nxt < 0:
                    break
                r.i = nxt + 1
                report.parse_skipped += 1
                continue
            if not hasattr(form, "type_name"):    # read-time %%form side effect
                continue
            handle(form)
    return report
