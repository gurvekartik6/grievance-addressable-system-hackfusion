import io
import zipfile
from pathlib import Path

import pytest
from fastapi import HTTPException

from backend.app.services.policy_release import parse_archive, validate_answers

ARCHIVE = Path(__file__).resolve().parents[1] / "HackFusion_Policy_Updates.zip"


@pytest.mark.parametrize(
    ("version", "counts"),
    [
        ("V2", [28, 4, 40, 160]),
        ("V3", [28, 6, 50, 200]),
        ("V4", [28, 8, 60, 240]),
    ],
)
def test_valid_policy_snapshots(version, counts):
    snapshot = parse_archive(ARCHIVE.read_bytes(), version)
    assert [
        len(snapshot[name])
        for name in (
            "department_directory.csv",
            "fields.csv",
            "grievance_category_master.csv",
            "local_rules.csv",
        )
    ] == counts
    assert "policy_cases.csv" not in snapshot


@pytest.mark.parametrize(
    ("bad_file", "expected"),
    [
        ("duplicate_id.csv", "duplicate category_id"),
        ("unknown_department.csv", "Unknown department"),
        ("unknown_field.csv", "Unknown required field"),
        ("unsafe_closure.csv", "Protected category"),
    ],
)
def test_invalid_v3_snapshots_are_rejected(bad_file, expected):
    source = zipfile.ZipFile(ARCHIVE)
    target = io.BytesIO()
    with zipfile.ZipFile(target, "w") as output:
        for name in source.namelist():
            data = source.read(name)
            if name == "V3/grievance_category_master.csv":
                data = source.read("invalid_V3/" + bad_file)
          ¶»§q«^