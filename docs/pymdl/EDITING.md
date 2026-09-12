# Editorial review of the pymdl book

Review date: 2026-09-11.

## Editorial direction

The book must stand on its own and include everything in the two earlier
books. Preserve its connection to them through the material, technical
vocabulary, and attribution, not through recurring directions to consult
them. Put source documentation in appendix G. A missing explanation or
source section is an omission to repair, not an external reading assignment.

The initial editorial pass overemphasized cross-references to the originals.
The follow-up removed chapter-opening Source notes and the source columns
in the contents, collected provenance in appendix G, and revised the reading
guide and introductory chapters around a self-contained book. It retained
the technical corrections and all executable examples.

Completeness is a requirement, not a claim established by the current
review. A section-by-section coverage audit, including the original
appendices, is still needed. Existing section numbers remain for now;
unified numbering requires updating the internal references and anchors
together, without dropping or shortening the source material.

## Findings addressed

| Finding | Change and evidence |
|---|---|
| Readers could not tell whether a number referred to this book or a source manual. | The reading guide explains both numbering systems and maps the relocated chapters. Source links were subsequently moved to appendix G at the user's direction. Obvious wrong chapter references in storage and compiled programs were corrected. |
| The opening promised universal compatibility more strongly than its evidence supported. | Chapter 1 distinguishes personalities, peers, and emulation; the compiler result is stated as 635 of 640 test shapes. The provenance account identifies the relocated compiled-programs chapter and the separate appendix organization. |
| The listener instructions misstated Ctrl+C, random seeding, and batch input. | Chapter 2 now follows `repl.interactive`, `repl.run`, `repl.main`, and `subrs.system.seed_random`: Ctrl+C recovers at the listener; an explicit seed is reproducible; batch input is read before evaluation and forms may span lines. |
| IPC was described as unable to deliver messages. | Chapters 23, 25, and 32 now describe Unix-socket delivery, explicit `IPC-ON`, shared directories, and MUDINQ. Evidence: `subrs/ipc.py`, `mudinq.py`, `test_mudinq.py`, and the IPC cases in `test_manual_examples.py`. |
| MUDCOM was described as unavailable. | Chapter 32 distinguishes the historical assembly program from `mudcom.py` and gives the current command-line invocation. Evidence: `test_mudcom.py`. |
| The glossary contradicted the detailed chapters. | Corrected RSUBR's expansion, linking, NBIN/FBIN, PCODE, GLUE, saved images, and PACKAGE's function status. Separated apsim from pymdl's emulator and historical purity from its Python implementation. |
| Chapter introductions mixed historical instructions, implementation claims, and development anecdotes. | Revised the main transitions, gave chapter 34 a practical reading route, and shortened implementation-first explanations in chapters 30, 31, 36, and 37. |
| Source notes cited nonexistent modules and test files. | Replaced stale full repository paths with relevant existing sources and tests. Historical working files and generated appendices were left intact. |
| Passing examples were presented as proof of all prose. | The reading guide now describes block-level state, checked return values, unexecuted `mdl-x` transcripts, and the limits of example tests. |

## Editorial conventions for the next pass

1. Begin a chapter with what the reader can do or understand after reading
   it. Put implementation history after the explanation it supports.
2. Preserve MDL terms such as `ATOM`, `FORM`, `OBLIST`, and `RSUBR`. Explain
   them at first use; do not replace them with an approximate modern term.
3. Direct readers to explanations in this book. Consolidate attribution in
   the introduction and appendix G. Unify chapter and section numbering in
   a coordinated pass that updates all internal references and anchors.
4. Edit grammar and sentence structure normally. Reserve struck-through
   text for a substantive technical correction whose original wording
   matters. Retain the corrected claim's evidence beside it.
5. Distinguish a historical description, a measured behavior of a named
   release, and a pymdl implementation choice. A single callout can explain
   the scope of a historical section; repeated caveats need not interrupt
   every paragraph.
6. Use “the era” for historical context, not as the subject of a precise
   behavioral claim. Name MDL 54, MDL 55, release 105, or the archived
   revision when the distinction matters.
7. State measurements with their corpus, configuration, and date when
   available. Avoid “everything,” “exactly,” and “cannot drift” unless the
   evidence establishes that scope.
8. Keep generated appendices generated. Correct their generator or upstream
   descriptions if further review finds a problem.

## Remaining review priorities

| Priority | Material | Next review |
|---|---|---|
| High | Both source books, including their appendices | Inventory every source section and verify that its complete substance is included here. Fill omissions within this book. |
| High | Chapters 14, 23–25, and 33 | Check every historical OS and memory claim against the implementation, especially SAVE/RESTORE, interrupt sources, and pure storage. Corrected introductions do not verify the whole chapter. |
| High | Chapters 29 and 34 | Edit the long EDIT and compiler references section by section. Add short reading routes where procedures and internals interrupt each other, retaining the complete reference material. |
| High | Cross-references throughout | Audit unlinked numerical references by meaning, not just by whether a numbered heading exists. The two source books reuse section numbers. |
| Medium | Chapters 5–22 | Line-edit explanations and transitions while preserving definitions, examples, and the manuals' instructional sequence. Review outdated or unnecessarily discouraging language. |
| Medium | Appendices D and E | Recheck configuration coverage and measurement provenance against current code. Date counts and distinguish observations from unresolved limitations. |
| Medium | Chapters 36–38 and appendix G | Audit archive counts, benchmark scope, and provenance claims. Source paths alone do not independently verify a historical measurement. |

## Validation

The book example suite and selected listener, personality, and IPC tests
were run. The sandbox prevented Unix-socket binding, so socket-dependent
checks were rerun outside it. Generated appendices are checked with
`python tools/book_gen.py --check`; the documentation site is rebuilt and
checked with `gh-pages/check_links.py`.

Results: the initial run passed 349 checks and encountered six socket-related
failures. Rerunning the IPC tests and chapter 25 examples with socket access
passed all 12 selected checks. The site-builder and MUDCOM tests passed all
20 checks. No executable example blocks were changed by this edit. The
appendices match the generator, and the rebuilt site has no broken internal
links across 97 pages. The original manual transcriptions are unchanged.
