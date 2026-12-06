# Filesystem-based table of contents

HermesBaby can derive a Sphinx table of contents from the documentation
directory tree instead of requiring a `{toctree}` directive on every page.
The existing directive-based mode remains the default.

## User guide

Select **Document → Toctree Definition → By files, folders and frontmatters**
with `hb configure`, or set the choice in `.hermesbaby`:

```ini
CONFIG_DOC__TOCTREE_MODE="filesystem"
CONFIG_DOC__TOCTREE_MODE_FILESYSTEM=y
```

Then organize Markdown (`.md`) and reStructuredText (`.rst`) pages into
folders. The source root's `index.md` (or `index.rst`) is the root page. In
each folder, `index` is its section page; if there is no `index` page, the
first document in natural, numeric-aware filename order becomes the section
page (including for the source root). Other pages and child folders are
interleaved in the same order. A folder without a page of its own is
transparent, so pages below it are still included. Hidden files and folders
are ignored.

For example:

```text
docs/
├── index.md
├── 01-introduction.md
├── 02-design/
│   ├── index.md
│   └── 01-overview.md
└── 03-deployment.md
```

HermesBaby builds the hierarchy automatically for `hb html`, `hb pdf`, and
their live variants. Live builds regenerate the table of contents after files
are added, removed, or renamed. Sphinx's configured exclusions are omitted
from the generated hierarchy.

Use Markdown frontmatter to set toctree entry titles or options that cannot
be inferred from the filesystem. Frontmatter is optional: without an
`options.maxdepth` value, each page's generated toctree defaults to depth 1.
You can override this depth for a page:

```yaml
---
toctree:
  title: Design
  options:
    caption: Architecture
    hidden: false
    maxdepth: 2
---
```

The `title` and `options` fields follow the
[sphinx-external-toc format](https://sphinx-external-toc.readthedocs.io/).
In filesystem mode, existing explicit `{toctree}` directives are ignored;
remove them if you no longer need them.

## Requirements

- Directive-based TOCs remain the default and continue to use authored
  `{toctree}` directives.
- Filesystem mode discovers `.md` and `.rst` pages beneath the source root,
  builds a nested TOC, and chooses a folder page as described above.
- Pages and folders have deterministic, natural ordering; folders with no
  page remain traversable, and empty branches do not create TOC entries.
- Hidden paths and Sphinx-excluded pages do not appear in the generated TOC.
- Markdown frontmatter can provide per-page TOC titles and Sphinx TOC options.
- Existing manual TOC directives do not cause filesystem-mode builds to fail.
- The generated TOC is refreshed for each build, including live rebuilds.
