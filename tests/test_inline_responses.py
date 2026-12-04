"""issue #72: eight reports give the agency's response per finding, as labelled blocks under
each finding, and 2021-09's response is a letter whose body is made of "State response:" blocks.

Decision recorded on #72 (2026-12-03): quote every inline block verbatim under
`## Agency response`, in report order, each introduced by the finding heading as printed;
`agency_response: present_in_text`; the letter first when there is one; a block whose end
cannot be found is left out.

Every expectation below was read off the committed snapshot with grep and sed, not produced by
the finder.
"""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import check_guardrails as cg                                     # noqa: E402
import ingest_audits as ing                                       # noqa: E402

SNAP = ROOT / "_meta" / "snapshots"

# label lines in the snapshot (grep -c), the blocks each report must yield
COUNTS = {"2020-14": 54, "2021-13": 40, "2022-18": 37, "2023-21": 67, "2024-14": 45,
          "2025-10": 43, "2026-10": 31, "2023-33": 1}


def snap(rid):
    return (SNAP / f"{rid}.txt").read_text(encoding="utf-8")


def blocks(rid):
    return ing.find_inline_blocks(snap(rid))


@pytest.mark.parametrize("rid,n", sorted(COUNTS.items()))
def test_one_block_per_label_each_with_its_finding_heading(rid, n):
    got = blocks(rid)
    assert len(got) == n
    assert all(heading for heading, _ in got), "every block says which finding it answers"


@pytest.mark.parametrize("rid", sorted(COUNTS))
def test_every_run_is_a_contiguous_run_of_the_snapshot_and_none_is_auditor_text(rid):
    text = snap(rid)
    for heading, runs in blocks(rid):
        for run in runs:
            assert run in text, (rid, heading)
            for line in run.splitlines():
                assert not ing.PAGE_FOOTER.match(line.strip()), (rid, heading, line)
        # the guardrail's own, independent patterns agree
        quoted = "\n".join("> " + l for r in runs for l in r.splitlines())
        assert cg.check_response_text(quoted) == [], (rid, heading)


def test_2020_14_first_block_exact():
    heading, runs = blocks("2020-14")[0]
    assert heading == ("2019-001 Department of Human Services/Oregon Health Authority "
                       "Ensure Accrual Methodologies are Complete")
    assert len(runs) == 1
    lines = runs[0].splitlines()
    assert lines[0] == "MANAGEMENT RESPONSE:"
    assert lines[1] == "We agree with this recommendation."
    assert lines[-1] == "Anticipated Completion Date:  March 31, 2020"
    assert len(lines) == 7                  # the page header after it is not the agency's


def test_2022_18_block_across_a_page_break_is_two_runs_without_the_footer():
    heading, runs = blocks("2022-18")[1]
    assert heading.startswith("2021-002 Department of Consumer and Business Services")
    assert len(runs) == 2
    assert runs[0].splitlines()[-1].endswith("is")           # "...recorded by the department is"
    assert runs[1].splitlines()[0].startswith("accurately stated. Additionally")
    assert runs[1].splitlines()[-1] == "Anticipated Completion Date:  June 2022"
    assert "Oregon Secretary of State | Report 2022-18" not in "\n".join(runs)
    assert "Schedule of Findings and Questioned Costs" not in "\n".join(runs)


def test_2020_14_prior_year_agency_response_blocks_are_captured_with_their_finding():
    got = {h: r for h, r in blocks("2020-14")}
    key = next(h for h in got if h.startswith("Finding 2018-002: Oregon Health Authority"))
    runs = got[key]
    assert key.endswith("Improve Controls for Monitoring MMIS Claims Edits and Audits")
    assert runs[0].splitlines()[0].startswith("Agency response:  The claims edit and audit testing")
    assert len(runs) == 2                                     # a page break sits inside it
    assert "Schedule of Prior Year Findings" not in "\n".join(runs)
    assert runs[-1].splitlines()[-1] == "and audits are then part of the ongoing monitoring plan."


def test_a_block_ends_at_the_next_section_not_at_a_line_that_merely_starts_like_a_heading():
    """2026-10, finding 2025-017: the agency's own line 'Schedule of Expenditures of Federal
    Awards (SEFA).' is not the SEFA heading, so the block runs on to its Anticipated Completion
    Date line."""
    heading, runs = next((h, r) for h, r in blocks("2026-10") if h.startswith("2025-017"))
    assert runs[-1].splitlines()[-1] == "Anticipated Completion Date: September 30, 2026"


@pytest.mark.parametrize("rid,last", [
    ("2020-14", "Anticipated Completion Date: February 27, 2020"),
    ("2021-13", "Anticipated Completion Date:  December 31, 2021"),
    ("2022-18", "Anticipated Completion Date:  August 31, 2022"),
    ("2026-10", "Anticipated Completion Date: August 1, 2026"),
])
def test_the_last_current_finding_response_does_not_swallow_the_federal_schedule(rid, last):
    """The block after the last finding of the current-findings run used to run on into the
    Schedule of Expenditures of Federal Awards (875 lines in 2020-14)."""
    cur = [r for h, r in blocks(rid) if not h.startswith("Finding ")]
    assert cur[-1][-1].splitlines()[-1] == last


def test_2023_33_view_of_responsible_officials():
    (heading, runs), = blocks("2023-33")
    assert heading.startswith("2023‐001 Unclaimed Proper")
    assert [l.replace("\xa0", " ") for l in runs[0].splitlines()] == [
        "View of Responsible Officials:", "We concur with the recommendation as stated."]


def test_pointer_label_is_not_a_response():
    """2026-12: 'Agency Response: See page 5 of this schedule.' twice -- a pointer."""
    assert blocks("2026-12") == []


# --- 2021-09: a letter whose body is State response blocks ----------------------------------

def test_2021_09_is_a_letter_quoted_whole_and_its_state_response_blocks_are_inside_it():
    text = snap("2021-09")
    span = ing.letter_span(text)
    assert span and span[2] == "self"
    letter = span[3].splitlines()
    assert letter[0] == "Dear Secretary Fagan:"
    assert letter[-1] == "Director, Oregon Department of Human Services"
    assert sum(1 for l in letter if re.match(r"State [Rr]espo\s?nse:", l)) == 9
    # labels inside the letter are not quoted a second time
    assert ing.find_inline_blocks(text, (span[0], span[1])) == []


def test_a_governors_request_to_the_secretary_is_not_a_response_letter():
    """2021-21 contains 'Dear Secretary Clarno:' (the Governor asking for the audit)."""
    assert ing.letter_span(snap("2021-21")) is None


# --- parts and rendering -------------------------------------------------------------------

def test_letter_first_then_inline_blocks_outside_it():
    letter = ("Secretary of State, Audits Division\n255 Capitol St NE\nSalem, OR 97310\n"
              "Dear Mr. Memmott,\nThis letter provides a written response to the Audits "
              "Division's final draft.\nWe agree.\nSincerely,\nA. Director\nAudit Team\n")
    inline = ("2024-001 Agency X\nA finding title\nSignificant Deficiency\nbody\n"
              "MANAGEMENT RESPONSE:\nWe agree.\n2024-002 Agency Y\n")
    parts = ing.find_response_parts(inline + letter)
    assert parts[0][0] is None and parts[0][1][0].startswith("Dear Mr. Memmott,")
    assert parts[1][0] == "2024-001 Agency X A finding title"
    assert parts[1][1] == ["MANAGEMENT RESPONSE:\nWe agree."]


def test_render_is_unchanged_for_a_letter_and_headed_for_inline_blocks():
    assert ing.render_response([(None, ["a\nb"])]) == "> a\n> b\n"
    out = ing.render_response([("2024-001 Agency X", ["l1\nl2", "l3"]), (None, ["z"])])
    assert out == "#### 2024-001 Agency X\n\n> l1\n> l2\n\n> l3\n\n> z\n"


def test_at_a_glance_says_the_response_is_given_per_finding():
    import yaml
    src = next(s for s in yaml.safe_load(ing.MANIFEST.read_text())["sources"]
               if s["id"] == "2022-18")
    doc = ing.build_document(src, snap("2022-18"), "0" * 64, "2022-07-01")
    assert "agency_response: present_in_text" in doc
    assert "- Agency response: included below, quoted from the report; given per finding" in doc
    assert "THE REPORT STATES ONE EXISTS" not in doc
    assert "\n## Agency response\n" in doc and "\n#### 2021-001 " in doc
