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


# --- an agency's own sentence is not furniture ---------------------------------------------

def q(*ls):
    return "\n".join(f"> {l}" for l in ls)


def test_an_agency_sentence_about_a_qr_code_is_not_the_call_to_action():
    assert cg.check_response_text(q("We added a QR code to every inspection placard.")) == []


def test_the_real_call_to_action_forms_are_still_flagged():
    for line in ("Scan the QR code to read the full audit report, including the agency response, on our website.",
                 "Read the full audit report at sos.oregon.gov/audits",
                 "Read the full audit report"):
        assert cg.check_response_text(q(line)), line


def test_an_agency_line_that_looks_like_the_month_year_footer_alone_is_not_a_footer():
    """'Oregon Secretary of State December 2022' on its own line: the partner page line is
    what makes the real footer, and it is flagged by itself."""
    assert cg.check_response_text(q("Oregon Secretary of State December 2022")) == []
    assert cg.check_response_text(q("Oregon Secretary of State June 2025", "Report 2025-17 page 16"))


# --- auditor text without page furniture ----------------------------------------------------

def _runaway_2025_17():
    """What main's 2025-17 section held (DEQ's first response, then the auditor's second
    finding), with the two footer lines removed: no page furniture left to see."""
    ls = (SNAP / "2025-17.txt").read_text(encoding="utf-8").split("\n")
    a = next(i for i, l in enumerate(ls) if "agrees with the audit finding" in l)
    b = next(i for i in range(a, len(ls)) if "accompanying note disclosures." in ls[i])
    kept = [l for l in ls[a:b + 1]
            if not (l.startswith("Audits Division June 2025") or l.startswith("Page 20 Report"))]
    return q(*kept)


def test_main_s_broken_2025_17_section_without_its_footer_lines_is_still_flagged():
    body = _runaway_2025_17()
    assert "Page 20 Report" not in body
    problems = cg.check_response_text(body)
    assert problems and any("auditor" in p for p in problems)


@pytest.mark.parametrize("line", [
    "Criteria: OAM 10.15.00.PO.103", "Condition: the department did not", "Cause: turnover",
    "Effect: an error", "Recommendation: We recommend", "Questioned Costs: $12,000",
    "Prior Year Finding: 2020-013", "Federal Awarding Agency: U.S. Department of Education",
    "Status: Corrective action taken.",
    "Prior Year Federal Award Findings and Questioned Costs",
    "This section includes the current status reported by the department of all",
    "Schedule of Prior Year Findings", "Section II – Financial Statement Findings",
    "Office of the Secretary of State, Audits Division",
])
def test_each_auditor_structure_label_is_flagged(line):
    problems = cg.check_response_text(q("We agree.", line))
    assert problems and "auditor" in problems[0], line


def test_we_recommend_is_flagged_in_blocks_but_not_in_a_letter_that_restates_it():
    assert cg.check_response_text(q("We agree.", "We recommend department management train staff."))
    letter = q("Dear Mr. Memmott,", "We recommend that the retained actuary consider enhancing it.")
    assert cg.check_response_text(letter) == []


def test_runaway_blocks_in_2022_18_would_be_caught(monkeypatch):
    """The reviewer's simulation: with the finding-id stop deleted, the blocks run into the
    auditor's findings. The splitter removes the page footers on the way, so only the
    auditor-voice rules can see it."""
    import ingest_audits as ing
    import re
    monkeypatch.setattr(ing, "FINDING_ID", re.compile(r"(?!x)x"))
    text = (SNAP / "2022-18.txt").read_text(encoding="utf-8")
    sec = ing.render_response(ing.find_response_parts(text))
    assert "Criteria:" in sec and "We recommend" in sec
    assert not any("Report 2022-18" in l for l in sec.splitlines())     # no footer left
    assert cg.check_response_text(sec)


# --- the generator's own lines inside the section -------------------------------------------

def test_generator_lines_are_accepted_and_other_prose_is_not():
    ok = ("_Quoted from the report. Where an agency disputed a finding, that dispute is part of "
          "the record._\n\n#### 2024-001 Agency X A title\n\n> l1\n\n"
          "*[page break in the report; the page header and footer are omitted here and are in "
          "the Full text]*\n\n> l2\n\n*[response block 1 of 2; the report prints each under its "
          "own response heading]*\n\n> l3\n")
    assert cg.check_response_text(ok) == []
    bad = cg.check_response_text(ok + "\nThe agency disagreed with this finding.\n")
    assert bad and "unsourced" in bad[0]
    bad = cg.check_response_text("*[the agency strongly disagreed]*\n> l1")
    assert bad and "unsourced" in bad[0]
