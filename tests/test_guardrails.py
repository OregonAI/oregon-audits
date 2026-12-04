"""check_guardrails.check_response_text: a `## Agency response` section must never hold the
highlights sheet's call to action or the Audits Division's own page footer (issue #70, and
2025-17 in the review of #71, where 29 lines of the auditor's finding sat under that heading).

Texts come from the committed snapshots, not from typing."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import check_guardrails as cg                                      # noqa: E402

SNAP = ROOT / "_meta" / "snapshots"


def lines(rid: str, first: int, last: int) -> str:
    """Snapshot lines first..last (1-based, inclusive) as a section body."""
    ls = (SNAP / f"{rid}.txt").read_text(encoding="utf-8").split("\n")
    return "\n".join(f"> {l}" for l in ls[first - 1:last])


def test_auditors_finding_with_its_page_footer_is_flagged():
    # 2025-17 snapshot lines 698-715: DEQ's last line, the auditor's next finding, and
    # "Audits Division June 2025 / Page 20 Report 2025-17"
    body = lines("2025-17", 698, 715)
    assert "Page 20 Report 2025-17" in body
    problems = cg.check_response_text(body)
    assert problems and "page footer" in problems[0]


@pytest.mark.parametrize("rid,first,last", [
    ("2022-18", 499, 501),     # 'Oregon Secretary of State | Report 2022-18 | July 2022 | page 12'
    ("2025-17", 585, 586),     # "Oregon Secretary of State June 2025" / "Report 2025-17 page 16"
])
def test_every_footer_form_in_the_corpus_is_flagged(rid, first, last):
    assert cg.check_response_text(lines(rid, first, last))


@pytest.mark.parametrize("rid", ["2025-14", "2026-06", "2026-28"])
def test_highlights_sheet_call_to_action_is_flagged(rid):
    ls = (SNAP / f"{rid}.txt").read_text(encoding="utf-8").split("\n")
    hit = next(i for i, l in enumerate(ls)
               if "full audit report" in l.lower() or "QR code" in l)
    problems = cg.check_response_text("\n".join(f"> {l}" for l in ls[hit:hit + 2]))
    assert problems and "call to action" in problems[0]


def test_a_real_letter_is_clean():
    assert cg.check_response_text(lines("2024-27", 1, 1)) == []
    import ingest_audits as ing
    letter = ing.find_response((SNAP / "2026-28.txt").read_text(encoding="utf-8"))
    assert cg.check_response_text("\n".join(f"> {l}" for l in letter.splitlines())) == []


def test_every_committed_agency_response_section_is_clean():
    bad = []
    for p in sorted((ROOT / "reports").glob("*.md")):
        sec = cg.sections(p.read_text(encoding="utf-8")).get("Agency response")
        if sec and cg.check_response_text(sec):
            bad.append(p.stem)
    assert bad == []
