# HermesBaby

```{figure} _figures/hermesbaby-partly.drawio.svg
```

## Partial builds

Use `--partly` with a directory to build from its `index.md` or `index.rst`, or
with a Markdown/reStructuredText file to use that file as the entry point:

```bash
hb html --partly docs/architecture
hb html --partly docs/architecture/system-overview.md
```

See the [filesystem-based TOC guide](hermesbaby/concepts/filesystem-based-toc.md)
for automatically deriving navigation from your documentation folders.

See the [GitHub Markdown compatibility guide](hermesbaby/concepts/github-markdown.md)
for building GitHub-authored Markdown (GFM, Mermaid fences, alerts) without
maintaining a separate HermesBaby-specific copy.
