import pytest
from docutils import nodes

from hermesbaby.github_markdown import _ALERT_MARKER_RE


@pytest.mark.parametrize(
    "marker,expected",
    [
        ("[!NOTE]\n", "NOTE"),
        ("[!TIP]\n", "TIP"),
        ("[!IMPORTANT]\n", "IMPORTANT"),
        ("[!WARNING]\n", "WARNING"),
        ("[!CAUTION]\n", "CAUTION"),
        ("[!NOTE]", "NOTE"),  # marker alone, no trailing newline
        ("[!NOTE]  \n", "NOTE"),  # trailing spaces before newline
    ],
)
def test_alert_marker_matches(marker, expected):
    match = _ALERT_MARKER_RE.match(marker)
    assert match is not None
    assert match.group(1) == expected


@pytest.mark.parametrize(
    "text",
    [
        "[!NOTE] custom title\n",  # text after marker on same line
        "[!note]\n",  # wrong case
        "[!UNKNOWN]\n",
        "This mentions [!NOTE] mid-sentence.\n",
        "Just a regular quote.\n",
    ],
)
def test_alert_marker_does_not_match(text):
    assert _ALERT_MARKER_RE.match(text) is None


def _build(tmp_path, body):
    from sphinx.application import Sphinx

    src = tmp_path / "src"
    src.mkdir(exist_ok=True)
    (src / "conf.py").write_text(
        'extensions=["hermesbaby.github_markdown"]\n'
    )
    (src / "index.md").write_text(body)
    app = Sphinx(
        str(src),
        str(src),
        str(tmp_path / "out"),
        str(tmp_path / "dt"),
        "dummy",
        status=None,
        warning=None,
    )
    app.build()
    return app


def test_mermaid_fence_dispatches_to_mermaid_directive(tmp_path):
    app = _build(
        tmp_path,
        "# T\n\n```mermaid\nflowchart LR\n    A --> B\n```\n",
    )
    doctree = app.env.get_doctree("index")
    from sphinxcontrib.mermaid import mermaid as mermaid_node

    diagrams = list(doctree.findall(mermaid_node))
    assert len(diagrams) == 1
    assert "flowchart LR" in diagrams[0]["code"]


def test_mermaid_myst_directive_still_works(tmp_path):
    app = _build(
        tmp_path,
        "# T\n\n```{mermaid}\nflowchart LR\n    A --> B\n```\n",
    )
    doctree = app.env.get_doctree("index")
    from sphinxcontrib.mermaid import mermaid as mermaid_node

    assert len(list(doctree.findall(mermaid_node))) == 1


def test_ordinary_fence_with_other_language_is_untouched(tmp_path):
    app = _build(tmp_path, "# T\n\n```python\nflowchart = 1\n```\n")
    doctree = app.env.get_doctree("index")

    assert len(list(doctree.findall(nodes.literal_block))) == 1
    from sphinxcontrib.mermaid import mermaid as mermaid_node

    assert not list(doctree.findall(mermaid_node))


@pytest.mark.parametrize(
    "marker,node_cls",
    [
        ("NOTE", nodes.note),
        ("TIP", nodes.tip),
        ("IMPORTANT", nodes.important),
        ("WARNING", nodes.warning),
        ("CAUTION", nodes.caution),
    ],
)
def test_alert_blockquote_becomes_admonition(tmp_path, marker, node_cls):
    app = _build(
        tmp_path,
        f"# T\n\n> [!{marker}]\n> Body text.\n",
    )
    doctree = app.env.get_doctree("index")

    admonitions = list(doctree.findall(node_cls))
    assert len(admonitions) == 1
    assert "Body text." in admonitions[0].astext()
    assert f"github-alert-{marker.lower()}" in admonitions[0]["classes"]
    assert not list(doctree.findall(nodes.block_quote))


def test_ordinary_blockquote_is_untouched(tmp_path):
    app = _build(tmp_path, "# T\n\n> Just a regular quote.\n")
    doctree = app.env.get_doctree("index")

    assert len(list(doctree.findall(nodes.block_quote))) == 1


def test_blockquote_mentioning_marker_inline_is_untouched(tmp_path):
    app = _build(
        tmp_path,
        "# T\n\n> This talks about [!NOTE] inline but is not an alert.\n",
    )
    doctree = app.env.get_doctree("index")

    assert len(list(doctree.findall(nodes.block_quote))) == 1
    assert not list(doctree.findall(nodes.note))


def test_fenced_code_block_with_alert_like_text_stays_a_code_block(tmp_path):
    app = _build(
        tmp_path,
        "# T\n\n```text\n> [!NOTE]\n> inside a fenced code block\n```\n",
    )
    doctree = app.env.get_doctree("index")

    assert not list(doctree.findall(nodes.note))
    literal_blocks = list(doctree.findall(nodes.literal_block))
    assert len(literal_blocks) == 1
    assert "[!NOTE]" in literal_blocks[0].astext()


def test_alert_marker_alone_drops_empty_paragraph(tmp_path):
    app = _build(
        tmp_path,
        "# T\n\n> [!NOTE]\n>\n> Separate paragraph body.\n",
    )
    doctree = app.env.get_doctree("index")

    notes = list(doctree.findall(nodes.note))
    assert len(notes) == 1
    paragraphs = list(notes[0].findall(nodes.paragraph))
    assert len(paragraphs) == 1
    assert paragraphs[0].astext() == "Separate paragraph body."
