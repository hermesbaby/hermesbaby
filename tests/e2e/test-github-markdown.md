# GitHub Markdown compatibility BATS test design

## Test objectives

Verify that `hermesbaby.github_markdown` lets GitHub-authored Markdown
(GFM plus GitHub.com's Mermaid-fence and alert-blockquote rendering
extensions) build through HermesBaby's public CLI, side by side with
existing MyST/reStructuredText content, without a separate source for
GitHub.com and HermesBaby. The suite exercises the **documented showcase**
(`tests/data/showcases/github-markdown/index.md`) end to end and adds
focused regression/negative fixtures for behavior the showcase cannot cover
on its own (mixed-dialect pages, malformed input, builder-specific
fallbacks).

## System boundaries

In scope:

- the public `python -m hermesbaby {html,pdf,text}` CLI, with the project's
  normal warnings-as-errors build configuration (no relaxed `-W` override);
- the `hermesbaby.github_markdown` extension as wired into the default
  `src/hermesbaby/conf.py` (fence dispatch for `mermaid`, GitHub alert
  blockquote transform);
- the pre-existing `sphinxcontrib.mermaid` and MyST/myst-nb pipelines that
  the extension extends rather than replaces.

Out of scope (covered elsewhere or explicitly future work):

- the markdown-it-py/MyST parsing algorithms themselves (covered by
  `tests/test_github_markdown.py` at the doctree/unit level);
- GitHub.com repository-context services (issue/PR references, @mentions,
  commit links) — these are not part of portable document rendering and are
  intentionally not reproduced;
- GeoJSON/TopoJSON/ASCII-STL fences, footnotes, collapsible
  `<details>`/`<summary>`, emoji shortcodes, subscript/superscript and
  picture/light-dark images — assessed in the showcase/docs page as future
  work, not asserted here.

## Fixtures

- `tests/data/showcases/github-markdown/index.md` is the single source of
  truth for the embedded documentation showcase; it is copied verbatim into
  an isolated `zero`-template project by `use_showcase_fixture()`, so the
  Bats assertions are mechanically tied to the same file a reader sees in
  the built docs, rather than to a hand-maintained duplicate.
- Each `@test` creates its own temporary project with
  `python -m hermesbaby new --template zero .` (via `temp_make`/`temp_del`),
  giving deterministic, isolated build output per the project's existing
  `test-filebased-toctree.bats` convention. Dedicated regression/negative
  cases write a small, self-contained `docs/index.md` instead of the full
  showcase, so each failure points at a minimal reproduction.

## Test oracles

- Build exit status (`assert_success`) under the default warnings-as-errors
  configuration: any new diagnostic regresses the build instead of being
  silently swallowed.
- Presence/absence of specific generated HTML markup: `class="mermaid"` for
  diagram dispatch, `class="github-alert github-alert-<type> admonition
  <type>"` for alert conversion, ordinary Pygments/`<table>`/task-list markup
  for untouched GFM constructs already supported by MyST.
- Generated non-HTML artefacts: a rendered Mermaid image file for the
  PDF/LaTeX builder, and the textual `[graph]`/`Note:` fallbacks for the
  `text` builder.

## Test design techniques

- **Equivalence partitioning** over fence languages (`mermaid` vs. an
  unrelated language such as `python`) and over block quotes (alert-marker
  quote vs. ordinary quote vs. a quote that only *mentions* the marker
  string in running prose), each represented by one or more cases.
- **Boundary-value analysis** on the alert marker itself: the marker must be
  the *entire* first line of the block quote; the showcase/unit tests
  cover a fenced code block containing the exact marker text (must stay
  code) and a block quote where the marker appears mid-sentence (must stay
  an ordinary quote), bracketing the valid "whole first line" case.
- **Decision-table / pairwise selection** for dialect × builder interaction:
  the showcase is built with all three relevant builders (`html`, `pdf`,
  `text`), since each builder dispatches Mermaid nodes differently
  (client-side JS, pre-rendered image, textual placeholder) and only the
  combination of dialect feature × builder reveals builder-specific
  fallbacks; alert admonitions are additionally checked per-type with a
  loop over all five types, rather than once per builder, since the alert
  transform itself is builder-independent.
- **Negative testing**: an inline mention of the marker syntax, a fenced
  code block containing the marker text, and a syntactically invalid
  Mermaid diagram must not break the build or produce a false-positive
  conversion/alert.
- **Regression testing**: a mixed MyST/GFM page asserts that the pre-existing
  `{mermaid}` MyST directive keeps working unchanged alongside the new GFM
  fence form, and the pre-existing `test-showcase.bats`/`test-graphviz.bats`
  suites are re-run unmodified to confirm the new extension does not
  regress draw.io, Graphviz or plain MyST pages.

## Derivation of cases from the compatibility requirements

The issue's feature matrix separates "formal GFM" (tables, strikethrough,
task lists, autolinks — already native to MyST) from "portable GitHub.com
rendering extensions" (Mermaid fences, alerts) that this change newly
implements. Cases were derived so that:

- every newly implemented feature (Mermaid fence dispatch, all five alert
  types) has at least one assertion tied to its documented rendering result,
  not just a successful exit code;
- every already-native GFM feature used in the showcase (strikethrough,
  task lists, tables) is asserted once, to catch an accidental regression
  from the new extension's interaction with the MyST parsing pipeline,
  without duplicating MyST's own upstream test suite;
- the one documented limitation (a doctree-level transform cannot
  distinguish an escaped `\[!NOTE]` from a real marker, see the embedded
  docs page) is **not** asserted as "escaping prevents conversion", since
  that would encode a false claim; instead, the showcase and this suite
  rely only on the first-line/whole-marker boundary that *is* correctly
  enforced.

## Implemented testcase matrix

| Feature / requirement | Design technique | Bats test | Expected result | Realized coverage |
| --- | --- | --- | --- | --- |
| GitHub-style Mermaid fence renders as a diagram (HTML) | Equivalence partitioning (fence language) | `hb html renders the full GitHub Markdown showcase` | 3 `class="mermaid"` nodes rendered (2 fences + 1 directive, all client-side) | Full |
| MyST `{mermaid}` directive keeps working unchanged | Regression testing | `hb html renders the full GitHub Markdown showcase`, `GitHub-style mermaid fence coexists with the MyST mermaid directive and draw.io` | Directive and fence both produce `class="mermaid"` | Full |
| Unrelated fenced code is not dispatched | Equivalence partitioning (negative) | `hb html renders the full GitHub Markdown showcase` | `python` fence still Pygments-highlighted | Full |
| Mermaid renders for PDF/LaTeX via static image | Decision table (dialect × builder) | `hb pdf renders the GitHub Markdown showcase` | Build succeeds; a `mermaid-*` rendered artefact exists | Full (skips gracefully if `mmdc` is not installed, matching `test-graphviz.bats`'s `dot`-availability pattern) |
| Mermaid has a textual fallback for the `text` builder | Decision table (dialect × builder) | `hb text keeps GitHub alerts and mermaid readable without external tools` | Build succeeds; `[graph]` placeholder present, no external tool required | Full |
| All 5 alert types convert to native admonitions | Equivalence partitioning (one class per type) | `hb html renders the full GitHub Markdown showcase`, `all five alert types map to the correct admonition class` | `class="github-alert github-alert-<type> admonition <type>"` for note/tip/important/warning/caution | Full |
| Alert admonitions render as text for the `text` builder | Decision table (dialect × builder) | `hb text keeps GitHub alerts and mermaid readable without external tools` | `Note:` heading present | Full |
| Alert marker nested inside another block quote | Boundary-value analysis (nesting) | `hb html renders the full GitHub Markdown showcase`, `an alert marker nested inside another block quote still converts` | Nested quote still converts | Full |
| Ordinary block quote is untouched | Equivalence partitioning (negative) | `a plain code fence and an ordinary block quote are not affected` | No `github-alert` class present | Full |
| Block quote merely mentioning the marker in prose is untouched | Boundary-value analysis / negative testing | `a block quote only mentioning the alert marker in running text is not converted` | No `github-alert` class present | Full |
| Fenced code containing alert-like text stays code | Boundary-value analysis / negative testing | `hb html renders the full GitHub Markdown showcase` | Marker text present only inside a `<pre>` code listing | Full |
| Malformed Mermaid diagram does not break the build or alerts | Negative testing | `a malformed mermaid fence does not crash the build and keeps GFM alerts working` | Build succeeds (`sphinxcontrib.mermaid` degrades to a build warning, not a hard failure, for the `raw`/client-side HTML output format); the unrelated alert on the same page still converts | Full |
| Already-native GFM (strikethrough, task lists, tables) keeps working | Regression testing | `hb html renders the full GitHub Markdown showcase` | `<s>`, `checked="checked"`, `<table>` present | Full |
| Pre-existing draw.io / Graphviz / plain MyST suites are unaffected | Regression testing | `tests/e2e/test-showcase.bats`, `tests/e2e/test-graphviz.bats`, `tests/e2e/test-filebased-toctree.bats` (re-run, unmodified) | All existing assertions continue to pass | Full |

## Triage from the full combinatorial case set

The full combinatorial space would additionally vary: every Mermaid diagram
type listed in the issue (sequence, state, class, ER, Gantt, …), every
builder (`html`, `pdf`, `text`, `man`, `texinfo`, `epub`, …), escaped versus
unescaped alert markers, alert markers combined with custom titles (not part
of the GFM alert spec and therefore not applicable), and every already-native
GFM construct individually (emphasis, images, nested lists, blockquote
nesting depths, disallowed raw HTML, …).

This suite does not enumerate every Mermaid diagram type or every Sphinx
builder: `sphinxcontrib.mermaid`'s own fence/directive dispatch is
syntax-agnostic (it forwards the fence body to the `{mermaid}` directive
unchanged, see `tests/test_github_markdown.py`), so additional diagram
*types* exercise the same code path already covered by the flowchart and
sequence-diagram cases; builders beyond `html`/`pdf`/`text` share the same
`sphinxcontrib.mermaid`/docutils visitor architecture and are not
HermesBaby-specific. Already-native GFM constructs not explicitly asserted
here (emphasis, images, ordinary lists, disallowed raw HTML handling) are
exercised by MyST's own upstream test suite and are only spot-checked here
to catch an integration-level regression, not re-verified at the unit level.
Escaped alert markers are deliberately **not** asserted as "non-converting"
anywhere in this suite or the showcase, because the current doctree-based
transform cannot reliably distinguish them (see the embedded docs page); a
future token-level (markdown-it core-rule) implementation is tracked as
follow-up work instead of being falsely claimed as supported.

## Limitations and residual risks

- Client-side Mermaid rendering (`mermaid_output_format = "raw"`) is
  asserted only at the static-HTML level (`class="mermaid"` with the
  diagram source as text content); no headless-browser DOM check of the
  final rendered SVG is performed in this sandboxed environment because
  outbound access to the CDN-hosted `mermaid.min.js` (and a local
  Playwright-driven browser reaching the built HTML) could not be
  exercised reliably in all CI environments. The HTML structure assertion
  is the correctness oracle actually used; browser-level verification is
  noted as potential future work.
- The PDF/Mermaid case depends on an external `mmdc` (mermaid-cli)
  installation and is skipped, not failed, when that tool is unavailable,
  mirroring the project's existing `test-graphviz.bats` convention for
  `dot`. CI environments that install `mmdc` will exercise the case;
  environments that do not will report it as skipped rather than broken.
- GeoJSON/TopoJSON/ASCII-STL fences and the other specialized GitHub
  renderers listed in the issue are not implemented or tested here; they
  are documented as unsupported/fallback in the embedded docs page rather
  than silently omitted.

## Realized coverage

The nine Bats cases in `test-github-markdown.bats`, together with the
unmodified pre-existing e2e suites and `tests/test_github_markdown.py`,
collectively verify: GitHub-style Mermaid fence dispatch to the existing
diagram infrastructure for all three relevant builders; continued operation
of the MyST `{mermaid}` directive and draw.io fences side by side with GFM
content; conversion of all five GitHub alert types to native admonitions,
including one level of nesting; correct non-conversion of ordinary and
inline-mentioning block quotes and of fenced code containing alert-like
text; graceful handling of a malformed Mermaid diagram; and no regression to
already-native GFM constructs or to the pre-existing draw.io/Graphviz/
filesystem-TOC Bats suites.
