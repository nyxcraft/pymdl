"""The MUDDLE SAV-FIXUP maintainer's add path (env-manual §4.2.1).

The era demon survives only as MIDAS assembly (mudsys/ndem.46, "MUDDLE
SAV-FIXUP MAINTAINER"); this is its add cycle reimplemented from that source
against the database formats validated elsewhere (newlf/DBMAIN, ch4.2):

  planning   scan the working directory (MUDTMP) for ``name.savNN`` /
             ``name.fixNN`` files; convert each length to blocks (1024-word
             blocks for the SAV database, 256 for FIXUP) and place it
             first-fit from the free map (page 1: a count word then
             length,,block words; allocation takes from the front of a free
             area) or, failing that, by extending the database
  update     write the content words at the allocated block and insert the
             (sixbit-fn1, info) pair -- info = blocks(7 bits at 28) |
             version(10 at 18) | block(18) -- into the 'directory' page the
             name hashes to (last non-blank sixbit character MOD the
             directory count, per newlf's LOAD-DIRECTORY), keeping the
             page's entries sorted
  bookkeeping  append a [0, SIXBIT SAV|FIXUP, plan words...] record to
             ADDED FILES, copy the source to MUDRST (the §4.2.1
             between-tape-dumps recovery), delete it from MUDTMP, and write
             the era-format SCRIPT log ("ADDING FILE ...", "DEMON FINISHED")

SAVs are processed before FIXUPs, as the demon's SPLAN ran before FPLAN.
Directory overflow (the manual's add-a-directory-and-rehash) is not
implemented -- an add that would overflow a page raises instead.
"""
from __future__ import annotations

import os
import re
import time

from . import its36

SAV_BLOCK, FIX_BLOCK = 1024, 256
_EXT = re.compile(r"\.(sav|fix)(\d{2,3})$")


def _sixbit(name: str) -> int:
    w = 0
    for k, c in enumerate(name.upper()[:6].ljust(6)):
        w |= ((ord(c) - 0o40) & 0o77) << (30 - 6 * k)
    return w


class _Db:
    def __init__(self, path: str, unit: int):
        self.path = path
        self.unit = unit
        self.ws = list(its36.decode(open(path, "rb").read()))

    def _dir_page(self, name: str) -> int:
        """The 'directory' page word-offset the name hashes to (newlf
        LOAD-DIRECTORY: the last non-blank sixbit character MOD the count)."""
        ndirs = self.ws[0]
        w = _sixbit(name)
        c = 0
        while w and not c:
            c = w & 0o77
            w >>= 6
        return self.ws[1 + (c % ndirs)] * 1024

    def alloc(self, blocks: int) -> int:
        """First-fit from the free map (page 1), from the front of the free
        area (ndem SNDIT3); else extend the database."""
        base = 1024
        cnt = self.ws[base]
        for k in range(base + 1, base + 1 + cnt):
            length, block = self.ws[k] >> 18, self.ws[k] & 0o777777
            if length >= blocks:
                self.ws[k] = ((length - blocks) << 18) | (block + blocks)
                return block
        total = -(-len(self.ws) // self.unit)          # extend at the high block
        need = (total + blocks) * self.unit
        self.ws.extend([0] * (need - len(self.ws)))
        return total

    def write_blocks(self, block: int, words) -> None:
        base = block * self.unit
        end = base + len(words)
        if end > len(self.ws):
            self.ws.extend([0] * (end - len(self.ws)))
        self.ws[base:end] = list(words)

    def insert(self, name: str, version: int, blocks: int, block: int) -> None:
        page = self._dir_page(name)
        cnt = self.ws[page]
        if cnt + 2 > 1022:
            raise OverflowError(
                "directory page full: the demon would add a directory and "
                "rehash (§4.2.1), which this add path does not implement")
        info = (blocks << 28) | (version << 18) | block
        nm = _sixbit(name)
        window = self.ws[page:page + 1024]
        entries = window[1:1 + cnt]
        pairs = [(entries[i], entries[i + 1]) for i in range(0, cnt, 2)]
        at = next((i for i, (n, _) in enumerate(pairs) if n > nm), len(pairs))
        pairs.insert(at, (nm, info))
        flat = [w for pair in pairs for w in pair]
        self.ws[page:page + 1024] = ([cnt + 2] + flat
                                     + window[1 + cnt:1024 - 2])

    def save(self) -> None:
        open(self.path, "wb").write(its36.encode(self.ws))


def _append_added(workdir: str, kind: str, plan) -> None:
    """ADDED FILES record (ndem ADFILE): a 0 word, SIXBIT SAV|FIXUP, then the
    plan words -- (sixbit-fn1, block,,version) per added 'file'."""
    path = os.path.join(workdir, "added.files")
    ws = list(its36.decode(open(path, "rb").read())) if os.path.isfile(path) else []
    ws.append(0)
    ws.append(_sixbit(kind))
    for nm, block, version in plan:
        ws.append(_sixbit(nm))
        ws.append(((block & 0o777777) << 18) | (version & 0o777777))
    open(path, "wb").write(its36.encode(ws))


def run(root: str, now=None) -> str:
    """One maintainer cycle over ``root`` (mudsav/ masters, mudtmp/ work
    directory): add every pending ``*.savNN``/``*.fixNN``.  Returns the
    script-log text (also written era-style to mudtmp/script.YYMMDD)."""
    t = time.localtime(now if now is not None else time.time())
    workdir = os.path.join(root, "mudtmp")
    rstdir = os.path.join(root, "mudrst")
    os.makedirs(rstdir, exist_ok=True)
    pending = {"sav": [], "fix": []}
    for f in sorted(os.listdir(workdir)):
        m = _EXT.search(f)
        if m and len(f[:m.start()]) <= 6:
            pending[m.group(1)].append((f, f[:m.start()].upper(),
                                        int(m.group(2))))
    lines = ["%02d%02d%02d\t" % (t.tm_year % 100, t.tm_mon, t.tm_mday), ""]
    stamp = lambda: "%02d%02d%02d" % (t.tm_hour, t.tm_min, t.tm_sec)
    lines.append("%s\tMUDDLE SAV-FIXUP MAINTAINER IN OPERATION\t" % stamp())
    for kind, dbname, unit in (("sav", "sav.file", SAV_BLOCK),
                               ("fix", "fixup.file", FIX_BLOCK)):
        if not pending[kind]:
            continue
        db = _Db(os.path.join(root, "mudsav", dbname), unit)
        plan = []
        for fname, nm, version in pending[kind]:
            src = os.path.join(workdir, fname)
            words = its36.decode(open(src, "rb").read())
            blocks = -(-len(words) // unit)
            block = db.alloc(blocks)
            db.write_blocks(block, words)
            db.insert(nm, version, blocks, block)
            plan.append((nm, block, version))
            lines.append("%s\tADDING FILE\t%s\t%s%d\t"
                         % (stamp(), nm, kind.upper()
                            if kind == "sav" else "FIX", version))
            # §4.2.1: 'files' added between tape dumps are copied to MUDRST
            os.replace(src, os.path.join(rstdir, fname))
        db.save()
        _append_added(workdir, "SAV" if kind == "sav" else "FIXUP", plan)
    lines.append("%s\tDEMON FINISHED\t" % stamp())
    text = "\r\n".join(lines) + "\r\n"
    script = os.path.join(
        workdir, "script.%02d%02d%02d" % (t.tm_year % 100, t.tm_mon, t.tm_mday))
    # itstar text convention: a plain LF byte decodes as CR+LF (its36)
    open(script, "wb").write(text.replace("\r\n", "\n").encode("latin-1"))
    return text


def main(argv=None) -> int:
    import sys
    args = list(sys.argv[1:] if argv is None else argv)
    if not args:
        print("usage: python -m pymdl.ndem <root with mudsav/ and mudtmp/>")
        return 2
    print(run(args[0]).replace("\r", ""), end="")
    return 0


if __name__ == "__main__":
    import sys
    sys.exit(main())
