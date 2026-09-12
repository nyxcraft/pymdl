#!/usr/bin/env python3
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import shutil
import unicodedata
from html import escape
from pathlib import Path

try:
    from markdown_it import MarkdownIt
except ImportError as exc:  # pragma: no cover - human setup path
    raise SystemExit(
        "markdown-it-py is required to build the docs site.\n"
        "Install it with: pip install markdown-it-py"
    ) from exc


ROOT = Path(__file__).resolve().parent.parent
SOURCE_DIR = ROOT / "gh-pages"  # build machinery: site.json, templates/, assets/
OUTPUT_DIR = ROOT / "gh-pages" / "public"  # built site (committed; published by Actions)
HEADER_LOGO = "assets/logo-pymdl.svg"


def slugify(text: str) -> str:
    """GitHub's heading-anchor rule, deliberately: lowercase, drop punctuation, spaces to
    hyphens.  The manuals' own index pages link to section anchors -- `#11423-image` for
    "11.4.2.3 IMAGE" -- written to resolve when the Markdown is read on GitHub.  A different
    rule here (turning each `.` into a `-`) breaks nine hundred of them silently."""
    normalized = unicodedata.normalize("NFKD", text)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii").lower().strip()
    kept = re.sub(r"[^\w\s-]", "", ascii_text)  # punctuation removed, not replaced
    # Whitespace is stripped BEFORE the punctuation goes, as GitHub does it, and each
    # remaining whitespace character becomes its own hyphen: "17.1.1. % and %%" leaves a
    # space where the trailing "%%" was, so the anchor ends in one -- "1711--and-".
    slug = re.sub(r"\s", "-", kept)
    return slug or "section"


def read_json(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def render_template(path: Path, context: dict[str, str]) -> str:
    text = path.read_text(encoding="utf-8")
    for key, value in context.items():
        text = text.replace(f"{{{{ {key} }}}}", value)
    return text


def relative_href(from_file: Path, to_file: Path) -> str:
    return os.path.relpath(to_file, from_file.parent).replace(os.sep, "/")


class MarkdownRenderer:
    def __init__(self) -> None:
        self.md = MarkdownIt("commonmark", {"html": True, "typographer": True})
        self.md.enable("table")
        self.md.enable("strikethrough")

    def render(self, text: str) -> dict[str, object]:
        tokens = self.md.parse(text)
        slug_counts: dict[str, int] = {}
        toc: list[dict[str, object]] = []
        title = None
        first_h1_index = None

        for index, token in enumerate(tokens):
            if token.type != "heading_open":
                continue
            level = int(token.tag[1])
            if index + 1 >= len(tokens):
                continue
            inline = tokens[index + 1]
            if inline.type != "inline":
                continue
            heading_text = inline.content.strip()
            if not heading_text:
                continue

            base_slug = slugify(heading_text)
            count = slug_counts.get(base_slug, 0)
            slug_counts[base_slug] = count + 1
            anchor = base_slug if count == 0 else f"{base_slug}-{count}"  # GitHub numbering
            token.attrSet("id", anchor)

            if level == 1 and title is None:
                title = heading_text
                first_h1_index = index
            elif level in (2, 3):
                toc.append({"level": level, "anchor": anchor, "text": heading_text})

        anchor = None
        if first_h1_index is not None:
            anchor = tokens[first_h1_index].attrGet("id")
            del tokens[first_h1_index : first_h1_index + 3]

        html = self.md.renderer.render(tokens, self.md.options, {})
        # `anchor` is the lifted H1's id.  The index pages link to a chapter by its title
        # anchor, so the template puts it back on the <h1> it renders in the page header.
        return {"title": title, "toc": toc, "html": html, "anchor": anchor}


def ensure_clean_dir(path: Path) -> None:
    if path.exists():
        shutil.rmtree(path)
    path.mkdir(parents=True, exist_ok=True)


def copy_tree(source: Path, destination: Path) -> None:
    if source.exists():
        shutil.copytree(source, destination, dirs_exist_ok=True)


def write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def rewrite_md_links(
    html: str,
    current_output: Path,
    output_dir: Path,
    basename_to_output: dict[str, str],
    current_source: str | None = None,
    source_to_output: dict[str, str] | None = None,
) -> str:
    """Rewrite `<a href="...md">` links so cross-document links work in the built site too.

    The Markdown sources use ordinary relative `.md` links (e.g. `[DESIGN.md](DESIGN.md)`) so
    they also resolve when browsed on GitHub. Here we map each `.md` target to the corresponding
    page's pretty URL, made relative to the page being written, preserving any `#anchor`.

    Resolution is **path-aware** first: the link is resolved relative to the current page's source
    directory and looked up by repo-relative path (so a multi-file manual's `05-foo.md`,
    `../API.md`, and two README.md files all map correctly). It falls back to a basename match for
    plain same-folder links, and leaves links to non-page `.md` files untouched."""

    def replace(match: re.Match[str]) -> str:
        href = match.group(1)
        if "://" in href or href.startswith(("#", "mailto:")):
            return match.group(0)
        path, _, anchor = href.partition("#")
        target = None
        if path and current_source is not None and source_to_output is not None:
            resolved = os.path.normpath(os.path.join(os.path.dirname(current_source), path))
            target = source_to_output.get(resolved.replace(os.sep, "/"))
        if target is None:
            target = basename_to_output.get(os.path.basename(path).lower())
        if target is None:
            return match.group(0)
        suffix = "#" + anchor if anchor else ""
        rel = relative_href(current_output, output_dir / target)
        return f'href="{escape(rel + suffix)}"'

    return re.sub(r'href="([^"]+\.md(?:#[^"]*)?)"', replace, html)


def rewrite_repo_links(html: str, current_source: str, blob_base: str, pages: set[str]) -> str:
    """Point a relative link at the file on GitHub when it is a repo file but not a site page.

    The Markdown cites the implementation constantly -- `[tests/test_book_examples.py](
    ../../tests/test_book_examples.py)` -- and those links resolve when the docs are browsed on
    GitHub.  On the built site there is nothing at that path, so rewrite any relative link whose
    target exists in the repo and is not itself a published page to `<blob_base>/<repo path>`.
    Links to published pages are left for rewrite_md_links; anchors, mailto and absolute URLs
    are never touched."""
    if not blob_base:
        return html

    def replace(match: re.Match[str]) -> str:
        href = match.group(1)
        if "://" in href or href.startswith(("#", "mailto:", "/")):
            return match.group(0)
        path, _, anchor = href.partition("#")
        if not path:
            return match.group(0)
        resolved = os.path.normpath(os.path.join(os.path.dirname(current_source), path)).replace(
            os.sep, "/"
        )
        if resolved in pages or resolved.startswith(".."):
            return match.group(0)
        if not (ROOT / resolved).exists():
            return match.group(0)
        suffix = "#" + anchor if anchor else ""
        return f'href="{escape(blob_base + "/" + resolved + suffix)}"'

    return re.sub(r'href="([^"]+)"', replace, html)


def parse_parts(landing: Path) -> list[tuple[str, list[str]]]:
    """The parts a book divides itself into, read off its own contents page.

    A landing page lists its chapters in Markdown tables under `## Part I -- ...`,
    `## Appendices` and so on.  Only links that appear in a TABLE ROW count, which is
    what separates those lists from a prose "Where to begin" section that links the
    same chapters.  Returns [(heading, [filenames])] in page order; an empty list for
    a book whose landing page has no such tables, and the rail stays flat."""
    parts: list[tuple[str, list[str]]] = []
    heading = None
    try:
        text = landing.read_text(encoding="utf-8")
    except OSError:
        return []
    for line in text.splitlines():
        if line.startswith("## "):
            heading = line[3:].strip()
            continue
        if heading and line.lstrip().startswith("|"):
            found = re.findall(r"\]\(([^)#]+\.md)\)", line)
            if found:
                if not parts or parts[-1][0] != heading:
                    parts.append((heading, []))
                for name in found:
                    if name not in parts[-1][1]:
                        parts[-1][1].append(name)
    return parts


def chapter_sort_key(path: Path) -> tuple:
    """Numeric-prefixed chapters first, in numeric order, then everything else by name.

    `01-...md` .. `38-...md` come before `appendix-a-...md`, and `PLAN.md` sorts with the
    lowercase names rather than ahead of them."""
    match = re.match(r"^(\d+)", path.stem)
    if match:
        return (0, int(match.group(1)), path.stem.lower())
    return (1, 0, path.stem.lower())


def first_heading(path: Path) -> str | None:
    """The text of a Markdown file's first level-1 heading (`# Title`), for auto-titling pages."""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("# "):
            return line[2:].strip()
    return None


INCLUDE_LANGS = {
    ".py": "python",
    ".sh": "bash",
    ".json": "json",
    ".toml": "toml",
    ".md": "markdown",
    ".js": "javascript",
    ".css": "css",
    ".html": "html",
}


def expand_includes(text: str) -> str:
    """Expand `<!--include: path-->` (path relative to the repo root) into a fenced code block
    of that file's current contents -- so demo source lives in one runnable place (demos/)
    and is shown on the page without copy-paste drift. Runs before Markdown rendering."""

    def replace(match: re.Match[str]) -> str:
        rel = match.group(1).strip()
        try:
            body = (ROOT / rel).read_text(encoding="utf-8").rstrip("\n")
        except OSError:
            return match.group(0)  # leave the directive untouched if the file is missing
        lang = INCLUDE_LANGS.get(Path(rel).suffix, "")
        return f"```{lang}\n{body}\n```"

    return re.sub(r"<!--\s*include:\s*([^>]+?)\s*-->", replace, text)


def rewrite_img_src(html: str, current_output: Path, output_dir: Path) -> str:
    """Rewrite content `<img src="...">` -- authored relative to docs/ (e.g. `media/foo.png`,
    which also resolves on GitHub) -- to a path relative to the page being written. The
    `docs/media/` tree is copied to `<site>/media/` at build time."""

    def replace(match: re.Match[str]) -> str:
        src = match.group(1)
        if "://" in src or src.startswith(("/", "data:")):
            return match.group(0)
        norm = src[2:] if src.startswith("./") else src
        return f'src="{escape(relative_href(current_output, output_dir / norm))}"'

    return re.sub(r'src="([^"]+)"', replace, html)


def build_toc(entries: list[dict[str, object]], max_level: int = 3) -> str:
    entries = [e for e in entries if int(e["level"]) <= max_level]
    if not entries:
        return ""
    items = []
    for entry in entries:
        level = int(entry["level"])
        cls = f"section-nav__link section-nav__link--l{level}"
        items.append(
            f'<li><a class="{cls}" href="#{escape(str(entry["anchor"]))}">'
            f"{escape(str(entry['text']))}</a></li>"
        )
    return '<ul class="section-nav__list">\n' + "\n".join(items) + "\n</ul>"


def build_chapter_nav(pages, current, output_path, output_dir, section_nav_html, parts=()):
    """Left-rail nav for a book: its chapters, grouped under the parts the book
    declares, with the current chapter's own sections nested beneath it.

    The rail is a table of contents, so it carries only what a printed one would --
    part headings and chapter titles -- and the sections of the chapter being read."""
    part_of = {}
    for heading, names in parts:
        for name in names:
            part_of.setdefault(name, heading)

    items = []
    emitted = set()
    for p in pages:
        if p.get("is_landing"):
            continue  # the landing is the rail's header link, not a chapter row
        heading = part_of.get(os.path.basename(p["source"]))
        if heading and heading not in emitted:
            emitted.add(heading)
            # the book writes "--" for an em dash; the rail is not Markdown, so render it
            label = escape(heading).replace("--", "&#8212;")
            items.append(f'<li class="chapter-nav__part">{label}</li>')
        active = p is current
        href = relative_href(output_path, output_dir / p["output"])
        cls = "chapter-nav__link" + (" is-active" if active else "")
        sub = section_nav_html if (active and section_nav_html) else ""
        items.append(
            f'<li><a class="{cls}" href="{escape(href)}">{escape(str(p["title"]))}</a>{sub}</li>'
        )
    return '<ul class="chapter-nav">\n' + "\n".join(items) + "\n</ul>"


def build_pager(pages, current, output_path, output_dir):
    """The page turn: the chapter before and the chapter after, at the foot of a page.

    A reader going through a book in order should never need the rail."""
    order = [p for p in pages]
    i = order.index(current)
    ends = []
    if i > 0:
        prev = order[i - 1]
        href = relative_href(output_path, output_dir / prev["output"])
        ends.append(
            f'<a class="pager__link pager__link--prev" href="{escape(href)}" rel="prev">'
            f'<span class="pager__dir">Previous</span>'
            f'<span class="pager__title">{escape(str(prev["title"]))}</span></a>'
        )
    if i + 1 < len(order):
        nxt = order[i + 1]
        href = relative_href(output_path, output_dir / nxt["output"])
        ends.append(
            f'<a class="pager__link pager__link--next" href="{escape(href)}" rel="next">'
            f'<span class="pager__dir">Next</span>'
            f'<span class="pager__title">{escape(str(nxt["title"]))}</span></a>'
        )
    if not ends:
        return ""
    return '<nav class="pager" aria-label="Chapter">' + "".join(ends) + "</nav>"


def main() -> int:
    parser = argparse.ArgumentParser(description="Build the pymdl documentation site.")
    parser.add_argument("--output", default=str(OUTPUT_DIR), help="Build output directory")
    args = parser.parse_args()

    output_dir = Path(args.output).resolve()
    config = read_json(SOURCE_DIR / "site.json")
    renderer = MarkdownRenderer()

    ensure_clean_dir(output_dir)
    copy_tree(SOURCE_DIR / "assets", output_dir / "assets")
    # cache-buster: a short content hash on the stylesheet URL, so an edited site.css is
    # re-fetched instead of served stale from the browser cache.
    css_ver = hashlib.sha1((SOURCE_DIR / "assets" / "site.css").read_bytes()).hexdigest()[:8]
    write_text(output_dir / ".nojekyll", "")
    # Non-Markdown files a book refers to (example programs, images).  Named per entry in
    # site.json rather than copied wholesale, so a large vendored artifact -- the 15 MB scanned
    # PDF beside the Environment manual -- is linked on GitHub instead of duplicated here.
    for entry in config["docs"]:
        for rel in entry.get("assets", []):
            source = ROOT / rel
            destination = output_dir / entry["slug"] / Path(rel).name
            if source.is_dir():
                copy_tree(source, destination)
            elif source.exists():
                destination.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, destination)

    docs_pages: list[dict[str, str]] = []
    for entry in config["docs"]:
        docs_pages.append(
            {
                "slug": entry["slug"],
                "title": entry["title"],
                "summary": entry["summary"],
                "source": entry["source"],
                "template": entry.get("template", "doc"),  # "doc" (chapter rail) or "page"
                "output": str(Path(entry["slug"]) / "index.html"),
                "featured": bool(entry.get("featured", False)),
                "manual": entry["slug"] if entry.get("chapters") else None,
                "is_landing": True,
            }
        )
        # A multi-file manual: an entry may name a `chapters` directory whose other *.md files are
        # auto-rendered as sub-pages (slug `<entry>/<stem>`), titled from each file's first heading.
        # Keeps site.json small and picks up new chapters automatically; they are not featured (so
        # they don't crowd the home cards) but are fully rendered and cross-linked.
        chapters_dir = entry.get("chapters")
        if chapters_dir:
            landing_source = entry["source"].replace(os.sep, "/")
            skip = {s.lower() for s in entry.get("skip", [])}
            for md in sorted((ROOT / chapters_dir).glob("*.md"), key=chapter_sort_key):
                rel = str(md.relative_to(ROOT)).replace(os.sep, "/")
                if rel == landing_source:
                    continue  # the landing page is the entry's own `source`
                if md.name.lower() in skip:
                    continue  # working files the book keeps but the site does not publish
                stem = md.stem
                docs_pages.append(
                    {
                        "slug": f"{entry['slug']}/{stem}",
                        "title": first_heading(md) or stem,
                        "summary": "",
                        "source": str(md.relative_to(ROOT)).replace(os.sep, "/"),
                        "template": entry.get("template", "doc"),
                        "output": str(Path(entry["slug"]) / stem / "index.html"),
                        "featured": False,
                        "manual": entry["slug"],
                        "is_landing": False,
                    }
                )

    for page in docs_pages:
        page["href"] = page["output"].replace(os.sep, "/")

    # Group the pages of each multi-file manual (in order: landing, then its chapters) so each
    # page can render a full left-rail chapter TOC for its manual.
    manuals: dict[str, list[dict]] = {}
    for page in docs_pages:
        if page.get("manual"):
            manuals.setdefault(page["manual"], []).append(page)

    # Path-aware link map: repo-relative source path -> built output (unique per file, so two
    # different README.md files don't collide). The render loop resolves each `.md` link relative
    # to its own source directory and looks it up here.
    # Each book's parts, read off its own landing page (see parse_parts).
    parts_by_manual = {
        slug: parse_parts(ROOT / pages_[0]["source"]) for slug, pages_ in manuals.items()
    }

    source_to_output = {p["source"].replace(os.sep, "/"): p["output"] for p in docs_pages}

    # Basename fallback for plain same-folder links and links to README (not a page of its own;
    # point those at the home page).
    basename_to_output = {os.path.basename(p["source"]).lower(): p["output"] for p in docs_pages}
    basename_to_output.setdefault("readme.md", "index.html")

    # The home page shows each book as a book: a coloured spine, then a face carrying the
    # mark, the series line, the title, a rule, the blurb, and how many pages are in it.
    # The spine colour is `.cover--<slug>` in the stylesheet; a book without a rule of its
    # own falls back to the brand.
    MARK = (
        '<svg class="cover__mark" viewBox="0 0 64 48" aria-hidden="true" focusable="false">'
        '<path fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round" '
        'stroke-linejoin="round" d="M22 8 L10 24 L22 40"/>'
        '<path fill="none" stroke="currentColor" stroke-width="5" stroke-linecap="round" '
        'stroke-linejoin="round" d="M42 8 L54 24 L42 40"/>'
        '<circle cx="32" cy="24" r="4.5" fill="currentColor"/></svg>'
    )
    series_by_slug = {e["slug"]: e.get("series", "") for e in config["docs"]}

    featured_pages = [page for page in docs_pages if page["featured"]] or docs_pages
    docs_cards = []
    for page in featured_pages:
        count = len(manuals.get(page["slug"], [page]))
        series = series_by_slug.get(page["slug"], "")
        docs_cards.append(
            "".join(
                [
                    f'<article class="cover cover--{escape(page["slug"])}">',
                    '<span class="cover__spine" aria-hidden="true"></span>',
                    '<span class="cover__face">',
                    MARK,
                    f'<span class="cover__series">{escape(series)}</span>',
                    f'<h3 class="cover__title"><a href="{escape(page["href"])}">'
                    f"{escape(page['title'])}</a></h3>",
                    '<span class="cover__rule" aria-hidden="true"></span>',
                    f'<span class="cover__blurb">{escape(page["summary"])}</span>',
                    f'<span class="cover__meta">{count} page{"s" if count != 1 else ""}</span>',
                    "</span></article>",
                ]
            )
        )

    # The "Docs" link in every header points at the index page (rendered from docs/README.md);
    # fall back to the first page if no explicit index is configured.
    index_page = next((p for p in docs_pages if p["slug"] == "docs"), docs_pages[0])
    # The "Reference" link in every header points at the reference page, if there is one.
    reference_page = next((p for p in docs_pages if p["slug"] == "reference"), None)
    # The footer's "MIT-licensed" links to the license page, if there is one.
    license_page = next((p for p in docs_pages if p["slug"] == "license"), None)
    # Footer tail after the site name, e.g. " is <a ...>MIT-licensed</a>."  A site with no
    # licence page sets "license_line" to "" in site.json and the sentence simply ends.
    license_line_tmpl = config.get("license_line", "")
    content_pages = [p for p in docs_pages if p is not index_page]
    hero_primary = content_pages[0]["href"] if content_pages else "#"  # "Get started" -> guide
    hero_secondary = content_pages[1]["href"] if len(content_pages) > 1 else hero_primary
    github_href = config.get("github_href", "#")
    # Base for links to repo files that are not site pages: <repo>/blob/<ref>.
    blob_ref = config.get("blob_ref")
    blob_base = f"{github_href}/blob/{blob_ref}" if blob_ref and "://" in github_href else ""
    year = str(datetime.date.today().year)
    copyright_holder = config.get("copyright", config["site_name"])
    # An optional status stamp ("beta") shown next to the brand on every page; omit the key to drop
    status = config.get("status")
    status_badge = f'<span class="brand__badge">{escape(status)}</span>' if status else ""
    # Author / coding-attribution lines (site.json "attribution"), shown verbatim in the footer
    # on every page and, on the home page, above the fold in the hero. Each line on its own line.
    attribution_lines = config.get("attribution") or []

    def _attr_html(line):
        # escape, then keep the author's full name (the configured "copyright") from
        # breaking mid-name across a line wrap by wrapping it in a nowrap span.
        html = escape(line)
        name = config.get("copyright")
        if name:
            esc = escape(name)
            html = html.replace(esc, f'<span class="nowrap">{esc}</span>')
        return html

    attribution = (
        '<p class="site-footer__attr">'
        + "<br>".join(_attr_html(line) for line in attribution_lines)
        + "</p>"
        if attribution_lines
        else ""
    )
    attribution_hero = (
        '<div class="hero__attr">'
        + "".join(f"<p>{_attr_html(line)}</p>" for line in attribution_lines)
        + "</div>"
        if attribution_lines
        else ""
    )

    # The home page's hero, feature strip and diagram are content, so they live in site.json
    # rather than in the template: a new project fills them in without touching HTML.
    home = config.get("home", {})
    features_html = "\n".join(
        "<article>\n  <h2>{}</h2>\n  <p>{}</p>\n</article>".format(escape(f["title"]), f["body"])
        for f in home.get("features", [])
    )
    nodes = home.get("visual", {}).get("nodes", [])
    visual_rows = []
    for i, node in enumerate(nodes):
        if i:
            visual_rows.append('<div class="flow__arrow" aria-hidden="true">&#8595;</div>')
        visual_rows.append(
            '<div class="flow__node"><span>{}</span><strong>{}</strong>'
            '<small class="flow__tech">{}</small></div>'.format(
                escape(node["name"]), node.get("what", ""), escape(node.get("detail", ""))
            )
        )
    visual_html = (
        '<div class="hero__visual" role="img" aria-label="{}">\n<div class="flow">\n{}\n'
        "</div>\n</div>".format(
            escape(home.get("visual", {}).get("alt", "")), "\n".join(visual_rows)
        )
        if nodes
        else ""
    )

    home_html = render_template(
        SOURCE_DIR / "templates" / "home.html",
        {
            "site_name": escape(config["site_name"]),
            "site_tagline": escape(config["site_tagline"]),
            "site_description": escape(config["site_description"]),
            "stylesheet": escape(f"assets/site.css?v={css_ver}"),
            "logo_href": escape(HEADER_LOGO),
            "home_href": escape("index.html"),
            "status_badge": status_badge,
            "github_href": escape(github_href),
            "docs_href": escape(
                relative_href(output_dir / "index.html", output_dir / index_page["output"])
            ),
            "reference_href": escape(
                relative_href(output_dir / "index.html", output_dir / reference_page["output"])
                if reference_page
                else "#"
            ),
            "primary_href": escape(hero_primary),
            "secondary_href": escape(hero_secondary),
            "docs_cards": "".join(docs_cards),
            "hero_title": escape(home.get("title", config["site_name"])),
            "hero_sub": home.get("subtitle", ""),
            "hero_primary_label": escape(home.get("primary_label", "Get started")),
            "hero_secondary_label": escape(home.get("secondary_label", "How it works")),
            "features": features_html,
            "visual": visual_html,
            # With no diagram the hero's second column would be empty, so the copy
            # gets the full width instead of 1.15fr of it.
            "hero_mod": "" if visual_html else " hero--solo",
            "docs_heading": escape(home.get("docs_heading", "Documentation")),
            "license_line": license_line_tmpl,
            "year": year,
            "copyright": escape(copyright_holder),
            "attribution": attribution,
            "attribution_hero": attribution_hero,
            "license_href": escape(
                relative_href(output_dir / "index.html", output_dir / license_page["output"])
                if license_page
                else github_href
            ),
        },
    )
    write_text(output_dir / "index.html", home_html)

    for page in docs_pages:
        source_path = ROOT / page["source"]
        rendered = renderer.render(expand_includes(source_path.read_text(encoding="utf-8")))
        output_path = output_dir / page["output"]
        content_html = rewrite_md_links(
            str(rendered["html"]),
            output_path,
            output_dir,
            basename_to_output,
            page["source"].replace(os.sep, "/"),
            source_to_output,
        )
        content_html = rewrite_repo_links(
            content_html, page["source"].replace(os.sep, "/"), blob_base, set(source_to_output)
        )
        content_html = rewrite_img_src(content_html, output_path, output_dir)
        toc_html = build_toc(rendered["toc"])  # type: ignore[arg-type]
        rail_toc_html = build_toc(rendered["toc"], max_level=2)  # type: ignore[arg-type]
        pager_html = ""
        # Left rail: a multi-file manual gets the full chapter TOC (current chapter's sections
        # nested); a standalone doc page keeps the plain "On this page" section list.
        if page.get("manual"):
            mpages = manuals[page["manual"]]
            landing = mpages[0]
            landing_href = relative_href(output_path, output_dir / landing["output"])
            home_cls = "chapter-nav__home" + (" is-active" if page is landing else "")
            sidebar_eyebrow = (
                f'<a class="{home_cls}" href="{escape(landing_href)}">'
                f"{escape(str(landing['title']))}</a>"
            )
            sidebar_nav = build_chapter_nav(
                mpages,
                page,
                output_path,
                output_dir,
                rail_toc_html,
                parts_by_manual.get(page["manual"], ()),
            )
            pager_html = build_pager(mpages, page, output_path, output_dir)
        else:
            sidebar_eyebrow = "On this page"
            sidebar_nav = toc_html
        asset_href = relative_href(output_path, output_dir / "assets" / "site.css")
        logo_href = relative_href(output_path, output_dir / HEADER_LOGO)
        home_href = relative_href(output_path, output_dir / "index.html")
        docs_href = relative_href(output_path, output_dir / index_page["output"])
        reference_href = (
            relative_href(output_path, output_dir / reference_page["output"])
            if reference_page
            else docs_href
        )
        license_href = (
            relative_href(output_path, output_dir / license_page["output"])
            if license_page
            else github_href
        )
        # A chapter's breadcrumb and eyebrow name its book; a standalone page keeps the
        # docs index and the generic label.
        if page.get("manual"):
            landing = manuals[page["manual"]][0]
            crumb_label = str(landing["title"])
            crumb_href = relative_href(output_path, output_dir / landing["output"])
        else:
            crumb_label, crumb_href = "Docs", docs_href

        template = "page.html" if page["template"] == "page" else "doc.html"

        doc_html = render_template(
            SOURCE_DIR / "templates" / template,
            {
                "page_title": escape(page["title"]),
                "site_name": escape(config["site_name"]),
                "site_tagline": escape(config["site_tagline"]),
                "page_summary": escape(page["summary"]),
                "assets_href": escape(f"{asset_href}?v={css_ver}"),
                "logo_href": escape(logo_href),
                "home_href": escape(home_href),
                "status_badge": status_badge,
                "github_href": escape(github_href),
                "docs_href": escape(docs_href),
                "crumb_label": escape(crumb_label),
                "crumb_href": escape(crumb_href),
                "eyebrow": escape(crumb_label if page.get("manual") else "Documentation"),
                "reference_href": escape(reference_href),
                "toc": toc_html,
                "sidebar_nav": sidebar_nav,
                "sidebar_eyebrow": sidebar_eyebrow,
                "page_anchor": escape(str(rendered["anchor"] or "")),
                # The article header prints the title already, so this second line is shown
                # only when the Markdown's own H1 differs from the configured page title.
                "source_title": escape(
                    str(rendered["title"] or "") if rendered["title"] != page["title"] else ""
                ),
                "content": content_html,
                "pager": pager_html,
                "year": year,
                "copyright": escape(copyright_holder),
                "attribution": attribution,
                "license_line": license_line_tmpl,
                "license_href": escape(license_href),
            },
        )
        write_text(output_path, doc_html)

    print(f"Built site into {output_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
