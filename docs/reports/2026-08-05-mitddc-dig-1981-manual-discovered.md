# The MITDDC zork-1977-07 dig — and the 1981 MDL manual found in an archive

**Date:** 2026-08-05

## Four Zork save images, ordered

github.com/MITDDC/zork-1977-07 held two madadv.save specimens our tree
lacked.  With the two already recovered, the four order cleanly (all
release 54, read via `pymdl/mdlsave.py`):

| specimen | atoms | oblists | type 89 | markers |
|---|---|---|---|---|
| 9006255 | 957 | 25 | ADV | thief, glacier |
| 9005183 | 966 | 25 | ADV | thief, glacier |
| 9005143 (July 1, 1977) | 1,220 | 25 | ADV | thief, glacier |
| MITDDC/zork (last dump) | 1,608 | 16 | **ROOM** | + volcano (BLOC), balloon, DIAGNOSE |

The last image's in-world note "This version created December 12." is
therefore **December 1977** — it postdates July 1977 and carries the
ROOM-type rework (type 89 renamed from ADV), the volcano region, and the
balloon.  (The tests/data fixture docstring is corrected accordingly.)
Downloads placed in the tree: `madman/madadv.save.9005143` (the true
July 1, 1977 file per tree.txt) and `9006255/madman/`.

## ar2.tv: recovery verified, and the right tool found

The raw archive survives at `src/taa/ar2.tv` beside the expanded
`ar2.tv/` directory.  ITS ARC archives are readable with Lars
Brinkhoff's `itsarc` (`~/its/tools/dasm/itsarc.c`, now built) — the era
format itself is defined in `~/its/src/syseng/arcdev.71` (UFD-style:
5-word filename blocks, `ARC!!!` old / `ARC1!!` new magic).  Extracting
the raw archive and comparing all 18 members against the expanded
directory: **content-identical** (six differ only in last-word padding
conventions).  The June 1977 recovery — including `zork.3`, the TS ZORK
launcher ("TITLE TRIVIA startup") — was already complete and is now
verified against the second surviving copy.

## The big find: MUDMAN;ARC MANUAL is the May 1981 language manual

`mudman/arc.manual` (in five dumps) is itself an ARC archive — and its
members are **the complete source text of "The MDL Programming
Language", May 1981 revision**: front matter, chapters 1–24, appendixes
1–5, references, and both indexes.  This is *later* than the 1979
edition the project audited, and its front matter says changes from the
previous edition are marked in the margin — they are, with `||` bars.

All **651 marked lines** (142 change runs) are extracted to
`docs/reports/2026-08-05-mdl-1981-manual-changebars.txt` — the official
1979→1981 revision list, ready to audit against pymdl.  First looks:
`FILE-EXISTS?` (new §11.2.4 — already implemented), the FIX-APPLYTYPE
note (§7.1.6), large marked regions in ch6 (NEWTYPE), ch14 (DECLs), and
ch21 (interrupts).

Extraction recipe: `itsarc -x mudman/arc.manual` (any of the five
copies; 7005458's is the latest, cleaned 1981-07-21).

## Corpus ARC inventory (23 archives)

`arc.manual` ×5, `muddle/ar1.useful` ×3, `muddle/locks.page` ×3,
`mudsys/arc.batch` ×2, `ncompi/arc.record` ×2, `madman/madasy.@lrec`
×3, `madman/tv.file`, `muddle/losing.page`, `compil/compil.@lrec`,
`muddle/comp.envr` — all now openable.

## mudman first reads (audit continues)

- `muddle.recent` — the interpreter release log: MUDDLE 55 dated
  **21 November 1978**; LSH/ROT added March 1979; FILE-EXISTS?
  introduced with rationale; "unknown devices behave like DSK".
- `maps.info` — the pure-mapping system paper ("as of MUDDLE version
  53"), corroborating the ch4.2 work.
- `dfl.info` — DFL/UNLINK/RDFL/UN-DFL semantics (TAA, 9/11/77).

## Follow-on work

- Review the 142 change-bar runs against pymdl (the 1981 deltas).
- Read the remaining mudman docs: mudtab.info, monitr.info, mend.info,
  fscan.info, case.info, ncomba.info, itime.doc, the .recent family.
- Open the other corpus archives (ar1.useful, arc.batch, madasy.@lrec).
