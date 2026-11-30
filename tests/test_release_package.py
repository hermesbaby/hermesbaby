import email
import json
import os
import subprocess
import sys
import tarfile
import tomllib
import zipfile
from pathlib import Path
from types import SimpleNamespace

import pytest
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name

from scripts.build_release import export_dependencies, pin_dependencies


def test_pin_dependencies_only_changes_project_dependencies(tmp_path):
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        '[project]\nname = "example"\ndependencies = [\n    "original>=1",\n]\n'
        '[dependency-groups]\ndev = ["pytest"]\n',
        encoding="utf-8",
    )
    dependencies = ["example==1.2", "win-only==2 ; sys_platform == 'win32'"]
    pin_dependencies(pyproject, dependencies)
    parsed = tomllib.loads(pyproject.read_text(encoding="utf-8"))
    assert parsed["project"]["dependencies"] == dependencies
    assert parsed["dependency-groups"]["dev"] == ["pytest"]


@pytest.mark.parametrize("output", ["", "-e .\n", "example>=1\n", "example @ https://example.com/a.whl\n"])
def test_export_rejects_unpinned_requirements(monkeypatch, output):
    monkeypatch.setattr(subprocess, "run", lambda *args, **kwargs: SimpleNamespace(stdout=output))
    with pytest.raises(ValueError):
        export_dependencies()


@pytest.mark.skipif(not os.environ.get("HERMESBABY_RELEASE_DIST"), reason="requires built release artifacts")
def test_release_artifacts_and_clean_install(tmp_path):
    dist = Path(os.environ["HERMESBABY_RELEASE_DIST"]).resolve()
    wheel, = dist.glob("*.whl")
    sdist, = dist.glob("*.tar.gz")
    expected = {Requirement(line) for line in export_dependencies()}
    with zipfile.ZipFile(wheel) as archive:
        metadata_path, = (name for name in archive.namelist() if name.endswith(".dist-info/METADATA"))
        wheel_metadata = email.message_from_bytes(archive.read(metadata_path))
    with tarfile.open(sdist) as archive:
        metadata_path, = (member for member in archive.getmembers() if member.name.count("/") == 1 and member.name.endswith("/PKG-INFO"))
        sdist_metadata = email.message_from_bytes(archive.extractfile(metadata_path).read())
    for metadata in (wheel_metadata, sdist_metadata):
        assert {Requirement(line) for line in metadata.get_all("Requires-Dist")} == expected

    environment = tmp_path / "venv"
    subprocess.run(["uv", "venv", "--python", sys.executable, str(environment)], check=True)
    python = environment / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    subprocess.run(["uv", "pip", "install", "--python", str(python), str(wheel)], check=True)
    code = 'import importlib.metadata as m,json; print(json.dumps({d.metadata["Name"]: d.version for d in m.distributions()}))'
    installed = json.loads(subprocess.check_output([str(python), "-c", code], text=True))
    installed = {canonicalize_name(name): version for name, version in installed.items()}
    assert installed.pop("hermesbaby") == wheel_metadata["Version"]
    applicable = {
        canonicalize_name(req.name): next(iter(req.specifier)).version
        for req in expected if not req.marker or req.marker.evaluate()
    }
    assert installed == applicable
    subprocess.run([str(python), "-m", "hermesbaby", "--help"], check=True, capture_output=True)
