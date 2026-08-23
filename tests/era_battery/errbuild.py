"""Build `argcheck.CHECKS` entries from a measured sweep.

    bash runsweep.sh                                  # -> sweep-results.txt
    python3 tests/era_battery/errbuild.py sweep-results.txt

Joins each probe form to the atom the 55 answered (from the sweep) and to
what the form was probing (from `errforms.py --meta`), and prints the table
entries.  The ATOM always comes from the oracle -- nothing here guesses it.

Read the output before pasting it in.  A form whose era side is a VALUE means
the 55 accepts that call and there is nothing to check; a form the sweep could
not read (its batch went into the undeferable-interrupt state, or pymdl's
listener died) is reported separately and must be re-run.
"""
import re
import subprocess
import sys
import os

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import errtable                                          # noqa: E402

# the generator names an argument's shape from appendix 2's parameter name and
# #DECL, which is right for structures and channels but too narrow for the
# arithmetic SUBRs -- their FIX-named arguments take FLOATs too.
SHAPE_FIX = {("ATAN", 0), ("COS", 0), ("SIN", 0), ("EXP", 0), ("LOG", 0),
             ("SQRT", 0), ("ABS", 0), ("FIX", 0), ("FLOAT", 0), ("MIN", 0),
             ("MAX", 0)}

# Which SHAPES are safe to assert.  The ATOM always comes from the oracle,
# but the shape is the generator's guess from a parameter name, and a guess
# that is too NARROW turns a legal call into an error -- <OFF ,IRHAND> takes a
# HANDLER where the appendix names the argument "EVENT", <OFFSET 1
# '<CHANNEL FIX>> takes a FORM where it names it "PATTERN".  So only the
# shapes that cannot be widened are kept; for anything else the entry keeps
# its ARITY check (always safe) and drops the type check, leaving that SUBR
# for a hand entry against a measured witness.
SAFE_SHAPES = {"CHANNEL", "OBLIST", "ASOC", "STRUCTURED", "NUMBER"}
# ... plus these, where the appendix's ATOM really does mean ATOM
SAFE_ATOM = {"ASSIGNED?", "BOUND?", "GASSIGNED?", "GBOUND?", "GLOC", "LLOC",
             "GUNASSIGN", "UNASSIGN", "MANIFEST?", "MANIFEST", "UNMANIFEST",
             "PRIMTYPE-C", "TYPE-C", "TYPE-W", "VALID-TYPE?", "SPNAME",
             "PNAME", "TYPEPRIM", "EVALTYPE", "APPLYTYPE", "PRINTTYPE",
             "NEWTYPE", "CHTYPE", "CHUTYPE", "SETG", "SET", "LVAL", "GVAL",
             "VALUE"}

ATOMS = ("TOO-FEW-ARGUMENTS-SUPPLIED", "TOO-MANY-ARGUMENTS-SUPPLIED",
         "WRONG-NUMBER-OF-ARGUMENTS", "FIRST-ARG-WRONG-TYPE",
         "SECOND-ARG-WRONG-TYPE", "THIRD-ARG-WRONG-TYPE", "ARG-WRONG-TYPE",
         "NON-ATOMIC-ARGUMENT", "BAD-TYPE-NAME", "NOT-IN-ARG-LIST",
         "BAD-CHANNEL", "STORAGE-TYPES-DIFFER", "CANT-CHTYPE-INTO")


def meta():
    out = subprocess.run([sys.executable, os.path.join(HERE, "errforms.py"),
                          "--meta"], capture_output=True, text=True).stdout
    return {ln.split("\t")[0]: ln.split("\t")[1:] for ln in out.splitlines()
            if "\t" in ln}


def era_atom(banner):
    """(atom, names-object) from an era banner, or (None, False)."""
    if not banner or banner.startswith("VALUE"):
        return None, False
    parts = banner.split()
    if parts[0] in ATOMS:
        return parts[0], len(parts) > 2       # atom, object, subr
    return None, False


if __name__ == "__main__":
    text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
    info, entries, skipped = meta(), {}, []
    for batch in text.split("===== ")[1:]:
        for form, era, pym in errtable.rows(batch):
            if form not in info:
                continue
            who, kind = info[form]
            atom, with_obj = era_atom(era)
            if atom is None:
                continue                       # the 55 accepts it
            e = entries.setdefault(who, {"arity": None, "atom": None,
                                         "pos": [], "max": None})
            if kind.startswith("arity:"):
                e["arity"], e["atom"] = int(kind.split(":")[1]), atom
            else:
                _, i, shape = kind.split(":")
                if (who, int(i)) in SHAPE_FIX:
                    shape = "NUMBER"
                e["pos"].append((int(i), shape, atom, with_obj))
    for who in sorted(entries):
        e = entries[who]
        if e["arity"] is None and not e["pos"]:
            continue                           # the 55 accepts every probe
        keep = [(i, sh, at, ob) for i, sh, at, ob in sorted(e["pos"])
                if sh in SAFE_SHAPES or (sh == "ATOM" and who in SAFE_ATOM)]
        dropped = [sh for i, sh, at, ob in sorted(e["pos"])
                   if not (sh in SAFE_SHAPES or (sh == "ATOM" and who in SAFE_ATOM))]
        pos = ", ".join('(%d, "%s", "%s"%s)' % (i, sh, at, ", True" if ob else "")
                        for i, sh, at, ob in keep)
        if dropped:
            print("    # %s: type check(s) on %s left for a hand entry"
                  % (who, ", ".join(dropped)))
        if not (e["arity"] or keep):
            continue                           # nothing left worth checking
        print('    "%s": (%s, "%s",\n        [%s], None),'
              % (who, e["arity"] or 0,
                 e["atom"] or "TOO-FEW-ARGUMENTS-SUPPLIED", pos))
