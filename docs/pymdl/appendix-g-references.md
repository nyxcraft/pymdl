# Appendix G. References and provenance

*Hand-written.  Where this book's text came from, where pymdl's vendored era
material came from, and how to check either.*

## G.1. The two manuals

This book reproduces two documents.  Both are academic work published by MIT's
Laboratory for Computer Science, and both are reproduced here in full rather
than summarised, as the introduction says.

**S. W. Galley and Greg Pfister, *The MDL Programming Language*.  MIT
Laboratory for Computer Science, 1979.**  Twenty-four chapters and nine
appendices, covering release 55 (ITS) and release 105 (Tenex/Tops-20).  This is
Part II of this book, chapters 4 through 26, one chapter per manual chapter.
The vendored Markdown transcription is `docs/mdl/`, converted from
`https://github.com/taradinoc/mdl-docs` (vendored 2026-06-27).

**P. David Lebling, *The MDL Programming Environment*.  MIT Laboratory for
Computer Science, May 1980, 142 pages.**  The companion manual, documenting
everything the language manual defers to "Lebling (1979)": the package system,
the editor, the pretty-printer, `TRACE` and the monitors, `CRITIC`, the library
system, the compiler interface, and `GLUE`/`PDUMP`/`SUBRFY`.  This is Part III,
chapters 27 through 32, plus chapters 34 and 35.  The vendored transcription is
`docs/mdl-environment/`.

The second manual's provenance needs a sentence more, because its transcription
is less certain than the first's.  It survives as a scanned PDF; the Markdown in
`docs/mdl-environment/` began as an OCR pass over that scan and was then audited
page by page against it, an audit completed 2026-08-28.  The PDF,
`MDL_Programming_Environment.pdf`, is kept beside the text and is authoritative
whenever a word, a form or a page layout looks suspect.  The raw OCR layer and
the script that cleaned it have since been retired, because the audit left the
chapter files better than rerunning that pipeline produced; the chapters are now
the text itself, maintained by hand, and a future re-transcription should start
from a fresh scan of the PDF rather than from the old layer.  (Both retired files
remain in git history.)  That directory's README states the transcription
conventions: OCR restoration is silent, but a correction to something the manual
actually said is marked.

Both manuals are also cited in the introduction, which is where a reader meets
them first.  Within the chapters, quotations are unmarked: Part II's chapters
**are** the manual's chapters, and the material this book adds is set off in
boxes labelled **Found along the way**, **Measured, MDL 55**, or **pymdl's own**.

### Works the manuals themselves cite

- **Moon, David A.  *MacLisp Reference Manual*.  MIT, 1974.**  Cited throughout
  the language manual for Lisp comparisons -- the `ATOM` `T`, "pure Lisp", and
  the origin of the word "special" for the control stack.
- **Lebling, P. David, 1979.**  The language manual's forward reference to the
  environment manual above, made repeatedly and never resolved in that volume.
  Chapters 27 through 32 are where it lands.

## G.2. The era material pymdl vendors

pymdl ships a quantity of MIT's own MDL source, because running the era's
programs is the point.  Every vendored file is recorded in
`src/pymdl/mdl/MANIFEST.tsv`, which has one row per file with five columns:

| column | meaning |
|---|---|
| `file` | the path under `src/pymdl/mdl/` |
| `provenance` | the archive path it came from |
| `era-date` | the file's own date from the archive |
| `sha1-12` | the first twelve hex digits of its SHA-1 |
| `note` | anything else worth saying, such as "extracted from a longer file" |

There are 116 vendored files, in these groups:

| directory | files | what |
|---|---|---|
| `compil/` | 60 | MIT's MDL compiler, in source | 
| `mudbug/` | 37 | the debugger, the library tools, `NEWLF` and its kin |
| `mprog/` | 7 | assorted MDL programs, including `SQUOZE` |
| `libmud/` | 7 | the package and library system: `NPCK`, `NL`, `NLIB`, `NLUP` |
| `mudsav/` | 2 | save-file machinery |
| loose files | 3 | `MAT`, `MATXGP`, `INQUIRE` |

The manifest is generated and checked by `tools/mdl_manifest.py`; `--check`
verifies that every file still hashes to what the manifest records, which is how
an accidental edit to vendored material is caught.

The archive directory numbers in the `provenance` column -- `9006255`,
`7005458`, `2100099` and the rest -- are the MIT tape and dump identifiers in
the `mdl-1971-1987` collection.  They matter because several of these files
exist in more than one copy with different contents, and chapter 38 has what
that costs: nine of the ten copies of one file on the tape have rotted, and the
tenth is intact.  Chapter 34's box on `symana.mud` is the same problem in the
compiler: two of its analyzers carry bugs their sibling copies lack.

### Changes to vendored material

The standing rule is that vendored era material is read, not edited.  The one
exception is the compiler, where era bugs are **fixed** rather than preserved as
data, because the compiler has to work for chapters 33 and 34 to exist.  Every
such change is recorded in `src/pymdl/mdl/compil/CHANGES.md`, with the diff and
the reason, and the manifest records the current hash.  A reader who wants MIT's
file exactly as the tape has it should take the archive path from the manifest
and read that.

## G.3. Checking this book

Everything in Part II and most of Part III is checkable by running it.

- **The examples are tests.**  Every fenced ` ```mdl ` block in
  `docs/pymdl/*.md` is executed against a fresh interpreter by
  `tests/test_book_examples.py`, and an answer written after `⇒` must match.  A
  block marked ` ```mdl-x ` is shown but not run -- transcripts of a terminal
  dialogue, code that needs a file or a program that is not here, and the
  manual's own examples that are being quoted rather than demonstrated.
- **The claims about MDL 55 are measured.**  Appendix E has what that means and
  which batteries exist.
- **The appendices A, B and C are generated**, by `tools/book_gen.py`, from
  pymdl's own registry, type table and error oblist; `--check` verifies that the
  committed files still match what the interpreter reports.
- **The working file behind the boxes** is `docs/pymdl/harvest.md`: 341 hits
  gathered from code comments and docstrings, 19 `CHANGES.md` sections and 59
  commit messages, each tagged with the manual section it belongs to.  It is raw
  material rather than prose, and it is where a claim's original wording and
  date live.

## G.4. External material this project used but does not ship

These live outside the repository and are named here so that a reader can find
them; none is required to run pymdl.

- **The `mdl-1971-1987` archive** -- the MIT tapes and dumps that everything in
  `src/pymdl/mdl/` came from, and the era binaries chapters 33 and 38 read.
- **The MDL 55 and MDL 54 source trees** -- MIT's interpreter in MIDAS and
  binary form.  `mudsys/primit`, cited in chapter 15 for the era's locative
  error banners, is in this material, and so is the `arith` module chapter 6's
  `RANDOM` was ported from.
- **apsim** -- the PDP-10 simulator that runs the era images the oracle answers
  come from.  Chapter 37 has how it is driven.
- **The Zork/MDL game sources** -- six dated trees, used as a corpus of real era
  programs.  The game material was removed from this repository in 2026-08-28;
  `tests/synth/` carries a synthesised program in its place, so the test suite
  does not depend on material it does not ship.

## G.5. Citation

If you cite this book, cite the manuals it reproduces first.  The reproduction
is faithful and the corrections are marked, but Galley, Pfister and Lebling
wrote the text; this book adds the boxes, the measurements, and Parts I and IV.
