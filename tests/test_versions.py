from __future__ import annotations

import json
from pathlib import Path

import pytest

from core.versions import GameVersion, load_versions, versions_file_path


def test_versions_file_path_project(project_root: Path) -> None:
    assert versions_file_path(project_root) == project_root / "versions.json"


def test_load_versions_from_fixture(tmp_path: Path) -> None:
    data = [
        {
            "name": "test-build",
            "date": "2026-01-01",
            "depot_id": "1144201",
            "manifest_id": "123",
            "notes": "note",
        }
    ]
    path = tmp_path / "versions.json"
    path.write_text(json.dumps(data), encoding="utf-8")

    versions = load_versions(path)
    assert len(versions) == 1
    assert versions[0] == GameVersion(
        name="test-build",
        date="2026-01-01",
        depot_id="1144201",
        manifest_id="123",
        notes="note",
    )


def test_load_versions_missing_optional_notes(tmp_path: Path) -> None:
    path = tmp_path / "versions.json"
    path.write_text(
        json.dumps(
            [{"name": "x", "depot_id": "1", "manifest_id": "2"}],
        ),
        encoding="utf-8",
    )
    versions = load_versions(path)
    assert versions[0].notes == ""
    assert versions[0].date == ""


def test_load_versions_not_found(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        load_versions(tmp_path / "missing.json")


def test_load_versions_invalid_shape(tmp_path: Path) -> None:
    path = tmp_path / "versions.json"
    path.write_text('{"not": "array"}', encoding="utf-8")
    with pytest.raises(ValueError, match="JSON array"):
        load_versions(path)

    path.write_text("[42]", encoding="utf-8")
    with pytest.raises(ValueError, match="must be an object"):
        load_versions(path)

    path.write_text('[{"name": "x"}]', encoding="utf-8")
    with pytest.raises(ValueError, match="missing field"):
        load_versions(path)


def test_project_versions_json(project_root: Path) -> None:
    path = project_root / "versions.json"
    if not path.is_file():
        pytest.skip("versions.json absent")

    versions = load_versions(path)
    assert len(versions) >= 1
    for v in versions:
        assert v.name
        assert v.depot_id == "1144201"
        assert v.manifest_id.isdigit()