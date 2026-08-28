# The MDL Programming Environment (Lebling, 1980)

The **second** MDL manual -- the companion to `docs/mdl/` (*The MDL Programming Language*, Galley & Pfister). It documents what the language manual omits and defers to "Lebling (1979)": the package system (`PACKAGE`/`ENTRY`/`USE`/...), the `EDIT`or, pretty-printer (`PPRINT`/`PP`), `TRACE`, monitors, `CRITIC`, the library system (`USE-DEFER`/`USE-TOTAL`/`DBMAIN`), the compiler interface (`COMBAT`/`COMPILE`), and `GLUE`/`PDUMP`/`SUBRFY`.

- Start at [`index.md`](index.md) for the cleaned chapter split.
- `MDL_Programming_Environment.pdf` is the original scanned PDF (P. David Lebling, MIT LCS, May 1980; 142 pp).
- `MDL_Programming_Environment.md` is the raw OCR text layer (tesseract 5.3.4), one block per scanned page with `<!-- page N -->` markers.
- `tools/clean_mdl_environment.py` regenerates the cleaned Markdown from the raw OCR.

The cleaned files are still OCR-derived. The PDF is authoritative whenever a word, form, or page layout looks suspect.

## Transcription and correction conventions

- **OCR restoration is silent.** Fixing what the scanner misread -- `Mnt.` to
  `MDL`, `tG` to `^G`, dropped punctuation -- restores the print and carries no
  annotation.  The raw OCR stays in `MDL_Programming_Environment.md`, and the
  per-chapter `.orig` intermediates were removed once the cleaning was
  verified against the page images (two mis-restorations found and fixed in
  that pass: ch05 had flattened the print's "you must `^G` the compilation"
  into "run", and ch06 had turned "a creator of TEMPLATEs" into "a
  generator").
- **Content corrections are visible.** Anywhere the text is changed to say
  something the PRINT does not say -- correcting the manual's own error,
  noting a divergence -- mark it inline as ~~original text~~ followed by the
  correction, or add a separate note box explaining what was changed and why.
  `09-print-index.md` is the one wholesale reconstruction, and it says so in
  its own header.
