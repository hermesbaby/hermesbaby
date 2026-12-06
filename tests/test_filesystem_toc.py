import pytest


def test_build_toc_from_filesystem_interleaves_files_and_folders(tmp_path):
    from hermesbaby.filesystem_toc import build_toc_from_filesystem

    (tmp_path / "index.md").touch()
    (tmp_path / "01-introduction.md").touch()
    (tmp_path / "02-design").mkdir()
    (tmp_path / "02-design" / "index.md").touch()
    (tmp_path / "02-design" / "01-overview.md").touch()
    (tmp_path / "10-deployment.md").touch()
    (tmp_path / ".hidden.md").touch()

    assert build_toc_from_filesystem(tmp_path) == {
        "root": "index",
        "entries": [
            {"file": "01-introduction"},
            {
                "file": "02-design/index",
                "entries": [{"file": "02-design/01-overview"}],
            },
            {"file": "10-deployment"},
        ],
    }


def test_build_toc_keeps_pages_below_page_less_folders(tmp_path):
    from hermesbaby.filesystem_toc import build_toc_from_filesystem

    (tmp_path / "index.md").touch()
    nested_page = tmp_path / "wrapper" / "nested" / "index.rst"
    nested_page.parent.mkdir(parents=True)
    nested_page.touch()

    assert build_toc_from_filesystem(tmp_path) == {
        "root": "index",
        "entries": [{"file": "wrapper/nested/index"}],
    }


def test_build_toc_uses_first_page_when_folder_has_no_index(tmp_path):
    from hermesbaby.filesystem_toc import build_toc_from_filesystem

    (tmp_path / "01-start.md").touch()
    (tmp_path / "10-later.md").touch()

    assert build_toc_from_filesystem(tmp_path) == {
        "root": "01-start",
        "entries": [{"file": "10-later"}],
    }


def test_frontmatter_options_are_applied_after_exclusions(tmp_path):
    from hermesbaby.filesystem_toc import (
        apply_default_maxdepth,
        apply_frontmatter_options,
        build_toc_from_filesystem,
        prune_excluded_entries,
    )

    (tmp_path / "index.md").write_text("# Root\n", encoding="utf-8")
    section = tmp_path / "section"
    section.mkdir()
    (section / "index.md").write_text(
        "---\ntoctree:\n  title: Design\n  options:\n    caption: Architecture\n"
        "  file: ignored-structural-override\n---\n# Design\n",
        encoding="utf-8",
    )
    (section / "README.md").touch()

    toc = build_toc_from_filesystem(tmp_path)
    prune_excluded_entries(toc, tmp_path, ["**/README.md"])
    apply_frontmatter_options(toc, tmp_path, ["**/README.md"])
    apply_default_maxdepth(toc)

    assert toc == {
        "root": "index",
        "options": {"maxdepth": 1},
        "entries": [
            {
                "file": "section/index",
                "title": "Design",
                "options": {"caption": "Architecture", "maxdepth": 1},
            }
        ],
    }


def test_default_maxdepth_does_not_override_frontmatter(tmp_path):
    from hermesbaby.filesystem_toc import (
        apply_default_maxdepth,
        apply_frontmatter_options,
        build_toc_from_filesystem,
    )

    (tmp_path / "index.md").touch()
    section = tmp_path / "section"
    section.mkdir()
    (section / "index.md").write_text(
        "---\ntoctree:\n  options:\n    maxdepth: 3\n---\n", encoding="utf-8"
    )
    (section / "nested").mkdir()
    (section / "nested" / "index.md").touch()

    toc = build_toc_from_filesystem(tmp_path)
    apply_frontmatter_options(toc, tmp_path)
    apply_default_maxdepth(toc)

    assert toc["options"] == {"maxdepth": 1}
    assert toc["entries"][0]["options"] == {"maxdepth": 3}
    assert toc["entries"][0]["entries"][0]["options"] == {"maxdepth": 1}


def test_build_toc_ignores_symlinked_directories(tmp_path):
    from hermesbaby.filesystem_toc import build_toc_from_filesystem

    source_dir = tmp_path / "docs"
    source_dir.mkdir()
    (source_dir / "index.md").touch()
    target = tmp_path / "target"
    target.mkdir()
    (target / "index.md").touch()
    try:
        (source_dir / "linked").symlink_to(target, target_is_directory=True)
    except (NotImplementedError, OSError):
        pytest.skip("directory symlinks are unavailable")

    assert build_toc_from_filesystem(source_dir) == {"root": "index"}


def test_hidden_path_exclusions_do_not_exclude_static_root():
    from hermesbaby.exclude_patterns import compute_exclude_patterns
    from sphinx.util.matching import Matcher

    class Symbol:
        def __init__(self, value):
            self.str_value = value

    class Config:
        syms = {
            "BUILD__DIRS__BUILD": Symbol("out/docs"),
            "I18N__DIR_LOCALES": Symbol("_locales"),
        }

    matcher = Matcher(compute_exclude_patterns(Config()))

    assert not matcher(".")
    assert not matcher("./custom.css")
    assert matcher("./.hidden.md")
    assert matcher("./.hidden-folder")


def test_html_build_generates_filesystem_toc_and_ignores_manual_directives(
    cli_runner, project_dir
):
    from hermesbaby.__main__ import app

    result = cli_runner.invoke(app, ["new", "."])
    assert result.exit_code == 0, result.output

    config_file = project_dir / ".hermesbaby"
    config_file.write_text(
        'CONFIG_DOC__TOCTREE_MODE="filesystem"\n'
        "CONFIG_DOC__TOCTREE_MODE_FILESYSTEM=y\n"
        'CONFIG_I18N__LANGUAGES="de"\n',
        encoding="utf-8",
    )
    docs_dir = project_dir / "docs"
    (docs_dir / "index.md").write_text(
        "# Project\n\n```{toctree}\nmissing-page\n```\n", encoding="utf-8"
    )
    (docs_dir / "01-intro.md").write_text("# Introduction\n", encoding="utf-8")
    section = docs_dir / "02-design"
    section.mkdir()
    (section / "index.md").write_text("# Design\n", encoding="utf-8")

    result = cli_runner.invoke(app, ["html"])
    assert result.exit_code == 0, result.output

    generated_toc = project_dir / "out" / "docs" / "html" / "_toc.yml"
    assert generated_toc.exists()
    import yaml

    toc = yaml.safe_load(generated_toc.read_text(encoding="utf-8"))
    assert toc["root"] == "index"
    assert toc["options"]["maxdepth"] == 1
    assert all(entry["options"]["maxdepth"] == 1 for entry in toc["entries"])
    assert (project_dir / "out" / "docs" / "html" / "01-intro.html").exists()
    assert (project_dir / "out" / "docs" / "html" / "02-design" / "index.html").exists()

    result = cli_runner.invoke(app, ["html", "--partly", "docs/01-intro.md"])
    assert result.exit_code == 0, result.output
    assert "root: 01-intro" in generated_toc.read_text(encoding="utf-8")

    result = cli_runner.invoke(app, ["i18n", "update-po", "--language", "de"])
    assert result.exit_code == 0, result.output
    generated_gettext_toc = project_dir / "out" / "docs" / "gettext" / "_toc.yml"
    assert generated_gettext_toc.exists()
