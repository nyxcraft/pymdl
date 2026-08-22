"""The MUDDLE SAV-FIXUP maintainer demon (env-manual §4.2.1).

The era demon survives only as MIDAS assembly (mudsys/ndem.46, "MUDDLE
SAV-FIXUP MAINTAINER"); this is its cycle reimplemented from that source
against the database formats validated elsewhere (newlf/DBMAIN, ch4.2):

  delete     if ``DELETE FIXUPS`` / ``DELETE SAVS`` exist on the working
             directory (mudtmp/delete.fixups, mudtmp/delete.savs -- ASCII,
             one "fn1 fn2" per line, e.g. "INCON SAV53"), remove each named
             'file' from its database: compact the (sixbit-fn1, info) pair
             out of its hashed 'directory' page and return the blocks to the
             free map, coalescing with an adjacent free area when one ends
             or begins exactly there (ndem UPDFRE); requests for 'files' not
             in the data base are ignored.  FIXUPs first, then SAVs, as the
             demon's DREOPN ran before FREOPN.
  planning   scan the working directory for ``name.savNN`` / ``name.fixNN``
             files; convert each length to blocks (1024-word blocks for the
             SAV database, 256 for FIXUP) and place it first-fit from the
             free map (page 1: a count word then length,,block words;
             allocation takes from the front of a free area) or, failing
             that, by extending the database
  update     write the content words at the allocated block and insert the
             (sixbit-fn1, info) pair -- info = blocks(7 bits at 28) |
             version(10 at 18) | block(18) -- into the 'directory' page the
             name hashes to (last non-blank sixbit character MOD the
             directory count, per newlf's LOAD-DIRECTORY), keeping the
             page's entries sorted.  If the page overflows, a directory is
             ADDED (ndem ADDIR): the count goes up by one, every 'file' is
             rehashed into freshly-built directories, each sorted (the TECO
             sort) and written to new pages extending the file; the old
             directory pages are left for the salvager to reclaim.
  salvage    recompute the free map from directory truth (ndem SALV): mark
             the header page, the free-map page, every 'directory' page and
             every block a directory entry covers in a bit vector; the
             unmarked runs BECOME the free map.  Storage lost to crashes or
             demon holes -- including pages orphaned by a directory rehash
             -- is reclaimed.
  bookkeeping  append a [0, SIXBIT SAV|FIXUP, plan words...] record to
             ADDED FILES, copy the source to MUDRST (the §4.2.1
             between-tape-dumps recovery), delete it from MUDTMP, and write
             the era-format SCRIPT log ("ADDING FILE ...", "DELETING FILE
             ...", "ADDING DIRECTORY", "DEMON FINISHED")

SAVs are added before FIXUPs, as the demon's SPLAN ran before FPLAN.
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


def _version_of(fn2: str) -> int:
    """The release number in a second name like SAV53 / FIX103."""
    m = re.search(r"(\d+)$", fn2)
    return int(m.group(1)) if m else -1


class _Db:
    def __init__(self, path: str, unit: int):
        self.path = path
        self.unit = unit
        self.ws = list(its36.decode(open(path, "rb").read()))

    # -- structure ----------------------------------------------------------
    @property
    def ndirs(self) -> int:
        return self.ws[0]

    def dir_pages(self):
        return [self.ws[1 + i] for i in range(self.ndirs)]

    def _hash(self, name: str) -> int:
        """newlf LOAD-DIRECTORY: the last non-blank sixbit character MOD the
        directory count."""
        w = _sixbit(name)
        c = 0
        while w and not c:
            c = w & 0o77
            w >>= 6
        return c % self.ndirs

    def _dir_page(self, name: str) -> int:
        return self.ws[1 + self._hash(name)] * 1024

    def _pairs(self, page: int):
        cnt = self.ws[page]
        e = self.ws[page + 1:page + 1 + cnt]
        return [(e[i], e[i + 1]) for i in range(0, cnt, 2)]

    def _write_dir(self, page: int, pairs) -> None:
        flat = [w for pair in pairs for w in pair]
        self.ws[page:page + 1024] = ([len(flat)] + flat
                                     + [0] * (1023 - len(flat)))

    # -- free map (page 1) --------------------------------------------------
    def alloc(self, blocks: int) -> int:
        """First-fit from the free map, from the front of the free area (ndem
        SNDIT3); else extend the database."""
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

    def free_insert(self, block: int, blocks: int) -> None:
        """Return ``blocks`` at ``block`` to the free map, coalescing with an
        adjacent free area (ndem UPDFRE): extend an entry backward when it
        starts exactly where the freed range ends, forward when it ends
        exactly where the freed range begins; else a fresh entry."""
        base = 1024
        cnt = self.ws[base]
        end = block + blocks
        for k in range(base + 1, base + 1 + cnt):
            length, start = self.ws[k] >> 18, self.ws[k] & 0o777777
            if start == end:                           # tack onto this block
                self.ws[k] = ((length + blocks) << 18) | block
                return
            if start + length == block:                # continue this slot
                self.ws[k] = ((length + blocks) << 18) | start
                return
        if cnt + 1 > 1023:
            raise OverflowError("NO ROOM IN FREE STORAGE TABLE")
        self.ws[base + 1 + cnt] = (blocks << 18) | block
        self.ws[base] = cnt + 1

    # -- add ----------------------------------------------------------------
    def write_blocks(self, block: int, words) -> None:
        base = block * self.unit
        end = base + len(words)
        if end > len(self.ws):
            self.ws.extend([0] * (end - len(self.ws)))
        self.ws[base:end] = list(words)

    def insert(self, name: str, version: int, blocks: int, block: int,
               log=None) -> None:
        while True:
            page = self._dir_page(name)
            cnt = self.ws[page]
            if cnt + 2 <= 1022:
                break
            self.add_directory(log)                    # ndem DIRFIL -> ADDIR
        info = (blocks << 28) | (version << 18) | block
        nm = _sixbit(name)
        pairs = self._pairs(page)
        at = next((i for i, (n, _) in enumerate(pairs) if n > nm), len(pairs))
        pairs.insert(at, (nm, info))
        self._write_dir(page, pairs)

    # -- delete (ndem DELFIL/DELUPD) -----------------------------------------
    def delete(self, name: str, version: int) -> bool:
        """Remove 'file' name/version: compact its pair out of the hashed
        directory page and return its blocks to the free map.  False when it
        isn't in the data base (the demon ignores such requests)."""
        page = self._dir_page(name)
        nm = _sixbit(name)
        pairs = self._pairs(page)
        for i, (n, info) in enumerate(pairs):
            if n == nm and (version < 0 or ((info >> 18) & 0o1777) == version):
                del pairs[i]
                self._write_dir(page, pairs)
                self.free_insert(info & 0o777777, (info >> 28) & 0o177)
                return True
        return False

    # -- directory rehash (ndem ADDIR) ---------------------------------------
    def add_directory(self, log=None) -> None:
        """A 'directory' overflowed: add one and recreate them ALL -- every
        'file' rehashes against the new count, each new directory is sorted
        (the TECO sort) and written to fresh pages extending the file; the
        old pages are left for the salvager."""
        if log is not None:
            log("ADDING DIRECTORY")
        old = self.dir_pages()
        self.ws[0] += 1
        n = self.ws[0]
        buckets = [[] for _ in range(n)]
        for p in old:
            for nm, info in self._pairs(p * 1024):
                w, c = nm, 0
                while w and not c:
                    c = w & 0o77
                    w >>= 6
                buckets[c % n].append((nm, info))
        first = -(-len(self.ws) // 1024)               # extend at the file end
        self.ws.extend([0] * ((first + n) * 1024 - len(self.ws)))
        for i, b in enumerate(buckets):
            if 2 * len(b) > 1022:
                raise OverflowError("DIRECTORY REHASHING FAILED")
            self.ws[1 + i] = first + i
            self._write_dir((first + i) * 1024, sorted(b))
        for i in range(n, 1023):                       # stale header slots
            if 1 + i < 1024:
                self.ws[1 + i] = 0

    # -- salvage (ndem SALV) --------------------------------------------------
    def salvage(self) -> None:
        """Recompute the free map from directory truth: mark the header page,
        the free-map page, every directory page and every block covered by a
        directory entry; the unmarked runs become the free map."""
        per_page = 1024 // self.unit                   # blocks per page
        total = -(-len(self.ws) // self.unit)
        used = bytearray(total)

        def mark_page(p):
            for b in range(p * per_page, min((p + 1) * per_page, total)):
                used[b] = 1

        mark_page(0)
        mark_page(1)
        for p in self.dir_pages():
            mark_page(p)
            for _, info in self._pairs(p * 1024):
                block, ln = info & 0o777777, (info >> 28) & 0o177
                for b in range(block, min(block + ln, total)):
                    used[b] = 1
        entries = []
        run_start, run_len = 0, 0
        for b in range(total):
            if used[b]:
                if run_len:
                    entries.append((run_len << 18) | run_start)
                run_start, run_len = b + 1, 0
            else:
                if not run_len:
                    run_start = b
                run_len += 1
        if run_len:
            entries.append((run_len << 18) | run_start)
        if len(entries) > 1023:
            raise OverflowError("FREE STORAGE BLOCK OVERFLOW")
        self.ws[1024:2048] = ([len(entries)] + entries
                              + [0] * (1023 - len(entries)))

    def save(self) -> None:
        open(self.path, "wb").write(its36.encode(self.ws))


def create(path: str, ndirs: int = 1) -> str:
    """Write an EMPTY pure-mapping database (§4.2.5's structure).

    The era never needed this: a site's SAV and FIXUP files already existed,
    and the demon only ever added to them.  pymdl needs it to BUILD one --
    compile, purify, dump, let the demon add, read back -- instead of copying
    25 MB of somebody's 1976 library to have somewhere to put two blocks.

    The layout is the reader's own, and the two granularities are the thing to
    get right: page 0 holds the directory count and the page number of each
    'directory', page 1 is the free map, and the 'directories' follow -- all in
    1024-word pages, whatever the data unit is (1024 for SAV, 256 for FIXUP).
    An empty free map is correct rather than lazy: alloc() falls through to
    extending at the high block, which is where a fresh database should grow.
    """
    pages = 2 + ndirs
    ws = [0] * (pages * 1024)
    ws[0] = ndirs
    for i in range(ndirs):
        ws[1 + i] = 2 + i                    # the i'th 'directory' page
    ws[1024] = 0                             # free map: no free areas yet
    with open(path, "wb") as fh:
        fh.write(its36.encode(ws))
    return path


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


def _delete_requests(path: str):
    """Parse an era delete file: ASCII, "filename1 SPACE filename2 CRLF" per
    line (§4.2.1); blank lines skipped, short lines are bad format."""
    out = []
    for line in open(path, encoding="latin-1").read().splitlines():
        names = line.split()
        if not names:
            continue
        if len(names) != 2:
            raise ValueError("DELETE FILE IN BAD FORMAT")
        out.append((names[0].upper(), names[1].upper()))
    return out


def run(root: str, now=None) -> str:
    """One maintainer cycle over ``root`` (mudsav/ masters, mudtmp/ work
    directory): the delete pass (mudtmp/delete.fixups, delete.savs), the
    plan/update pass over every pending ``*.savNN``/``*.fixNN``, and the
    salvage pass.  Returns the script-log text (also written era-style to
    mudtmp/script.YYMMDD)."""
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
    log = lambda msg: lines.append("%s\t%s" % (stamp(), msg))
    log("MUDDLE SAV-FIXUP MAINTAINER IN OPERATION\t")

    dbs = {"sav": ("sav.file", SAV_BLOCK), "fix": ("fixup.file", FIX_BLOCK)}

    # the delete pass: FIXUPs first, then SAVs (ndem DREOPN before FREOPN)
    for kind, delname in (("fix", "delete.fixups"), ("sav", "delete.savs")):
        dpath = os.path.join(workdir, delname)
        if not os.path.isfile(dpath):
            continue
        dbname, unit = dbs[kind]
        db = _Db(os.path.join(root, "mudsav", dbname), unit)
        try:
            requests = _delete_requests(dpath)
        except ValueError:
            log("DELETE FILE IN BAD FORMAT\t")
            requests = []
        for fn1, fn2 in requests:
            if db.delete(fn1, _version_of(fn2)):
                log("DELETING FILE\t%s\t%s\t" % (fn1, fn2))
            # a request for a 'file' not in the data base is ignored (§4.2.1)
        db.save()
        os.remove(dpath)

    # the plan/update pass: SAVs before FIXUPs (SPLAN before FPLAN)
    for kind in ("sav", "fix"):
        if not pending[kind]:
            continue
        dbname, unit = dbs[kind]
        db = _Db(os.path.join(root, "mudsav", dbname), unit)
        plan = []
        for fname, nm, version in pending[kind]:
            src = os.path.join(workdir, fname)
            words = its36.decode(open(src, "rb").read())
            blocks = -(-len(words) // unit)
            block = db.alloc(blocks)
            db.write_blocks(block, words)
            db.insert(nm, version, blocks, block,
                      log=lambda m: log(m + "\t"))
            plan.append((nm, block, version))
            log("ADDING FILE\t%s\t%s%d\t"
                % (nm, "SAV" if kind == "sav" else "FIX", version))
            # §4.2.1: 'files' added between tape dumps are copied to MUDRST
            os.replace(src, os.path.join(rstdir, fname))
        db.save()
        _append_added(workdir, "SAV" if kind == "sav" else "FIXUP", plan)

    # the salvage pass: reclaim storage lost to crashes/holes (ndem SALV)
    for kind in ("sav", "fix"):
        dbname, unit = dbs[kind]
        path = os.path.join(root, "mudsav", dbname)
        if os.path.isfile(path):
            db = _Db(path, unit)
            db.salvage()
            db.save()

    log("DEMON FINISHED\t")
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
