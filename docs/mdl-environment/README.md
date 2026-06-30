# The MDL Programming Environment (Lebling, 1980)

The **second** MDL manual -- the companion to `docs/mdl/` (*The MDL Programming Language*, Galley & Pfister). It documents what the language manual omits and defers to "Lebling (1979)": the package system (`PACKAGE`/`ENTRY`/`USE`/...), the `EDIT`or, pretty-printer (`PPRINT`/`PP`), `TRACE`, monitors, `CRITIC`, the library system (`USE-DEFER`/`USE-TOTAL`/`DBMAIN`), the compiler interface (`COMBAT`/`COMPILE`), and `GLUE`/`PDUMP`/`SUBRFY`.

- Start at [`index.md`](index.md) for the cleaned chapter split.
- `MDL_Programming_Environment.pdf` is the original scanned PDF (P. David Lebling, MIT LCS, May 1980; 142 pp).
- `MDL_Programming_Environment.md` is the raw OCR text layer (tesseract 5.3.4), one block per scanned page with `<!-- page N -->` markers.
- `tools/clean_mdl_environment.py` regenerates the cleaned Markdown from the raw OCR.

The cleaned files are still OCR-derived. The PDF is authoritative whenever a word, form, or page layout looks suspect.
