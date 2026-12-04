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

# the blocks each report must yield: one per label line (grep -c) that answers a CURRENT finding;
# the prior-year schedule's status responses are not quoted (see PRIOR_YEAR below)
COUNTS = {"2020-14": 24, "2021-13": 40, "2022-18": 37, "2023-21": 67, "2024-14": 45,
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


# The prior-year schedule: the departments' status responses to the PREVIOUS audits' findings.
# Counted in the snapshot text, independently of the finder (whitespace-normalised, from the
# first "This section includes the current status ..." line to the end):
#   2020-14 "Agency response:"  30     the others "The agency[’s] response is as follows:"
PRIOR_YEAR = {"2020-14": 30, "2021-13": 25, "2022-18": 32, "2023-21": 25, "2024-14": 52,
              "2025-10": 45, "2026-10": 35}


@pytest.mark.parametrize("rid,n", sorted(PRIOR_YEAR.items()))
def test_prior_year_status_responses_are_counted_not_quoted(rid, n):
    assert ing.prior_year_status_responses(snap(rid)) == n
    text = snap(rid)
    assert ing.find_response_parts(text)
    for heading, runs in blocks(rid):
        assert not (heading or "").startswith("Finding "), (rid, heading)


def test_no_prior_year_status_response_is_quoted_in_2020_14():
    quoted = "\n".join(r for _, runs in blocks("2020-14") for r in runs)
    assert not re.search(r"^Agency response:", quoted, re.M)


def test_a_report_without_a_prior_year_schedule_has_no_count():
    assert ing.prior_year_status_responses(snap("2023-33")) is None
    assert ing.prior_year_status_responses(snap("2026-28")) is None


@pytest.mark.parametrize("rid", sorted(PRIOR_YEAR))
def test_every_real_prior_year_heading_in_the_snapshot_matches_the_pattern(rid):
    """The line above each 'This section includes the current status ...' introduction is the
    Audits Division's heading; PRIOR_YEAR_HEAD once missed 'Prior Year Federal Award Findings
    and Questioned Costs' (2020-14 line 2903), so a block ran into it."""
    ls = [" ".join(l.split()) for l in snap(rid).split("\n")]
    heads = [ls[i - 1] for i, l in enumerate(ls) if l.startswith("This section includes the current")]
    assert len(heads) == 2 and {h.split(" Findings")[0] for h in heads} == {
        "Prior Year Financial Statement", "Prior Year Federal Award"}
    assert all(ing.PRIOR_YEAR_HEAD.match(h) for h in heads), heads


def test_2020_14_finding_2017_009_is_in_the_prior_year_schedule_and_is_not_quoted():
    """Its block used to end with the Audits Division's heading and introduction, quoted as
    the Oregon Liquor Control Commission's words. The whole schedule is now left out."""
    assert not any("2017-009" in (h or "") for h, _ in blocks("2020-14"))
    for _, runs in blocks("2020-14"):
        assert "Prior Year" not in "\n".join(runs)


@pytest.mark.parametrize("heading", [
    "Prior Year Federal Award Findings and Questioned Costs",
    "Prior Year Financial Statement Findings",
])
def test_the_real_prior_year_headings_end_a_block(heading):
    text = ("2024-001 Agency X\nA title\nMANAGEMENT RESPONSE:\nWe agree.\n"
            "Anticipated Completion Date: May 1, 2025\n" + heading + "\n"
            "This section includes the current status reported by the department of all\n"
            "2023-001 Agency Y\n")
    (_, runs), = ing.find_inline_blocks(text)
    assert runs == ["MANAGEMENT RESPONSE:\nWe agree.\nAnticipated Completion Date: May 1, 2025"]


def test_the_introduction_line_ends_a_block_even_when_the_heading_is_missing():
    text = ("2024-001 Agency X\nA title\nMANAGEMENT RESPONSE:\nWe agree.\n"
            "This section includes the current status reported by the department of all\n"
            "federal audit findings\n")
    (_, runs), = ing.find_inline_blocks(text)
    assert runs == ["MANAGEMENT RESPONSE:\nWe agree."]


@pytest.mark.parametrize("rid", sorted(COUNTS))
def test_no_quoted_line_is_in_the_auditors_voice(rid):
    """Independent of the finder's own stop patterns."""
    bad = re.compile(r"^(?:This section includes|Prior Year .*Findings|Section [IVX]+\b"
                     r"|We recommend|Criteria:|Condition:|Cause:|Status:)")
    for heading, runs in blocks(rid):
        for run in runs:
            for line in run.splitlines():
                assert not bad.match(" ".join(line.split())), (rid, heading, line)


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
    out = ing.render_response([("2024-001 Agency X", ["l1\nl2", "l3"]), ("2024-002 Agency Y", ["z"])])
    # between the runs of ONE block a marked, non-quoted line says lines were cut there
    assert out == ("#### 2024-001 Agency X\n\n> l1\n> l2\n\n"
                   "*[page break in the report; the page header and footer are omitted here "
                   "and are in the Full text]*\n\n> l3\n\n"
                   "#### 2024-002 Agency Y\n\n> z\n")


def test_unheaded_blocks_are_told_apart_by_a_generator_label_not_an_invented_id():
    out = ing.render_response([(None, ["a"]), (None, ["b"]), ("2024-001 Agency X", ["c"])])
    assert out == ("*[response block 1 of 2; the report prints each under its own response "
                   "heading]*\n\n> a\n\n"
                   "*[response block 2 of 2; the report prints each under its own response "
                   "heading]*\n\n> b\n\n"
                   "#### 2024-001 Agency X\n\n> c\n")


def test_2025_17_two_blocks_are_distinguishable_from_a_page_break_cut():
    d = _doc("2025-17")
    sec = cg.sections(d)["Agency response"]
    assert sec.count("*[response block ") == 2
    assert "page break in the report" not in sec        # no block of 2025-17 spans a page
    assert "#### " not in sec                           # and no finding id is invented


def test_2022_18_page_break_inside_a_block_is_marked():
    sec = cg.sections(_doc("2022-18"))["Agency response"]
    assert "*[page break in the report; the page header and footer are omitted here and are in the Full text]*" in sec


def test_at_a_glance_says_the_response_is_given_per_finding():
    import yaml
    src = next(s for s in yaml.safe_load(ing.MANIFEST.read_text())["sources"]
               if s["id"] == "2022-18")
    doc = ing.build_document(src, snap("2022-18"), "0" * 64, "2022-07-01")
    assert "agency_response: present_in_text" in doc
    assert "- Agency response: included below, quoted from the report; given per finding" in doc
    assert "THE REPORT STATES ONE EXISTS" not in doc
    assert "\n## Agency response\n" in doc and "\n#### 2021-001 " in doc


# --- the prior-year schedule is counted on the At a glance page ---------------------------

def _doc(rid):
    import yaml
    src = next(s for s in yaml.safe_load(ing.MANIFEST.read_text())["sources"] if s["id"] == rid)
    return ing.build_document(src, snap(rid), "0" * 64, "2022-07-01")


@pytest.mark.parametrize("rid,n", sorted(PRIOR_YEAR.items()))
def test_at_a_glance_counts_the_prior_year_status_responses(rid, n):
    d = _doc(rid)
    glance = d.split("\n## Agency response\n")[0]
    line = next(l for l in glance.splitlines() if l.startswith("- Prior year responses:"))
    assert line == (f"- Prior year responses: the report also prints the departments' status "
                    f"responses to {n} prior-year findings in its prior-year schedule, which is "
                    f"in the Full text and not quoted under Agency response")
    # and the section itself quotes none of them
    sec = cg.sections(d)["Agency response"]
    assert "agency response is as follows" not in sec.lower()
    assert "agency’s response is as follows" not in sec.lower()


def test_a_report_without_a_prior_year_schedule_has_no_such_line():
    assert "Prior year responses" not in _doc("2023-33")
    assert "Prior year responses" not in _doc("2026-28")


def test_the_prior_year_line_is_allowed_by_the_guardrail_and_not_prose():
    d = _doc("2022-18")
    assert cg.check_at_a_glance("2022-18", cg.sections(d)) == []


# --- 2026-12: the report points to a response on another page ------------------------------

def test_a_pointer_to_a_response_on_another_page_is_present_not_extracted():
    """2026-12 prints 'Department Response to Findings' and, twice, 'Agency Response: See page
    5 of this schedule.'; page 5 is not in the text layer, or not cleanly. Silence there would
    read as agreement."""
    d = _doc("2026-12")
    assert "agency_response: present_not_extracted" in d
    line = next(l for l in d.splitlines() if l.startswith("- Agency response:"))
    assert line == ("- Agency response: THE REPORT POINTS TO ONE on another page of its schedule "
                    "(\"Agency Response: See page 5\"), which the text layer does not give "
                    "cleanly — read it at the source URL")
    assert "\n## Agency response\n" not in d


def test_the_pointer_rule_is_a_rule_not_a_report_id():
    text = "Finding 2025-001\nCondition: x\nAgency Response: See page 12 of this schedule.\n"
    assert ing.resp_state_for(text, False) == ("present_not_extracted", "pointer", "Agency Response: See page 12")
    assert ing.resp_state_for(text, True)[0] == "present_in_text"
    assert ing.resp_state_for("nothing here", False)[0] == "none_indicated"


def test_the_scanned_letter_label_says_it_is_inferred_from_the_text_layer():
    d = _doc("2020-05")
    line = next(l for l in d.splitlines() if l.startswith("- Agency response:"))
    assert line == ("- Agency response: THE REPORT STATES ONE EXISTS, but the text layer holds no "
                    "text for it (probably an appended scanned letter) — read it at the source URL")
