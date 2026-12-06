#!/usr/bin/env bats

load "test_helper/load.bash"

setup() {
    TEST_PROJECT="$(temp_make --prefix "filesystem-toc-")"
    cd "$TEST_PROJECT"
    run python -m hermesbaby new --template zero .
    assert_success
}

teardown() {
    temp_del "$TEST_PROJECT"
}

enable_filesystem_toc() {
    cat >> .hermesbaby <<'EOF'
CONFIG_DOC__TOCTREE_MODE="filesystem"
CONFIG_DOC__TOCTREE_MODE_FILESYSTEM=y
EOF
}

assert_toc_matches() {
    local toc_file="$1"
    local expected_json="$2"
    run python -c \
        'import json, sys, yaml; actual = yaml.safe_load(open(sys.argv[1], encoding="utf-8")); expected = json.loads(sys.argv[2]); assert actual == expected, f"{actual!r} != {expected!r}"' \
        "$toc_file" "$expected_json"
    assert_success
}

@test "filesystem TOC orders nested pages and defaults every depth to one without frontmatter" {
    enable_filesystem_toc
    cat > docs/index.md <<'EOF'
# Root
EOF
    cat > docs/01-introduction.md <<'EOF'
# Introduction
EOF
    mkdir -p docs/02-design
    cat > docs/02-design/index.md <<'EOF'
# Design
EOF
    cat > docs/02-design/01-overview.md <<'EOF'
# Overview
EOF
    cat > docs/10-deployment.md <<'EOF'
# Deployment
EOF

    run python -m hermesbaby html
    assert_success

    local toc_file="out/docs/html/_toc.yml"
    assert_file_exist "$toc_file"
    assert_toc_matches "$toc_file" \
        '{"root":"index","options":{"maxdepth":1},"entries":[{"file":"01-introduction","options":{"maxdepth":1}},{"file":"02-design/index","entries":[{"file":"02-design/01-overview","options":{"maxdepth":1}}],"options":{"maxdepth":1}},{"file":"10-deployment","options":{"maxdepth":1}}]}'
    assert_file_exist "out/docs/html/02-design/01-overview.html"
}

@test "frontmatter overrides default maxdepth for its document only" {
    enable_filesystem_toc
    cat > docs/index.md <<'EOF'
# Root
EOF
    mkdir -p docs/section/nested
    cat > docs/section/index.md <<'EOF'
---
toctree:
  title: Section
  options:
    maxdepth: 3
---
# Section
EOF
    cat > docs/section/nested/index.md <<'EOF'
# Nested
EOF

    run python -m hermesbaby html
    assert_success

    local toc_file="out/docs/html/_toc.yml"
    assert_toc_matches "$toc_file" \
        '{"root":"index","options":{"maxdepth":1},"entries":[{"file":"section/index","title":"Section","options":{"maxdepth":3},"entries":[{"file":"section/nested/index","options":{"maxdepth":1}}]}]}'
}

@test "excluded and hidden paths are omitted while page-less folders remain traversable" {
    enable_filesystem_toc
    cat > docs/index.md <<'EOF'
# Root
EOF
    mkdir -p docs/wrapper/nested docs/_attachments docs/_unused docs/.hidden-folder
    cat > docs/wrapper/nested/index.md <<'EOF'
# Nested section
EOF
    cat > docs/README.md <<'EOF'
# Excluded README
EOF
    cat > docs/_attachments/file.md <<'EOF'
# Excluded attachment
EOF
    cat > docs/_unused/index.md <<'EOF'
# Excluded unused page
EOF
    cat > docs/.hidden.md <<'EOF'
# Hidden page
EOF
    cat > docs/.hidden-folder/index.md <<'EOF'
# Hidden folder
EOF

    run python -m hermesbaby html
    assert_success

    local toc_file="out/docs/html/_toc.yml"
    assert_toc_matches "$toc_file" \
        '{"root":"index","options":{"maxdepth":1},"entries":[{"file":"wrapper/nested/index","options":{"maxdepth":1}}]}'
    assert_file_not_exists "out/docs/html/README.html"
    assert_file_not_exists "out/docs/html/_attachments/file.html"
    assert_file_not_exists "out/docs/html/_unused/index.html"
    assert_file_not_exists "out/docs/html/.hidden.html"
    assert_file_not_exists "out/docs/html/.hidden-folder/index.html"
}

@test "explicit toctree directives are ignored in filesystem mode" {
    enable_filesystem_toc
    cat > docs/index.md <<'EOF'
# Root

```{toctree}
missing-page
```
EOF
    cat > docs/real-page.md <<'EOF'
# Real page
EOF

    run python -m hermesbaby html
    assert_success
    assert_file_exist "out/docs/html/real-page.html"
    assert_file_not_exists "out/docs/html/missing-page.html"
}

@test "directive mode remains the default and authored toctrees still work" {
    cat > docs/index.md <<'EOF'
# Root

```{toctree}
child
```
EOF
    cat > docs/child.md <<'EOF'
# Child
EOF

    run python -m hermesbaby html
    assert_success

    assert_file_not_exists "out/docs/html/_toc.yml"
    assert_file_exist "out/docs/html/child.html"
}
