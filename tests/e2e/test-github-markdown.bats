#!/usr/bin/env bats

###############################################################################
# Local run (pwd is the repo's root):
#
# uv sync --all-groups
# source ./.venv/Scripts/activate
#
# tests/e2e/bats/bin/bats tests/e2e/test-github-markdown.bats -x --show-output-of-passing-tests
#
# See tests/e2e/test-github-markdown.md for the test design rationale and the
# testcase traceability matrix.
###############################################################################

load "test_helper/load.bash"

SHOWCASE_FIXTURE="$(pwd)/tests/data/showcases/github-markdown/index.md"

setup() {
    TEST_PROJECT="$(temp_make --prefix "github-markdown-")"
    cd "$TEST_PROJECT"
    run python -m hermesbaby new --template zero .
    assert_success
}

teardown() {
    temp_del "$TEST_PROJECT"
}

use_showcase_fixture() {
    cp "$SHOWCASE_FIXTURE" docs/index.md
}

@test "hb html renders the full GitHub Markdown showcase" {
    use_showcase_fixture

    run python -m hermesbaby html
    assert_success

    local html="out/docs/html/index.html"
    assert_file_exist "$html"

    # Both the plain GitHub-style mermaid fence and the MyST {mermaid}
    # directive are dispatched to sphinxcontrib.mermaid's client-side
    # renderer, not shown as highlighted code listings. 3 mermaid blocks are
    # authored in the fixture (flowchart via fence, flowchart via directive,
    # sequence diagram via fence).
    run grep -c 'class="mermaid"' "$html"
    assert_output "3"

    # An unrelated python fence is still highlighted as code, not dispatched.
    assert_file_contains "$html" 'highlight-python'
    assert_file_contains "$html" '"not a diagram"'

    # All 5 alert types, plus the nested one, convert into native admonitions
    # with both a generic and a type-specific CSS class.
    assert_file_contains "$html" 'class="github-alert github-alert-note admonition note"'
    assert_file_contains "$html" 'class="github-alert github-alert-tip admonition tip"'
    assert_file_contains "$html" 'class="github-alert github-alert-important admonition important"'
    assert_file_contains "$html" 'class="github-alert github-alert-warning admonition warning"'
    assert_file_contains "$html" 'class="github-alert github-alert-caution admonition caution"'
    run grep -c 'class="github-alert github-alert-note admonition note"' "$html"
    assert_output "2"

    # A regular block quote, including one that merely mentions the alert
    # syntax in prose, is left untouched (no admonition class).
    assert_file_contains "$html" 'This is an ordinary quote'

    # A fenced code block containing alert-like text stays a code block.
    assert_file_contains "$html" 'rendered as code, not as an admonition'

    # Other GFM features that MyST already supports natively still work.
    assert_file_contains "$html" '<s>deleted text</s>'
    assert_file_contains "$html" 'checked="checked"'
    assert_file_contains "$html" '<table'
}

@test "hb pdf renders the GitHub Markdown showcase" {
    if ! command -v mmdc >/dev/null 2>&1; then
        skip "mermaid-cli (mmdc) is not installed"
    fi

    use_showcase_fixture

    run python -m hermesbaby pdf
    assert_success

    assert_file_exist "out/docs/pdf/the_default_title.pdf"
    # Mermaid diagrams are pre-rendered to a static image for the PDF/LaTeX
    # builder, since LaTeX cannot execute the client-side JavaScript used for
    # HTML. At least one rendered mermaid artefact must exist alongside the
    # generated LaTeX sources.
    run bash -c 'find out/docs/pdf -maxdepth 1 -iname "mermaid-*" | head -n 1'
    assert_success
    [ -n "$output" ]
}

@test "hb text keeps GitHub alerts and mermaid readable without external tools" {
    use_showcase_fixture

    run python -m hermesbaby text
    assert_success

    local txt="out/docs/text/index.txt"
    assert_file_exist "$txt"

    # The text builder has no notion of "raw" client-side rendering;
    # sphinxcontrib.mermaid falls back to a "[graph]" placeholder instead of
    # the diagram source, and the build must not fail. GitHub alerts render
    # as a conventional docutils admonition heading (title-cased).
    assert_file_contains "$txt" "\[graph\]"
    assert_file_contains "$txt" "Note:"
}

@test "GitHub-style mermaid fence coexists with the MyST mermaid directive and draw.io" {
    cat > docs/index.md <<'EOF'
# Mixed MyST/GFM page

GitHub-style fence:

```mermaid
flowchart LR
    A --> B
```

MyST directive:

```{mermaid}
flowchart LR
    A --> B
```
EOF

    run python -m hermesbaby html
    assert_success

    local html="out/docs/html/index.html"
    run grep -c 'class="mermaid"' "$html"
    assert_output "2"
}

@test "a plain code fence and an ordinary block quote are not affected" {
    cat > docs/index.md <<'EOF'
# Regression page

```text
plain code, nothing special
```

> Just a regular quote.
>
> It spans two paragraphs and is not an alert.
EOF

    run python -m hermesbaby html
    assert_success

    local html="out/docs/html/index.html"
    assert_file_not_contains "$html" 'class="github-alert'
    assert_file_contains "$html" 'plain code, nothing special'
    assert_file_contains "$html" 'Just a regular quote.'
}

@test "a block quote only mentioning the alert marker in running text is not converted" {
    cat > docs/index.md <<'EOF'
# Inline mention page

> See the `[!NOTE]` syntax for details, this sentence merely talks about it.
EOF

    run python -m hermesbaby html
    assert_success

    local html="out/docs/html/index.html"
    assert_file_not_contains "$html" 'class="github-alert'
    assert_file_contains "$html" 'See the'
}

@test "an alert marker nested inside another block quote still converts" {
    cat > docs/index.md <<'EOF'
# Nested alert page

> Outer quote.
>
> > [!TIP]
> > Nested tip.
EOF

    run python -m hermesbaby html
    assert_success

    assert_file_contains "out/docs/html/index.html" 'class="github-alert github-alert-tip admonition tip"'
}

@test "all five alert types map to the correct admonition class" {
    cat > docs/index.md <<'EOF'
# All alert types

> [!NOTE]
> note body

> [!TIP]
> tip body

> [!IMPORTANT]
> important body

> [!WARNING]
> warning body

> [!CAUTION]
> caution body
EOF

    run python -m hermesbaby html
    assert_success

    local html="out/docs/html/index.html"
    for type in note tip important warning caution; do
        assert_file_contains "$html" "class=\"github-alert github-alert-$type admonition $type\""
    done
}

@test "a malformed mermaid fence does not crash the build and keeps GFM alerts working" {
    cat > docs/index.md <<'EOF'
# Malformed diagram page

```mermaid
this is not valid mermaid syntax {{{
```

> [!NOTE]
> This alert must still render even though the diagram above is malformed.
EOF

    run python -m hermesbaby html
    assert_success

    assert_file_contains "out/docs/html/index.html" 'class="github-alert github-alert-note admonition note"'
}
