"""Harvest the project's measured discoveries into docs/pymdl/harvest.md (PLAN.md, decision 6).

    python tools/book_harvest.py

The book records what this project found about MDL that the manuals do not
say.  Those findings are scattered where they were made: "MDL 55, measured
..." comments in src/, tests whose docstrings state an era measurement, the
tools' docstrings, compil/CHANGES.md, and commit messages.  This gathers
them into one working file, each with its location and a first guess at the
manual chapter it belongs to (by keyword), so that when a chapter is drafted
its Found-along-the-way boxes and Appendix E's rows are a matter of
selection, not rediscovery.

The output is a WORKING FILE: regenerated wholesale, hand-tagging goes in the
chapters, not here.  Comment lines are joined into paragraphs around each
hit so the finding reads whole.
"""

import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "docs", "pymdl", "harvest.md")

_HIT = re.compile(
    r"(MDL 55|MDL 105|the 55|the 105|measured|on the era|on apsim|ecomp\.55save"
    r"|era answers|the era does)",
    re.I,
)
_DATE = re.compile(r"20\d\d-\d\d-\d\d")

# keyword -> book chapter (the manual chapter it descends from)
TAGS = [
    (
        r"\bREMOVE\b|\bINSERT\b|OBLIST|\bBLOCK\b|trailer|PACKAGE|ENTRY\b|\bUSE\b",
        "18 lexical blocking (M15/E2)",
    ),
    (
        r"FLOAD|INCHAN|READCHR|NEXTCHR|CHANNEL|\bOPEN\b|SAVE\b|RESTORE|GC-DUMP|filespec|SNAME",
        "14 input/output (M11)",
    ),
    (r"PUTREST|\bREST\b|\bNTH\b|\bPUT\b|SUBSTRUC|MEMQ|LENGTH|cons", "10 structured objects (M7)"),
    (r"\bAND\b|\bOR\b|\bCOND\b|FALSE", "11 truth (M8)"),
    (r"DECL|SPECIAL|MANIFEST", "17 declarations (M14)"),
    (r"ERROR|ERRET|FRAME|LISTEN|UNWIND|RETRY", "19 errors, frames (M16)"),
    (r"READ-TABLE|%%|read macro|DEFMAC|EXPAND", "20 macro-operations (M17)"),
    (r"PURIF|PURE\?|PUREQ|BLOAT|\bGC\b|garbage", "24 storage management (M22)"),
    (r"WORD\b|BITS|GETBITS|PUTBITS|FLOAT|f36", "21 machine words and bits (M18)"),
    (r"PROCESS|RESUME|coroutine|INTERRUPT|HANDLER|IPC", "22-23 coroutines, interrupts (M20-21)"),
    (r"RSUBR|PCODE|fixup|GLUE|NBIN|FBIN", "33 compiled programs (M19)"),
    (r"compil|codgen|symana|BOOL-AN|oracle|COMPILE", "34 the compilers (E5)"),
    (r"assembl|TITLE|ATOSQ|WOFCH|POPWR2|CODING", "35 the assembler (E7)"),
    (r"emulat|PDP-10|\.CALL|marshal|squoze|SQUOTA|type code", "36 the PDP-10 inside"),
    (r"LIBMUD|LUP\b|NLIB|library|DATIME|TIMFCN|pymac", "30 the library system (E4)"),
    (r"ATOM|GVAL|LVAL|SETG|\bSET\b", "07 values of atoms (M4)"),
    (r"TYPE\b|PRIMTYPE|NEWTYPE|CHTYPE", "09 data types (M6)"),
    (r"PRINT|PRIN1|PRINC|UNPARSE|radix|PNAME", "05 read, evaluate, print (M2)"),
]


def tag(text):
    for pat, name in TAGS:
        if re.search(pat, text):
            return name
    return "(untagged)"


def comment_paragraphs(path):
    """Contiguous comment/docstring line runs in a Python file, with their first line number."""
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    paras, cur, start = [], [], None
    for i, ln in enumerate(lines, 1):
        s = ln.strip()
        if s.startswith("#"):
            body = s.lstrip("#").strip()
            if cur is None or not cur:
                start = i
            cur.append(body)
        elif cur and s and not s.startswith("#"):
            paras.append((start, " ".join(cur)))
            cur = []
        elif not s and cur:
            paras.append((start, " ".join(cur)))
            cur = []
    if cur:
        paras.append((start, " ".join(cur)))
    return paras


def mud_paragraphs(path):
    text = open(path, encoding="latin-1", errors="replace").read()
    out = []
    for m in re.finditer(r'(?s)(?:;\s*)?"(.*?)"', text[:20000]):
        if _HIT.search(m.group(1)):
            out.append((text.count("\n", 0, m.start()) + 1, " ".join(m.group(1).split())))
    return out


def docstrings(path):
    """Module- and function-level docstrings of a Python file that mention a measurement."""
    import ast

    try:
        tree = ast.parse(open(path, encoding="utf-8", errors="replace").read())
    except SyntaxError:
        return []
    out = []
    defs = (ast.FunctionDef, ast.ClassDef)
    for node in [tree] + [n for n in ast.walk(tree) if isinstance(n, defs)]:
        d = ast.get_docstring(node, clean=True)
        if d and _HIT.search(d):
            out.append((getattr(node, "lineno", 1), " ".join(d.split())))
    return out


def changes_sections():
    p = os.path.join(ROOT, "src", "pymdl", "mdl", "compil", "CHANGES.md")
    text = open(p, encoding="utf-8").read()
    out = []
    for m in re.finditer(r"^(#{2,3}) (.+)$", text, re.M):
        nxt = text.find("\n#", m.end())
        body = text[m.end() : nxt if nxt > 0 else len(text)]
        first = " ".join(body.strip().split())[:400]
        out.append((text.count("\n", 0, m.start()) + 1, m.group(2), first))
    return out


def commits():
    r = subprocess.run(
        ["git", "log", "--format=%h%x09%ad%x09%s", "--date=short"],
        cwd=ROOT,
        capture_output=True,
        text=True,
    )
    out = []
    for ln in r.stdout.splitlines():
        h, d, s = ln.split("\t", 2)
        if re.search(r"measured|MDL 55|the 55\b|on the era|apsim", s, re.I):
            out.append((h, d, s))
    return out


def main():
    rows = []
    for base in ("src", "tests", "tools"):
        for dp, _, fs in os.walk(os.path.join(ROOT, base)):
            for f in sorted(fs):
                p = os.path.join(dp, f)
                rel = os.path.relpath(p, ROOT)
                if f.endswith(".py"):
                    for ln, para in comment_paragraphs(p):
                        if _HIT.search(para) and _DATE.search(para):
                            rows.append((rel, ln, para))
                    for ln, d in docstrings(p):
                        if _DATE.search(d) or "MDL 55" in d:
                            rows.append((rel, ln, d))
                elif f.endswith(".mud"):
                    for ln, para in mud_paragraphs(p):
                        rows.append((rel, ln, para))
    lines = [
        "<!-- WORKING FILE, regenerated by tools/book_harvest.py;"
        " tag by hand in the chapters, not here -->",
        "# Harvest: what the project measured that the manuals do not say",
        "",
        "%d hits in code comments and docstrings, %d CHANGES.md sections, %d commits."
        % (len(rows), 0, 0),
        "Each hit: where, the paragraph, a keyword guess at the chapter it belongs to.",
        "",
        "## Code comments and docstrings",
        "",
    ]
    by_tag = {}
    for rel, ln, para in rows:
        by_tag.setdefault(tag(para), []).append((rel, ln, para))
    for t in sorted(by_tag):
        lines.append("### %s" % t)
        lines.append("")
        for rel, ln, para in by_tag[t]:
            lines.append("- `%s:%d` -- %s" % (rel, ln, para[:900]))
        lines.append("")
    cs = changes_sections()
    lines += ["## compil/CHANGES.md sections", ""]
    for ln, title, first in cs:
        lines.append("- `compil/CHANGES.md:%d` **%s** -- %s" % (ln, title, first))
    lines.append("")
    cm = commits()
    lines += ["## Commits that record a measurement", ""]
    for h, d, s in cm:
        lines.append("- %s %s %s" % (d, h, s))
    lines[3] = "%d hits in code comments and docstrings, %d CHANGES.md sections, %d commits." % (
        len(rows),
        len(cs),
        len(cm),
    )
    open(OUT, "w", encoding="utf-8").write("\n".join(lines) + "\n")
    print(
        "wrote %s: %d hits, %d sections, %d commits"
        % (os.path.relpath(OUT, ROOT), len(rows), len(cs), len(cm))
    )


if __name__ == "__main__":
    sys.exit(main())
