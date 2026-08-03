"""MUDCOM -- MDL source comparison and checking (env-manual ch8.1).

The original is a PDP-10 assembly program that "nonetheless understands the
syntax of MDL programs"; this is the pymdl-native program, understanding it via
the real reader.  Like the original it is not interactive: all instructions come
from the jcl line.

    python -m pymdl.mudcom [jcl...]

jcl:  file1 file2      compare (report removed / changed / inserted structures)
      /C file          check one file for MDL syntax errors     (alias MUDCHK)
      /L file          list all FUNCTIONs and GVALs in the file (alias MUDLST)
      /T               also print totals after a comparison
      /M               second pass: report FUNCTIONs calling changed
                       MACROs/MANIFESTs as changed themselves
      (atom ...)       consider those FUNCTIONs changed
      "file"           read further jcl from that file
      {file ...}       files to search for the given atoms      (alias MUDFND)

Top-level structures understood (ch8.1): <DEFINE> FUNCTIONs, <DEFMAC> MACROs,
<SETG> GVALs, <SET> LVALs, MANIFEST, ENDPACKAGE, and <MSETG X v> as
<SETG X v> + <MANIFEST X>.
"""
from __future__ import annotations

import re
import sys

from . import types as T
from .reader import Reader
from .printer import unparse

# top-level FORM head -> reported structure kind
_KINDS = {"DEFINE": "FUNCTION", "DEFMAC": "MACRO", "SETG": "GVAL",
          "SET": "LVAL", "MSETG": "GVAL", "MANIFEST": "MANIFEST",
          "ENDPACKAGE": "ENDPACKAGE"}


def scan(text):
    """Parse *text* into ([(kind, name, printed-form)...], [(line, error)...]).
    Unreadable regions are skipped to the next top-level '<' and reported."""
    structs, errors = [], []
    r = Reader(text)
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
            obj = r.read()
        except Exception as e:
            errors.append((text.count("\n", 0, start) + 1,
                           str(getattr(e, "message", e) or e)))
            nxt = text.find("\n<", start + 1)
            if nxt < 0:
                break
            r.i = nxt + 1
            continue
        if not (isinstance(obj, T.Form) and obj.length() >= 1
                and isinstance(obj.nth(1), T.Atom)):
            continue
        head = obj.nth(1).name
        kind = _KINDS.get(head)
        if kind is None:
            continue
        printed = unparse(obj)
        if head == "ENDPACKAGE":
            structs.append((kind, "", printed))
        elif head == "MANIFEST":                 # <MANIFEST A B ...>: one per atom
            for k in range(2, obj.length() + 1):
                if isinstance(obj.nth(k), T.Atom):
                    structs.append(("MANIFEST", obj.nth(k).name, printed))
        elif obj.length() >= 2 and isinstance(obj.nth(2), T.Atom):
            name = obj.nth(2).name
            structs.append((kind, name, printed))
            if head == "MSETG":                  # <MSETG X v> = SETG + MANIFEST
                structs.append(("MANIFEST", name, printed))
    return structs, errors


def _table(structs):
    return {(k, n): p for k, n, p in structs if n}


def compare(structs1, structs2, forced=()):
    """(removed, changed, inserted) lists of (kind, name), by structure identity;
    *forced* names are counted changed regardless (the (atom ...) jcl)."""
    t1, t2 = _table(structs1), _table(structs2)
    removed = sorted(k for k in t1 if k not in t2)
    inserted = sorted(k for k in t2 if k not in t1)
    changed = sorted(k for k in t1
                     if k in t2 and (t1[k] != t2[k] or k[1] in forced))
    for name in forced:                          # forced but identical/absent pairs
        for k in t1:
            if k[1] == name and k in t2 and k not in changed:
                changed.append(k)
    return removed, sorted(set(changed)), inserted


def _calls(printed, names):
    """The members of *names* that occur as atoms in the printed form."""
    toks = set(re.findall(r"[A-Z0-9?\-!\.]+", printed))
    return sorted(n for n in names if n in toks)


def _read(path):
    return open(path, encoding="latin-1").read().replace("\x00", "")


def _parse_jcl(args):
    """The MUDCOM jcl: switches, (forced atoms), {search files}, "command
    files" (their contents spliced in), and plain file names."""
    text = " ".join(args)
    sw, forced, search = set(), [], []
    # "file": splice further jcl read from that file
    while True:
        m = re.search(r'"([^"]+)"', text)
        if not m:
            break
        try:
            more = _read(m.group(1))
        except OSError:
            more = ""
        text = text[:m.start()] + " " + more.replace("\n", " ") + " " + text[m.end():]
    for m in re.finditer(r"\(([^)]*)\)", text):
        forced += m.group(1).split()
    text = re.sub(r"\([^)]*\)", " ", text)
    for m in re.finditer(r"\{([^}]*)\}", text):
        search += m.group(1).split()
    text = re.sub(r"\{[^}]*\}", " ", text)
    files = []
    for tok in text.split():
        if re.fullmatch(r"/[A-Za-z]{1,3}", tok):   # a /switch (not an absolute path)
            sw.update(c.upper() for c in tok[1:])
        else:
            files.append(tok)
    return sw, forced, search, files


def main(argv=None, out=None):
    """The MUDCOM program (also MUDCHK = /C, MUDLST = /L, MUDFND = atoms {files},
    via the alias mains below).  Returns a process exit status."""
    args = list(sys.argv[1:] if argv is None else argv)
    out = out or sys.stdout
    sw, forced, search, files = _parse_jcl(args)

    if forced and search:                        # MUDFND: find atoms in the files
        status = 1
        for path in search:
            structs, _ = scan(_read(path))
            for kind, name, _p in structs:
                if name in forced and kind in ("FUNCTION", "GVAL", "MACRO"):
                    out.write("%s %s found in %s\n" % (kind, name, path))
                    status = 0
        if status:
            out.write("nothing found\n")
        return status

    if "C" in sw:                                # MUDCHK: syntax check one file
        if not files:
            out.write("MUDCOM: /C needs a file\n")
            return 2
        _structs, errors = scan(_read(files[0]))
        for line, msg in errors:
            out.write("%s:%d: %s\n" % (files[0], line, msg))
        if not errors:
            out.write("%s: no syntax errors\n" % files[0])
        return 1 if errors else 0

    if "L" in sw:                                # MUDLST: list FUNCTIONs and GVALs
        if not files:
            out.write("MUDCOM: /L needs a file\n")
            return 2
        structs, _ = scan(_read(files[0]))
        for kind, name, _p in structs:
            if kind in ("FUNCTION", "GVAL"):
                out.write("%s %s\n" % (kind, name))
        return 0

    if len(files) < 2:
        out.write("MUDCOM: usage: file1 file2 | /C file | /L file"
                  " | (atoms) {files}\n")
        return 2
    s1, _ = scan(_read(files[0]))
    s2, _ = scan(_read(files[1]))
    removed, changed, inserted = compare(s1, s2, forced)
    changed_names = {n for _k, n in changed}

    explained = set()
    if "M" in sw:                                # propagate changed MACRO/MANIFEST
        culprit_names = {n for k, n in changed if k in ("MACRO", "MANIFEST")}
        if culprit_names:
            for kind, name, printed in s1:
                if kind != "FUNCTION" or name in changed_names:
                    continue
                hit = _calls(printed, culprit_names)
                if hit:
                    changed.append(("FUNCTION", name))
                    explained.add(("FUNCTION", name))
                    out.write("FUNCTION %s changed (calls changed %s)\n"
                              % (name, " ".join(hit)))
            changed = sorted(set(changed))

    for kind, name in removed:
        out.write("%s %s removed\n" % (kind, name))
    for kind, name in changed:
        if (kind, name) not in explained:
            out.write("%s %s changed\n" % (kind, name))
    for kind, name in inserted:
        out.write("%s %s inserted\n" % (kind, name))
    if "T" in sw:
        out.write("Totals: %d removed, %d changed, %d inserted\n"
                  % (len(removed), len(changed), len(inserted)))
    return 0


def main_mudchk(argv=None, out=None):
    return main(["/C"] + list(sys.argv[1:] if argv is None else argv), out)


def main_mudlst(argv=None, out=None):
    return main(["/L"] + list(sys.argv[1:] if argv is None else argv), out)


def main_mudfnd(argv=None, out=None):
    """MUDFND atom... {file file}: the atoms need no parens on this alias."""
    args = list(sys.argv[1:] if argv is None else argv)
    atoms = [a for a in args if not (a.startswith("{") or a.endswith("}")
                                     or a.startswith('"'))]
    rest = [a for a in args if a not in atoms]
    return main(["(" + " ".join(atoms) + ")"] + rest, out)


if __name__ == "__main__":
    sys.exit(main())
