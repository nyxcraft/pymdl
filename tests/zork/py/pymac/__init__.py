"""pymac — Python stand-ins for the MDL *assembly* routines in the Zork sources.

Across every version, a handful of routines are hand-written PDP-10 MDL
assembler (MOVE/PUSH/JRST/PUSHJ/MQUOTE) rather than interpretable high-level
MDL -- overwhelmingly the contents of ``tell.mud`` (TELL, READST, DSKDATE,
GXUNAME, GET-NAME, GETSYS, STARTER, STRINGP, PSTRING, TTY-INIT, ...).  They
cannot be run without an MDL assembler, so each version's loader
(``py/load.py`` via ``pymac.install``) installs these Python equivalents -- the "pymac" -- and
loads EVERYTHING ELSE from authentic MDL source.  This is the deliberate,
minimal native surface: assembly routines only, no high-level shims.
"""

from . import tell as _tell


def install(interp):
    """Install all pymac (assembly-routine) implementations into ``interp``."""
    _tell.install(interp)
