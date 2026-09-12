# Documentation site builder

The pymdl documentation is the Markdown under [`docs/`](../docs/). This directory turns it
into the static site published at <https://nyxcraft.github.io/pymdl/>.

```
site.json           site identity, the home page's content, and the list of books
build_site.py       the builder: docs/ -> public/
check_links.py      fails on any broken internal link or anchor in public/
test_build_site.py  unit tests for the builder
templates/          home (landing), doc (book page with a chapter rail), page (plain)
assets/             stylesheet and logo
public/             the built site, committed so it can be read without a build
```

## Build locally

```sh
python3 -m pip install -r gh-pages/requirements.txt
python3 gh-pages/build_site.py
python3 gh-pages/check_links.py gh-pages/public
python3 -m http.server -d gh-pages/public 8000
```

`public/` is committed. The Pages workflow rebuilds from source and fails if the committed
copy is stale, so after editing anything under `docs/`, `README.md` or `gh-pages/`, rebuild
and commit `public/` with the change.

## How a book is put together

A book is an entry in `site.json`'s `docs` list:

| key | |
|---|---|
| `slug` | the book's directory in the site: `book/`, `mdl/`, `mdl-environment/` |
| `source` | the Markdown file that becomes the book's landing page |
| `chapters` | a directory whose other `*.md` files are auto-rendered as chapters |
| `skip` | filenames in that directory not to publish (working files) |
| `assets` | non-Markdown files or directories to copy to `<slug>/` |
| `summary` | the blurb on the book's cover on the home page |
| `series` | the small line above the cover's title, e.g. `MIT LCS · May 1979` |
| `featured` | whether the home page shelves a cover for it |
| `template` | `doc` (with the chapter rail) or `page` (plain, full width) |

A chapter's title is its first `# heading`. Order comes from a numeric filename prefix
(`01-`, `02-`), then by name, so `appendix-a-subrs.md` follows `38-era-artifacts.md`. The
prefix is dropped from the URL: `10-structured-objects.md` publishes as
`book/10-structured-objects/`.

### Parts

The left rail groups a book's chapters under the parts the book itself declares. Those
are read off the landing page: a `## Part I -- ...` or `## Appendices` heading, followed
by a Markdown **table** whose rows link the chapters. Only table rows count, which is
what keeps a prose section like "Where to begin" -- which links the same chapters in a
bullet list -- from being mistaken for a part. A book whose landing page has no such
tables gets a flat rail, and nothing needs configuring either way.

The rail carries what a printed table of contents carries: the part headings, the
chapter titles, and the sections (`##` only, not `###`) of the chapter being read. Every
chapter also ends with the page turn -- the chapter before and the chapter after -- so a
reader going through the book in order never needs the rail.

Adding a chapter needs no change here: drop the `.md` file in the book's directory, rebuild,
commit. Adding a book means one entry in `site.json`.

## Links

The Markdown is written to read correctly on GitHub, and the builder keeps it that way:

- A relative `.md` link is resolved against the linking file's own directory and rewritten
  to the target page's URL. Path-aware, so two `README.md` files do not collide.
- A relative link to a repo file that is *not* a site page -- `tests/test_book_examples.py`
  -- is rewritten to `<github_href>/blob/<blob_ref>/<path>`, so it still goes somewhere.
- Heading anchors use **GitHub's** slug rule exactly: lowercase, punctuation removed rather
  than hyphenated, each remaining space its own hyphen, duplicates numbered from `-1`. The
  manuals' index pages carry about 900 hand-written anchor links that depend on it;
  `test_build_site.py` pins the rule and `check_links.py` catches any that break.

## The home page

A featured book is drawn as a book: a coloured spine, then a face carrying the
mark, the `series` line, the title, a rule, the `summary` and its page count.
The spine colour is a `.cover--<slug>` rule in `assets/site.css`, light and dark;
a book without one falls back to the brand colour, so a new book looks right
before anyone picks a colour for it. Keep a `summary` to a sentence or two --
the blurb is clamped to nine lines so the covers stand the same height.

The landing page's hero, feature strip and diagram are content, so they live in `site.json`
under `home` rather than in `templates/home.html`. The `body` of a feature and the `what` of
a diagram node are inserted as HTML, so they may carry `<em>` and `<code>`; every other
value is escaped.

## Publishing

`.github/workflows/pages.yml` runs the tests, builds, checks every link, verifies the
committed `public/` matches, and deploys. It needs Settings -> Pages -> Source set to
"GitHub Actions" once.
