# Git hooks

Tracked hooks for this repo. Enable them once per clone:

```sh
git config core.hooksPath .githooks
```

## `pre-commit`

**Python format + lint.** Runs `ruff format` and `ruff check --fix` on the
staged `.py` files, re-stages them, and aborts the commit if any unfixable lint
remains — so formatting, import order and `# noqa` hygiene are maintained at
commit time rather than drifting. Needs `ruff`; if it is absent the step is
skipped with a warning.

It re-stages whole files, so a partially staged file will be committed in full.

## The configuration

`ruff.toml` at the repo root: `line-length = 100`, and
`select = ["E", "F", "W", "I", "RUF100"]` — the same set `~/forterp` uses.
`E731` and `E402` are ignored, with the reasons recorded there: the tests are
built around `ev = lambda s: ...`, and the engine imports late on purpose to
break cycles and keep optional machinery off the boot path.

100 rather than pymdl's historical 79 was measured, not assumed. `ruff format`
does not reflow comments, and this codebase is dense with them, so the number of
lines still too long after formatting was 1259 at 79, 32 at 88, and 13 at 100 —
and 100 also churned the fewest lines (18.5k against 23k).

## One hazard worth knowing

`ruff.toml` carries **per-file** `F401` ignores for modules whose imports exist
for their decorator side effects. A `# noqa` on the first line of a
parenthesised import does not survive `ruff format` re-wrapping it
one-name-per-line: the comment stays with the first name and `--fix` deletes the
rest. That is how the first run of this tooling removed nineteen SUBR modules
from `registry.py` and left `<+ 30 12>` answering "undefined function". Run the
tests after a commit that touches imports.
