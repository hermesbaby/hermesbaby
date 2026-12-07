# GitHub Markdown compatibility

This page is authored in plain GitHub Flavored Markdown (GFM) so that it
renders the same way on GitHub.com and in HermesBaby. See
`hermesbaby/concepts/github-markdown.md` for the full compatibility matrix
and author guidance.

## Mermaid diagrams

A plain GitHub-style Mermaid fence renders as a diagram, not as a
highlighted code listing:

```mermaid
flowchart LR
    Client --> API --> Database
```

The existing MyST directive form keeps working unchanged, side by side
with the fence form:

```{mermaid}
flowchart LR
    Client --> API --> Database
```

A sequence diagram:

```mermaid
sequenceDiagram
    participant Client
    participant API
    Client->>API: request
    API-->>Client: response
```

A fenced code block in a different, unrelated language is never affected:

```python
flowchart = "not a diagram"
```

## Alerts

GitHub-style alert block quotes are rendered as native admonitions:

> [!NOTE]
> Highlights information that users should take into account, even when
> skimming.

> [!TIP]
> Optional information to help a user be more successful.

> [!IMPORTANT]
> Crucial information necessary for users to succeed.

> [!WARNING]
> Critical content demanding immediate user attention due to potential
> risks.

> [!CAUTION]
> Negative potential consequences of an action.

A regular block quote, including one that merely mentions the alert
syntax in running text, is left untouched:

> This is an ordinary quote. It is not an alert, even though it talks
> about `[!NOTE]` syntax in the middle of a sentence.

Only a block quote whose very first line is exactly one of the five
marker strings is converted; see
`hermesbaby/concepts/github-markdown.md` for the one known limitation
regarding backslash-escaped markers.

## Negative and boundary cases

A fenced code block containing alert-like text stays a code block, not an
admonition:

```text
> [!NOTE]
> rendered as code, not as an admonition
```

A GitHub alert nested one level inside another block quote still converts,
since the transform looks at every block quote in the document, regardless
of nesting:

> Outer quote, unrelated to the alert below.
>
> > [!NOTE]
> > Nested alert.

## Other GFM features already supported by MyST

Strikethrough: ~~deleted text~~.

Task list:

- [x] Write the showcase
- [ ] Bikeshed the colors

Table with alignment:

| Left | Center | Right |
| :--- | :----: | ----: |
| a    |   b    |     c |

Autolink: https://example.com/
