"""issue #74: 19 reports carried an `agency_registry_slug` ('multi-agency',
'government-accountability-hotline', 'not-a-state-agency') although their `audited_agency` is
recorded as absent in the crosswalk (`unmapped`, with a reason), so the generator would not write
it. `link_agency_registry.py --check` passed with or without the line.

The seam is the module's own `check()`, with REPORTS monkeypatched to a scratch directory so the
committed reports are never touched; the last test runs the same rule over them.
"""
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import link_agency_registry as lar                              # noqa: E402

CW = {"mapping": {}, "unmapped": {"Multi-Agency": {"reason": "Names no single organization."}}}


@pytest.fixture
def reports_dir(tmp_path, monkeypatch):
    d = tmp_path / "reports"
    d.mkdir()
    monkeypatch.setattr(lar, "REPORTS", d)
    return d


def doc(d: Path, rid: str, slug_line: str) -> None:
    (d / f"{rid}.md").write_text(
        f"---\nid: {rid}\naudited_agency: Multi-Agency\n{slug_line}---\nbody\n", encoding="utf-8")


def test_a_slug_on_a_document_whose_agency_is_recorded_as_absent_fails_check(reports_dir):
    doc(reports_dir, "2020-14", "agency_registry_slug: multi-agency\n")
    problems = lar.check(CW, {"Multi-Agency": 1})
    assert len(problems) == 1
    assert "2020-14" in problems[0] and "agency_registry_" in problems[0]


def test_an_absent_agency_without_a_slug_passes(reports_dir):
    doc(reports_dir, "2020-14", "")
    assert lar.check(CW, {"Multi-Agency": 1}) == []


def test_every_registry_stamp_key_counts_not_only_the_slug(reports_dir):
    doc(reports_dir, "2020-14", "agency_registry_corpus: executive-regulatory-frameworks\n")
    assert lar.check(CW, {"Multi-Agency": 1})


def test_committed_reports_carry_no_stamp_on_an_unmapped_agency():
    cw = lar.load_crosswalk()
    assert lar.stale_stamps(cw.get("unmapped") or {}) == []
