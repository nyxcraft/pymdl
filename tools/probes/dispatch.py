"""Apply a value of each TYPE to 0, 1 and 2 arguments.

The layer the other four batteries cannot reach.  `errforms`, `valforms`,
`intforms` and `surplus` all generate `<NAME arg ...>` where NAME is a SUBR,
so none of them can write down

    <5>          <5 1 2>          <"AB">

-- an index applied to nothing, an index applied to a non-structure, or a
head that is not applicable at all.  Everything that happens BEFORE a SUBR is
reached went unprobed for months, and when six such forms were finally tried
by hand (2026-08-18) five of them differed, one by leaking a Python
IndexError into MDL.  See reports/2026-08-18-round46-*.

The cross product is small, which is the point: three argument counts by a
literal of each type is a few dozen forms and covers the whole dispatch
decision -- applicable or not, and if applicable, with how many arguments.

    python3 tools/probes/dispatch.py > forms.txt
    python3 tools/probes/errsweep.py forms.txt

Every head below is a form that EVALUATES to a value of the named type, so
what is being probed is "apply a THAT", not "look up a name".  `'FOO` rather
than `FOO`, because a bare atom head would test GVAL instead.
"""
import sys

# (type, a form evaluating to a value of that type)
HEADS = [
    ("FIX",       "5"),
    ("FLOAT",     "1.5"),
    ("STRING",    '"AB"'),
    ("CHARACTER", "!\\A"),
    ("LIST",      "(1 2 3)"),
    ("VECTOR",    "[1 2 3]"),
    ("UVECTOR",   "![1 2 3!]"),
    ("FALSE",     "<>"),
    ("ATOM",      "'FOO"),
    ("FORM",      "'<+ 1 2>"),
    ("OFFSET",    "%<OFFSET 1 ANY>"),
    ("WORD",      "<CHTYPE 5 WORD>"),
    ("CHANNEL",   ",OUTCHAN"),
    ("SUBR",      ",+"),
    ("FSUBR",     ",COND"),
    ("NEWTYPE",   "<CHTYPE (1 2) ZQDIS>"),
]

# Arguments to apply them to.  A bare 0 is the "not a structure" case for an
# index head; the LIST is the case where an index head SUCCEEDS, which is what
# separates a dispatch error from a real answer.
ARGS = [[], ["0"], ["0", "1"], ["(1 2 3)"], ["(1 2 3)", "9"]]


def forms():
    out = ["<NEWTYPE ZQDIS LIST>"]                 # for the NEWTYPE head
    for _tn, head in HEADS:
        for args in ARGS:
            out.append("<%s%s>" % (head, "".join(" " + a for a in args)))
    return out


if __name__ == "__main__":
    for f in forms():
        sys.stdout.write(f + "\n")
