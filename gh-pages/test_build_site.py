"""Unit tests for the documentation-site builder.

The slug rule is the one worth pinning: the manuals' index pages carry ~900 hand-written
anchor links (`#11423-image` for "11.4.2.3 IMAGE") that are authored to resolve when the
Markdown is read on GitHub.  Any drift from GitHub's rule breaks them all at once, and
silently -- check_links.py is the backstop, these tests are the reason.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from build_site import (
    MarkdownRenderer,
    chapter_sort_key,
    rewrite_repo_links,
    slugify,
)


@pytest.mark.parametrize(
    "heading, anchor",
    [
        ("11.4.2.3 IMAGE", "11423-image"),  # dots are removed, not hyphenated
        ("1.2. Typing", "12-typing"),
        ("16.7. Control-G (^G)", "167-control-g-g"),  # hyphens kept, parens dropped
        ("17.1.1. % and %%", "1711--and-"),  # a dropped %% leaves its space
        (r"2.6.3.3. \ (Backslash) in ATOMs", "2633--backslash-in-atoms"),
        ("1.4. Errors — Simple Considerations [1]", "14-errors--simple-considerations-1"),
        ("Chapter 7. Structured Objects", "chapter-7-structured-objects"),
        ("!!!", "section"),  # nothing left: a stable fallback
    ],
)
def test_slugify_matches_github(heading, anchor):
    assert slugify(heading) == anchor


def test_duplicate_headings_number_from_one():
    """GitHub numbers the second occurrence `-1`, the third `-2`."""
    rendered = MarkdownRenderer().render("# T\n\n## Same\n\ntext\n\n## Same\n\n## Same\n")
    ids = [entry["anchor"] for entry in rendered["toc"]]
    assert ids == ["same", "same-1", "same-2"]


def test_h1_is_lifted_but_keeps_its_anchor():
    """The first H1 becomes the page header, so its id has to travel with it."""
    rendered = MarkdownRenderer().render("# Appendix 2. Predefined Subroutines\n\nbody\n")
    assert rendered["title"] == "Appendix 2. Predefined Subroutines"
    assert rendered["anchor"] == "appendix-2-predefined-subroutines"
    assert "<h1" not in rendered["html"]


def test_chapters_sort_numerically_then_by_name():
    names = ["appendix-a-subrs.md", "10-structured.md", "02-running.md", "PLAN.md", "9-x.md"]
    order = [p.name for p in sorted((Path(n) for n in names), key=chapter_sort_key)]
    assert order == [
        "02-running.md",
        "9-x.md",
        "10-structured.md",
        "appendix-a-subrs.md",
        "PLAN.md",
    ]


def test_repo_links_go_to_github_but_pages_and_urls_are_left_alone():
    html = (
        '<a href="../../tests/test_book_examples.py">tests</a>'
        '<a href="01-what-pymdl-is.md">ch1</a>'
        '<a href="https://example.com/x.py">ext</a>'
        '<a href="#anchor">frag</a>'
    )
    out = rewrite_repo_links(
        html,
        current_source="docs/pymdl/index.md",
        blob_base="https://github.com/nyxcraft/pymdl/blob/master",
        pages={"docs/pymdl/01-what-pymdl-is.md"},
    )
    assert 'href="https://github.com/nyxcraft/pymdl/blob/master/tests/test_book_examples.py"' in out
    assert 'href="01-what-pymdl-is.md"' in out  # a page: left for rewrite_md_links
    assert 'href="https://example.com/x.py"' in out  # absolute: untouched
    assert 'href="#anchor"' in out  # fragment: untouched


def test_repo_links_are_a_no_op_without_a_blob_ref():
    html = '<a href="../../tests/test_book_examples.py">t</a>'
    assert rewrite_repo_links(html, "docs/pymdl/index.md", "", set()) == html
