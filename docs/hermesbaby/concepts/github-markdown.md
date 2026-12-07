# GitHub Markdown compatibility

HermesBaby can build Markdown authored for GitHub.com — GitHub Flavored
Markdown (GFM) plus GitHub.com's own Mermaid-fence and alert-blockquote
rendering extensions — without maintaining a second, HermesBaby-specific
copy of the same document. This is implemented by the
`hermesbaby.github_markdown` Sphinx extension, which is enabled by default
and extends the existing MyST/myst-nb parsing pipeline instead of replacing
it. Existing MyST directives, roles, figures, references, toctrees and the
`drawio`/`{mermaid}` fence-as-directive mechanism keep working unchanged, and
a single document may freely mix MyST and GFM syntax.

A full, buildable showcase of everything on this page lives at
[`tests/data/showcases/github-markdown/index.md`](https://github.com/hermesbaby/hermesbaby/blob/main/tests/data/showcases/github-markdown/index.md)
and is exercised end to end by
[`tests/e2e/test-github-markdown.bats`](https://github.com/hermesbaby/hermesbaby/blob/main/tests/e2e/test-github-markdown.bats).

## User guide

No configuration is required: `hermesbaby.github_markdown` is appended to
the default `extensions` list in `conf.py` alongside `sphinxcontrib.mermaid`.

A plain GitHub-style Mermaid fence renders as a diagram:

````markdown
```mermaid
flowchart LR
    Client --> API --> Database
```
````

This is dispatched through the same `myst_fence_as_directive` mechanism
HermesBaby already uses for inline draw.io diagrams: `mermaid` fences are
parsed as the existing MyST `{mermaid}` directive, so both forms produce
identical output and can be used side by side on the same page:

````markdown
```{mermaid}
flowchart LR
    Client --> API --> Database
```
````

GitHub-style alert blockquotes convert to native admonitions:

```markdown
> [!NOTE]
> Highlights information that users should take into account.
```

The marker (`[!NOTE]`, `[!TIP]`, `[!IMPORTANT]`, `[!WARNING]` or
`[!CAUTION]`) must be the entire first line of the block quote, matching
GitHub's own syntax; it is not available as a custom-titled admonition.

## Compatibility matrix

| Feature | Support | Notes |
| --- | --- | --- |
| Headings, paragraphs, emphasis, links, images, lists, blockquotes, fenced code | Native (MyST/CommonMark) | No change needed. |
| Tables with alignment, strikethrough, task lists, extended autolinks | Native (MyST GFM extensions) | Already enabled by HermesBaby's default MyST configuration. |
| Mermaid fences (`` ```mermaid ``) | Newly implemented | Dispatched to the existing `sphinxcontrib.mermaid` `{mermaid}` directive; same diagrams, same output as the MyST directive form. |
| Mermaid diagram types (flowchart, sequence, state, class, ER, Gantt, …) | Newly implemented, inherited | Any diagram type supported by the configured Mermaid renderer works, since the fence body is forwarded unchanged. |
| Alerts (NOTE/TIP/IMPORTANT/WARNING/CAUTION) | Newly implemented | Converted to native docutils admonitions (`note`/`tip`/`important`/`warning`/`caution`) with `github-alert`/`github-alert-<type>` CSS classes. |
| Math (`$...$`, `$$...$$`, math fences) | Native (MyST `dollarmath`) | Already enabled by HermesBaby's default MyST configuration. |
| Footnotes | Native (MyST) | Not specifically exercised by this change. |
| Collapsible `<details>`/`<summary>` | Builder-specific fallback (raw HTML passthrough) | MyST passes through raw HTML in HTML output; LaTeX/PDF has no interactive disclosure widget, so content renders as a static, always-expanded block. |
| Heading anchors, relative links/images, custom anchors | Native (Sphinx/MyST) | Unaffected by this change. |
| Picture / light-dark image variants | **Not implemented** | No equivalent docutils/Sphinx construct is wired up; use a single image or Sphinx's own `{figure}` directive instead. |
| Emoji shortcodes, subscript, superscript, underlining | **Not implemented** | Not covered by this change; tracked as follow-up work. |
| GeoJSON, TopoJSON, ASCII STL fences | **Not implemented** | No renderer is integrated; these fences currently render as plain code listings. Tracked as follow-up work. |
| Repository-context services (issue/PR references, @mentions, commit links, GitHub UI) | **Out of scope** | These depend on the GitHub.com backend and are not part of portable document rendering; HermesBaby does not attempt to reproduce them. |

## HTML and PDF output

- **HTML**: `mermaid_output_format` is `"raw"`, so diagrams render
  client-side in the browser via Mermaid's own JavaScript. No build-time
  `mmdc`/Node.js/headless-browser dependency is required for HTML builds.
- **PDF (LaTeX)**: Mermaid diagrams are pre-rendered to a static image at
  build time, since LaTeX cannot execute JavaScript. This requires the
  `mmdc` (mermaid-cli) command to be installed; without it, the build emits
  a build warning for each diagram instead of a rendered image. The
  documented Mermaid CLI version is pinned by the `mermaid-cli`/
  `@mermaid-js/mermaid-cli` package used in the build environment; consult
  its release notes for differences from GitHub.com's own, independently
  versioned Mermaid renderer.
- Alert admonitions render as conventional docutils admonitions in both
  HTML and PDF; the `text` builder renders them as a title-cased heading
  (for example `Note:`) followed by the body.

## Security

GFM and MyST both allow raw HTML passthrough in HTML output. HermesBaby
does **not** sanitize raw HTML beyond what MyST/docutils already restrict
(for example `<script>` execution in the authored document is a general
Sphinx/MyST raw-HTML consideration, not something newly introduced by this
extension). Treat Markdown sources the same way you would treat any other
HTML-producing documentation input: do not build untrusted third-party
Markdown without review.

## Known limitation

The alert-blockquote conversion operates on the already-parsed document
tree (a docutils `Transform`), not on raw Markdown tokens. As a result, it
cannot distinguish a backslash-escaped marker (`\[!NOTE]`) from a real one:
both convert to an alert, because escape resolution happens during MyST's
inline parsing, before the transform runs. A token-level implementation
could avoid this, but was judged too invasive for the benefit, since GitHub
alert markers are a line-initial, single-purpose syntax that is rarely used
as literal text; wrap the literal text in a fenced code block instead if
you need to display the marker syntax itself.
