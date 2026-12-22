"""/ready reports the commit baked into the image so a deployment can be traced to source."""

import pytest

from src.main import release_info


@pytest.mark.parametrize(("sha", "built_at", "expected"), [
    ("3ed51f7a1b2c", "2026-11-30T10:00:00Z", {"sha": "3ed51f7a1b2c", "built_at": "2026-11-30T10:00:00Z"}),
    ("3ED51F7A1B2C-dirty", "", {"sha": "3ed51f7a1b2c-dirty", "built_at": None}),
    ("", "", {"sha": "unknown", "built_at": None}),
    ("main; rm -rf /", "yesterday", {"sha": "unknown", "built_at": None}),
])
def test_release_info_reports_only_a_well_formed_commit_and_time(monkeypatch, sha, built_at, expected):
    monkeypatch.setenv("GSM_RELEASE_SHA", sha)
    monkeypatch.setenv("GSM_RELEASE_BUILT_AT", built_at)
    assert release_info() == expected
