"""Build a Sphinx external TOC from the documentation's filesystem layout."""

import re
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import yaml
from sphinx.addnodes import toctree as toctree_node
from sphinx.transforms import SphinxTransform
from sphinx.util.matching import Matcher

_FRONTMATTER_RE = re.compile(r"\A---\s*\n(.*?\n)---\s*\n?", re.DOTALL)
_STRUCTURAL_KEYS = {"root", "file", "entries", "subtrees"}
_DEFAULT_EXTENSIONS = [".md", ".rst"]


def _is_hidden(name: str) -> bool:
    return name.startswith(".")


def _natural_sort_key(name: str) -> List[Any]:
    return [
        (0, int(chunk)) if chunk.isdigit() else (1, chunk.lower())
        for chunk in re.split(r"(\d+)", name)
        if chunk
    ]


def _build_toc_item(
    dir_path: Path, source_dir: Path, extensions: List[str], index_name: str
) -> Optional[Dict[str, Any]]:
    doc_files = [
        f
        for f in dir_path.iterdir()
        if f.is_file()
        and not f.is_symlink()
        and f.suffix in extensions
        and not _is_hidden(f.name)
    ]
    if not doc_files:
        return None

    doc_files.sort(key=lambda f: _natural_sort_key(f.stem))
    own_file = next((f for f in doc_files if f.stem == index_name), doc_files[0])

    children: List[Tuple[List[Any], Dict[str, Any]]] = [
        (_natural_sort_key(f.stem), {"file": _docname(f, source_dir)})
        for f in doc_files
        if f != own_file
    ]

    for sub_dir in dir_path.iterdir():
        if (
            sub_dir.is_dir()
            and not sub_dir.is_symlink()
            and not _is_hidden(sub_dir.name)
        ):
            children.extend(
                _collect_folder_entries(sub_dir, source_dir, extensions, index_name)
            )

    children.sort(key=lambda pair: pair[0])

    item: Dict[str, Any] = {"file": _docname(own_file, source_dir)}
    if children:
        item["entries"] = [child for _, child in children]
    return item


def _collect_folder_entries(
    dir_path: Path, source_dir: Path, extensions: List[str], index_name: str
) -> List[Tuple[List[Any], Dict[str, Any]]]:
    item = _build_toc_item(dir_path, source_dir, extensions, index_name)
    if item is not None:
        return [(_natural_sort_key(dir_path.name), item)]

    entries: List[Tuple[List[Any], Dict[str, Any]]] = []
    for sub_dir in dir_path.iterdir():
        if (
            sub_dir.is_dir()
            and not sub_dir.is_symlink()
            and not _is_hidden(sub_dir.name)
        ):
            entries.extend(
                _collect_folder_entries(sub_dir, source_dir, extensions, index_name)
            )
    return entries


def build_toc_from_filesystem(
    source_dir: Path,
    extensions: Optional[List[str]] = None,
    index_name: str = "index",
) -> Dict[str, Any]:
    """Build a _toc.yml-shaped mapping from source_dir's document layout."""
    extensions = extensions or _DEFAULT_EXTENSIONS
    item = _build_toc_item(source_dir, source_dir, extensions, index_name)
    if item is None:
        raise ValueError(f"No {index_name}{tuple(extensions)} found under {source_dir}")
    toc_data: Dict[str, Any] = {"root": item["file"]}
    if "entries" in item:
        toc_data["entries"] = item["entries"]
    return toc_data


def _docname(md_file: Path, source_dir: Path) -> str:
    return md_file.relative_to(source_dir).with_suffix("").as_posix()


def _read_frontmatter(md_file: Path) -> Dict[str, Any]:
    text = md_file.read_text(encoding="utf-8")
    match = _FRONTMATTER_RE.match(text)
    if not match:
        return {}
    data = yaml.safe_load(match.group(1))
    return data if isinstance(data, dict) else {}


def collect_toctree_options(
    source_dir: Path, exclude_patterns: Optional[List[str]] = None
) -> Dict[str, Dict[str, Any]]:
    """Collect Sphinx external-TOC options from Markdown frontmatter."""
    matcher = Matcher(exclude_patterns or [])
    options_by_docname: Dict[str, Dict[str, Any]] = {}

    for md_file in sorted(source_dir.rglob("*.md")):
        if (
            md_file.is_symlink()
            or any(_is_hidden(part) for part in md_file.relative_to(source_dir).parts)
            or matcher(md_file.relative_to(source_dir).as_posix())
        ):
            continue
        toctree = _read_frontmatter(md_file).get("toctree")
        if not isinstance(toctree, dict):
            continue
        toctree = {key: value for key, value in toctree.items() if key not in _STRUCTURAL_KEYS}
        if toctree:
            options_by_docname[_docname(md_file, source_dir)] = toctree

    return options_by_docname


def _apply(doc_item: Dict[str, Any], options_by_docname: Dict[str, Dict[str, Any]]) -> None:
    docname = doc_item.get("root", doc_item.get("file"))
    if docname is not None:
        toctree_options = options_by_docname.get(docname)
        if toctree_options:
            doc_item.update(toctree_options)

    for key in ("entries", "subtrees"):
        children = doc_item.get(key)
        if isinstance(children, list):
            for child in children:
                if isinstance(child, dict):
                    _apply(child, options_by_docname)


def apply_frontmatter_options(
    toc_data: Dict[str, Any], source_dir: Path, exclude_patterns: Optional[List[str]] = None
) -> Dict[str, Any]:
    """Merge each document's frontmatter TOC options into toc_data."""
    options_by_docname = collect_toctree_options(source_dir, exclude_patterns)
    if options_by_docname:
        _apply(toc_data, options_by_docname)
    return toc_data


def apply_default_maxdepth(toc_data: Dict[str, Any], maxdepth: int = 1) -> Dict[str, Any]:
    """Set a finite default depth without overriding document frontmatter."""
    docname = toc_data.get("root", toc_data.get("file"))
    if docname is not None:
        options = toc_data.setdefault("options", {})
        options.setdefault("maxdepth", maxdepth)

    for key in ("entries", "subtrees"):
        children = toc_data.get(key)
        if isinstance(children, list):
            for child in children:
                if isinstance(child, dict):
                    apply_default_maxdepth(child, maxdepth)

    return toc_data


def _relative_source_path(docname: str, source_dir: Path) -> Optional[str]:
    for suffix in (".md", ".rst"):
        candidate = source_dir / f"{docname}{suffix}"
        if candidate.exists() and not candidate.is_symlink():
            return candidate.relative_to(source_dir).as_posix()
    return None


def _prune(doc_item: Dict[str, Any], source_dir: Path, matcher: Matcher) -> None:
    for key in ("entries", "subtrees"):
        children = doc_item.get(key)
        if not isinstance(children, list):
            continue

        kept = []
        for child in children:
            if isinstance(child, dict):
                docname = child.get("file")
                if docname is not None:
                    rel_path = _relative_source_path(docname, source_dir)
                    if rel_path is not None and matcher(rel_path):
                        continue
                _prune(child, source_dir, matcher)
            kept.append(child)

        if kept:
            doc_item[key] = kept
        else:
            del doc_item[key]


def prune_excluded_entries(
    toc_data: Dict[str, Any], source_dir: Path, exclude_patterns: List[str]
) -> Dict[str, Any]:
    """Remove entries excluded from Sphinx's source tree."""
    _prune(toc_data, source_dir, Matcher(exclude_patterns))
    return toc_data


class DropManualToctrees(SphinxTransform):
    """Ignore explicit toctree directives when filesystem mode is enabled."""

    default_priority = 90

    def apply(self, **kwargs: Any) -> None:
        for node in list(self.document.findall(toctree_node)):
            node.parent.remove(node)
