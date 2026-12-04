import json
import re
import subprocess
import tarfile
import tempfile
import tomllib
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def export_dependencies():
    result = subprocess.run(
        [
            "uv", "export", "--locked", "--no-default-groups", "--no-dev",
            "--no-emit-project", "--no-hashes", "--no-annotate", "--no-header",
        ],
        cwd=ROOT, check=True, capture_output=True, text=True,
    )
    dependencies = result.stdout.splitlines()
    pattern = r"[A-Za-z0-9][A-Za-z0-9._-]*==[A-Za-z0-9][A-Za-z0-9.!+_-]*(?:\s*;\s*.+)?"
    if not dependencies or any(not re.fullmatch(pattern, line) for line in dependencies):
        raise ValueError("uv export did not produce only exact, registry-based requirements")
    return dependencies


def pin_dependencies(pyproject, dependencies):
    text = pyproject.read_text(encoding="utf-8")
    original = tomllib.loads(text)
    project_start = re.search(r"(?m)^\[project\]\s*$", text)
    next_section = re.search(r"(?m)^\[", text[project_start.end():])
    end = project_start.end() + next_section.start() if next_section else len(text)
    project = text[project_start.end():end]
    project, count = re.subn(
        r"(?ms)^dependencies\s*=\s*\[.*?^\]",
        lambda _: "dependencies = [\n" + "".join(f"    {json.dumps(dep)},\n" for dep in dependencies) + "]",
        project,
    )
    if count != 1:
        raise ValueError("Expected exactly one project dependencies array")
    updated = text[:project_start.end()] + project + text[end:]
    parsed = tomllib.loads(updated)
    original["project"]["dependencies"] = dependencies
    if parsed != original:
        raise ValueError("Unexpected change to project metadata")
    pyproject.write_text(updated, encoding="utf-8")


def main():
    dist = ROOT / "dist"
    if dist.exists() and any(path.name != ".gitignore" for path in dist.iterdir()):
        raise ValueError("dist must be empty before building release artifacts")
    dependencies = export_dependencies()
    with tempfile.TemporaryDirectory(prefix="hermesbaby-release-") as temp:
        temp = Path(temp)
        initial = temp / "initial"
        subprocess.run(
            ["uv", "build", "--sdist", "--no-sources", "--out-dir", str(initial)],
            cwd=ROOT, check=True,
        )
        sdist, = initial.glob("*.tar.gz")
        with tarfile.open(sdist) as archive:
            archive.extractall(temp / "source", filter="data")
        source, = (temp / "source").iterdir()
        pin_dependencies(source / "pyproject.toml", dependencies)
        subprocess.run(
            ["uv", "build", "--no-sources", "--out-dir", str(dist), str(source)],
            cwd=ROOT, check=True,
        )


if __name__ == "__main__":
    main()
