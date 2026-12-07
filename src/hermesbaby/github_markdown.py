"""Support GitHub Flavored Markdown (GFM) alongside MyST.

Markdown documents authored for GitHub.com should keep working when built
with HermesBaby, without maintaining two versions of the same document.
This extension *extends* the existing MyST/myst-nb parsing pipeline (it
does not replace it, nor does it enable MyST's restrictive ``gfm_only``
mode), so existing MyST directives, roles and reStructuredText documents
keep working unchanged, and GFM/MyST syntax can be mixed in the same
document.

Currently implemented:

- GitHub-style Mermaid fences (:samp:`\\`\\`\\`mermaid ... \\`\\`\\``) are
  dispatched to the same ``{mermaid}`` directive that
  ``sphinxcontrib.mermaid`` already provides, via MyST's
  ``myst_fence_as_directive`` fence-dispatch mechanism -- the same
  mechanism HermesBaby already uses for inline draw.io diagrams (see
  :mod:`hermesbaby.drawio.inline`). No second Mermaid renderer is
  introduced, and the existing ``{mermaid}`` directive syntax keeps
  working unchanged.
- GitHub-style alert blockquotes (``> [!NOTE]``, ``> [!TIP]``,
  ``> [!IMPORTANT]``, ``> [!WARNING]``, ``> [!CAUTION]``, see
  https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax#alerts)
  are converted, on the parsed document tree, into the equivalent
  built-in docutils admonition nodes (``note``/``tip``/``important``/
  ``warning``/``caution``), so that they render with HermesBaby's
  existing admonition styling in both HTML and LaTeX/PDF builds.

Both features operate on already-parsed tokens/nodes rather than on raw
source text, so fenced code examples, nested block quotes and other
Markdown constructs that merely *look* like Mermaid fences or GitHub
alerts (for example inside an ordinary code block) are left untouched.
"""

from __future__ import annotations

import re
from typing import Any, Dict

from docutils import nodes
from docutils.transforms import Transform
from sphinx.application import Sphinx

# GFM alert types.
# @see https://docs.github.com/en/get-started/writing-on-github/getting-started-with-writing-and-formatting-on-github/basic-writing-and-formatting-syntax#alerts
_ALERT_NODE_CLASSES = {
    "NOTE": nodes.note,
    "TIP": nodes.tip,
    "IMPORTANT": nodes.important,
    "WARNING": nodes.warning,
    "CAUTION": nodes.caution,
}

# Matches a GitHub alert marker that occupies a line of its own, e.g.
# "[!NOTE]\n" or "[!NOTE]" (marker is the entire block quote). A marker
# followed by other text on the same line (e.g. "[!NOTE] custom title")
# is intentionally not recognized, as GitHub does not support that either.
_ALERT_MARKER_RE = re.compile(
    r"^\[!(" + "|".join(_ALERT_NODE_CLASSES) + r")\][ \t]*(?:\r?\n|$)"
)


class GithubAlertTransform(Transform):
    """Turn ``> [!NOTE]``-style GitHub alert block quotes into native
    docutils admonition nodes.

    The transform only inspects already-parsed ``block_quote`` nodes
    (and only their very first text), so it cannot be confused by
    fenced code blocks, nested block quotes, escaped delimiters or other
    Markdown constructs: those either are different node types entirely,
    or are left untouched because they do not match the marker pattern.
    """

    # Run early, well before reference resolution and other late
    # transforms, but after parsing has produced the document tree.
    default_priority = 219

    def apply(self, **kwargs: Any) -> None:
        for block_quote in list(self.document.findall(nodes.block_quote)):
            self._convert(block_quote)

    def _convert(self, block_quote: nodes.block_quote) -> None:
        first_child = block_quote.children[0] if block_quote.children else None
        if not isinstance(first_child, nodes.paragraph):
            return
        if not first_child.children or not isinstance(
            first_child.children[0], nodes.Text
        ):
            return

        match = _ALERT_MARKER_RE.match(str(first_child.children[0]))
        if not match:
            return

        alert_type = match.group(1)
        node_cls = _ALERT_NODE_CLASSES[alert_type]

        remainder = str(first_child.children[0])[match.end() :]
        if remainder:
            first_child.children[0] = nodes.Text(remainder)
        else:
            del first_child.children[0]

        admonition = node_cls(
            classes=["github-alert", f"github-alert-{alert_type.lower()}"]
        )
        admonition.source = block_quote.source
        admonition.line = block_quote.line

        if first_child.children:
            # Keep the remainder of the marker paragraph as the first
            # paragraph of the admonition.
            admonition += first_child
        admonition.extend(block_quote.children[1:])

        block_quote.replace_self(admonition)


def _enable_mermaid_fence(app: Sphinx, config) -> None:
    """Dispatch GitHub-style ```` ```mermaid ```` fences to the existing
    ``{mermaid}`` directive, reusing ``sphinxcontrib.mermaid`` instead of
    adding a second Mermaid renderer.

    Runs on ``config-inited`` so that it observes (and extends, rather
    than overwrites) whatever ``myst_fence_as_directive`` entries
    ``conf.py`` or other extensions (e.g. ``hermesbaby.drawio``) already
    configured.
    """

    fence_as_directive = list(getattr(config, "myst_fence_as_directive", []) or [])
    if "mermaid" not in fence_as_directive:
        fence_as_directive.append("mermaid")
    config.myst_fence_as_directive = fence_as_directive


def setup(app: Sphinx) -> Dict[str, Any]:
    # Dependencies: we extend MyST parsing and reuse the Mermaid directive.
    # ``myst_nb`` already sets up ``myst_parser`` (with its own Markdown
    # source-suffix registration); avoid loading "myst_parser" a second
    # time in that case, which would otherwise conflict over the ``.md``
    # source suffix.
    if "myst_parser" not in app.extensions and "myst_nb" not in app.extensions:
        app.setup_extension("myst_parser")
    app.setup_extension("sphinxcontrib.mermaid")

    app.add_transform(GithubAlertTransform)
    app.connect("config-inited", _enable_mermaid_fence)

    return {
        "version": "1.0",
        "parallel_read_safe": True,
        "parallel_write_safe": True,
    }
