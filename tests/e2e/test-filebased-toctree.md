# Filesystem TOC BATS test design

## Test design techniques

The suite uses BATS to invoke the public `python -m hermesbaby` CLI and
Sphinx HTML builds, rather than calling TOC helper functions directly. Each
test gets a fresh temporary project created from HermesBaby's `zero` template,
so configuration defaults and the actual build wiring are exercised without
sharing generated files between cases.

Assertions inspect the generated `_toc.yml` as YAML and verify selected build
artifacts. Structural checks are preferred over matching serialized YAML
formatting. The suite also checks success with Sphinx's normal warnings-as-
errors behavior, so unresolved references in ignored directives cannot pass
silently due to a relaxed build mode.

## How cases were derived

The feature's important behavior partitions into:

- mode compatibility: filesystem TOCs are opt-in and explicit directives
  continue to work by default;
- generated hierarchy: root selection, natural mixed file/folder order,
  nested entries, transparent page-less directories, and per-document depth;
- author customization: frontmatter may be omitted, while explicit options
  override defaults;
- source filtering: hidden and Sphinx-excluded content must not enter the TOC
  or generated site;
- parser interaction: pre-existing manual directives must not make
  filesystem mode fail.

The selected cases combine related conditions where they share the same build
setup, but keep mode compatibility and manual-directive behavior separate
because they exercise opposite TOC sources.

## Implemented testcase matrix

| Testcase | Design technique / selected factors | Expected result and coverage |
| --- | --- | --- |
| `filesystem TOC orders nested pages and defaults every depth to one without frontmatter` | Representative hierarchy; natural-order boundary (`01`, `02`, `10`); omitted-frontmatter default | Generated YAML has the expected root and nested entries in natural order, with `maxdepth: 1` at each page; nested HTML is built. |
| `frontmatter overrides default maxdepth for its document only` | Configuration partition: one page with explicit options, descendants without frontmatter | The titled page uses its `maxdepth: 3`; root and nested pages retain `maxdepth: 1`. |
| `excluded and hidden paths are omitted while page-less folders remain traversable` | Combined path-filtering cases with a page-less intermediate directory | Hidden and excluded pages are absent from TOC and output; traversal still reaches a visible nested page. |
| `explicit toctree directives are ignored in filesystem mode` | Negative parser interaction: unresolved manual directive in filesystem mode | Build succeeds, generated page remains present, and the missing directive target is not built. |
| `directive mode remains the default and authored toctrees still work` | Default-mode compatibility control | No generated `_toc.yml` appears; the authored directive still builds its child. |

## Triage from the full case set

The complete combinatorial set would vary Markdown versus reStructuredText,
index versus first-file roots, every nesting depth, each individual exclusion
pattern, hidden files versus hidden directories, every frontmatter option,
each builder, live file changes, partial builds, and directive/filesystem
mode. Exercising every combination as an end-to-end build would duplicate
the algorithm-level coverage already in `tests/test_filesystem_toc.py` and
make the slower BATS suite unnecessarily large.

This BATS suite prioritizes user-visible integration boundaries and one
representative for each high-risk behavior: Markdown + nested layout +
numeric ordering; explicit depth override against the depth-1 default;
transparent traversal combined with hidden and excluded content; an
unresolvable explicit directive; and an unconfigured directive-mode build.
The existing Python tests cover reStructuredText entries, exclusion pruning,
frontmatter structural-key protection, partial builds, and gettext output.
No live-server test is included because a reliable file-change/watch test
requires asynchronous process and port coordination; the build code's
regeneration path remains covered by unit/integration behavior separately.

## Realized coverage

The five BATS cases collectively verify:

- end-to-end generation and Sphinx consumption of `_toc.yml`;
- filesystem root and natural ordering among sibling files and folders;
- nested navigation and depth 1 when frontmatter is absent;
- a per-page frontmatter title and `maxdepth` override, with depth 1 retained
  for pages that omit the override;
- omission of hidden and excluded pages, and survival of content beneath a
  folder without its own page;
- tolerance of an invalid legacy `{toctree}` in filesystem mode;
- preservation of directive-based navigation as the default mode.

They do not claim exhaustive coverage of every Sphinx option or every builder.
The focused Python tests and CLI regression tests complement these BATS
integration scenarios.
