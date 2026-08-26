"""Plan a module split: what moves, what it needs, what still needs it.

    python3 tools/split_closure.py src/pymdl/subrs/spec_subrs.py SUBR-NAME ...

Given a module and the SUBR names that seed a group, this reports the group's
dependency CLOSURE and both directions of the cut:

    moving        the functions that must travel together
    needs back    names the group uses that stay behind (import them)
    still needed  names the rest of the module uses from the group (import
                  them the other way -- one such edge is fine, several mean
                  the cut is in the wrong place)

WHY THIS EXISTS.  The first three splits (errctl, storage, squoze) were
planned with a hand-written version that walked FUNCTION CALLS only.  Twice
that missed a module-level name the group needed -- `princ`, an imported name,
and `_SQUOZE_CHARS`, a constant -- and both times the new module was written,
imported cleanly, and failed ruff's F821 rather than any test.  A closure that
ignores half a module's namespace is not a closure, and leaning on the linter
to finish the analysis is not a method.

So this walks EVERY Name a function reads, not just the ones it calls, and
resolves them against the module's functions, its module-level assignments,
and its imports.
"""

import ast
import os
import sys


def _module_names(tree):
    """(functions, constants, imported-names) defined at module level."""
    fns, consts, imports = {}, {}, {}
    for n in tree.body:
        if isinstance(n, ast.FunctionDef):
            fns[n.name] = n
        elif isinstance(n, ast.Assign):
            for tg in n.targets:
                if isinstance(tg, ast.Name):
                    consts[tg.id] = n
        elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name):
            consts[n.target.id] = n
        elif isinstance(n, (ast.Import, ast.ImportFrom)):
            for a in n.names:
                imports[a.asname or a.name.split(".")[0]] = ast.unparse(n)
    return fns, consts, imports


def _reads(node):
    """EVERY module-level name a function body reads -- not just calls.

    The bug this file exists for: `princ(v)` is a Call, but `_SQUOZE_CHARS[d]`
    is a Subscript and `_NO_HANDLE` a bare Name, and a call-only walk sees
    neither.
    """
    return {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}


def _subr_names(fn):
    out = []
    for d in fn.decorator_list:
        if isinstance(d, ast.Call) and d.args and isinstance(d.args[0], ast.Constant):
            out.append(d.args[0].value)
    return out


def plan(path, seeds):
    tree = ast.parse(open(path, encoding="utf-8").read())
    fns, consts, imports = _module_names(tree)
    seed = {nm for nm, fn in fns.items() if set(_subr_names(fn)) & set(seeds)}
    if not seed:
        sys.exit("no function in %s carries any of: %s" % (path, " ".join(seeds)))
    group, frontier = set(seed), set(seed)
    while frontier:
        nxt = set()
        for f in frontier:
            for name in _reads(fns[f]):
                if name in fns and name not in group:
                    group.add(name)
                    nxt.add(name)
        frontier = nxt
    used = set()
    for f in group:
        used |= _reads(fns[f])
    needs_const = sorted(used & set(consts))
    needs_import = sorted(used & set(imports))
    outside = set(fns) - group
    outside_reads = set()
    for f in outside:
        outside_reads |= _reads(fns[f])
    still_needed = sorted(group & outside_reads)
    external = _external_users(path, group)
    lines = sum(fns[f].end_lineno - fns[f].lineno + 1 for f in group)
    total = len(open(path, encoding="utf-8").read().splitlines())
    print(
        "  %s: %d of %d lines move, in %d functions"
        % (os.path.basename(path), lines, total, len(group))
    )
    print("  moving        : %s" % " ".join(sorted(group)))
    print("  constants     : %s" % (" ".join(needs_const) or "(none)"))
    print("  imports needed: %s" % (" ".join(needs_import) or "(none)"))
    print("  still needed  : %s" % (" ".join(still_needed) or "(none)"))
    if external:
        print("  IMPORTED ELSEWHERE -- repoint these after the cut:")
        for f, names in sorted(external.items()):
            print("     %-34s %s" % (f, " ".join(sorted(names))))
    else:
        print("  imported elsewhere: (none)")
    return group, needs_const, needs_import, still_needed


def _external_users(path, group):
    """Which OTHER files import the moving names.

    The second gap in this tool, and the same class as the first: it looked
    only INSIDE the module.  The errctl split had six external import sites in
    three modules and the file/channel split has eight, all found by hand.  A
    cut that repoints none of them leaves an ImportError at the first call --
    which the suite catches, but only after the work is done wrongly.

    It matches on word boundaries, so it OVER-reports: a mention in a
    docstring counts, and so would a local variable that happens to share a
    name.  Over-reporting is the right way to be wrong here -- a name listed
    and checked costs a glance, a name missed costs an ImportError -- but read
    each hit before repointing it rather than editing the list blind.
    """
    import re

    root = os.path.dirname(os.path.dirname(os.path.abspath(path)))
    top = os.path.dirname(root) if os.path.basename(root) == "pymdl" else root
    here = os.path.abspath(path)
    hits = {}
    for base in ("src", "tools", "tests"):
        d = os.path.join(os.path.dirname(top), base)
        if not os.path.isdir(d):
            d = os.path.join(top, base)
        for dirpath, _, files in os.walk(d) if os.path.isdir(d) else []:
            for fn in files:
                if not fn.endswith(".py"):
                    continue
                full = os.path.join(dirpath, fn)
                if os.path.abspath(full) == here:
                    continue
                try:
                    text = open(full, encoding="utf-8").read()
                except OSError:
                    continue
                found = {g for g in group if re.search(r"\b%s\b" % re.escape(g), text)}
                if found:
                    hits[os.path.relpath(full, os.path.dirname(top))] = found
    return hits


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    plan(sys.argv[1], sys.argv[2:])
