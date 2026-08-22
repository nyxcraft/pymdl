"""Summarise an errsweep run: one row per DIFFERING form, grouped by SUBR.

    bash runsweep.sh                       # 33 batches -> sweep-results.txt
    python3 tools/oracle/errtable.py sweep-results.txt

Prints a markdown table ready to paste into
docs/reports/2026-08-16-error-banner-reference.md, and a tally of how many
forms in each batch could not be read -- a batch whose era side reports
ATTEMPT-TO-DEFER-UNDEFERABLE-INTERRUPT, or whose pymdl listener died on a
crash, has to be re-run rather than believed.
"""
import re
import sys

_FORM = re.compile(r"^FORM  (.*)$")
_ERA = re.compile(r"^  era   (.*)$")
_PYM = re.compile(r"^  pymdl (.*)$")


def rows(text):
    form = era = None
    for line in text.splitlines():
        m = _FORM.match(line)
        if m:
            form, era = m.group(1), None
            continue
        m = _ERA.match(line)
        if m:
            era = m.group(1)
            continue
        m = _PYM.match(line)
        if m and form is not None:
            yield form, era, m.group(1)
            form = era = None
    if form is not None:                       # pymdl side missing: it died
        yield form, era, "(no answer -- listener died?)"


_MARK = re.compile(r'^VALUE\s*(?:"@@\d+@@"|">\$)\s*')


def same_value(era, pym):
    """True when both sides answered the same VALUE -- the marker echo differs
    between the two listeners, so compare what follows it."""
    if not (era or "").startswith("VALUE") or not (pym or "").startswith("VALUE"):
        return False
    return _MARK.sub("", era).strip() == _MARK.sub("", pym).strip()


def subr_of(form):
    m = re.match(r"^<([^ >]+)", form)
    return m.group(1) if m else "?"


if __name__ == "__main__":
    text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
    seen, bad_batches = {}, []
    for batch in text.split("===== ")[1:]:
        name = batch.split("\n", 1)[0]
        if "UNDEFERABLE-INTERRUPT" in batch:
            bad_batches.append(name)
        for form, era, pym in rows(batch):
            if same_value(era, pym):           # both answered, and the same
                continue
            seen.setdefault(subr_of(form), []).append((form, era, pym))
    print("| form | MDL 55 | pymdl |")
    print("|---|---|---|")
    for who in sorted(seen):
        for form, era, pym in seen[who]:
            era = (era or "?").replace("|", "\\|")[:70]
            pym = (pym or "?").replace("|", "\\|")[:70]
            print("| `%s` | `%s` | `%s` |" % (form, era, pym))
    print("\n%d SUBRs, %d differing forms" %
          (len(seen), sum(len(v) for v in seen.values())))
    if bad_batches:
        print("RE-RUN (era went into the undeferable-interrupt state): %s"
              % ", ".join(bad_batches))
