"""One synthetic fixture for each rule of the response finders that no real snapshot pins.

The #72-#74 review (2026-12-03) deleted each rule in a copy and found these survived the
targeted tests: only the all-254 currency check noticed (or nothing did). Every fixture here
fails when its rule is removed, and the comment on each says which rule that is.
"""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import ingest_audits as ing                                       # noqa: E402

SNAP = ROOT / "_meta" / "snapshots"


def snap(rid):
    return (SNAP / f"{rid}.txt").read_text(encoding="utf-8")


HEAD = "2024-001 Agency X\nA finding title\nSignificant Deficiency\nbody text\n"


def inline(text, skip=None):
    return ing.find_inline_blocks(text, skip)


# --- inline blocks ---------------------------------------------------------------------------

def test_a_block_ends_at_the_back_matter():
    """Rule: the back-matter stop (`_is_back_matter`) in the inline loop."""
    text = HEAD + "MANAGEMENT RESPONSE:\nWe agree.\nAudit Team\nJane Doe\n"
    assert inline(text) == [("2024-001 Agency X A finding title",
                             ["MANAGEMENT RESPONSE:\nWe agree."])]


def test_a_block_ends_at_the_next_label_even_without_a_finding_id_between():
    """Rule: the `INLINE_LABEL` stop. Without it, two labels in a row make one block."""
    text = HEAD + "MANAGEMENT RESPONSE:\nWe agree.\nMANAGEMENT RESPONSE:\nWe partly agree.\n"
    got = inline(text)
    assert [r for _, r in got] == [["MANAGEMENT RESPONSE:\nWe agree."],
                                   ["MANAGEMENT RESPONSE:\nWe partly agree."]]


def test_a_lone_furniture_line_at_the_end_of_a_block_is_not_quoted():
    """Rule: trailing furniture is popped, including ONE line the group splitter would keep."""
    text = HEAD + "MANAGEMENT RESPONSE:\nWe agree.\nState of Oregon\n2024-002 Agency Y\n"
    (_, runs), = inline(text)
    assert runs == ["MANAGEMENT RESPONSE:\nWe agree."]


def test_a_single_furniture_like_line_inside_a_block_is_the_agencys_own_words():
    """Rule: `_split_at_furniture` drops a group only on two furniture lines or one footer."""
    text = HEAD + "MANAGEMENT RESPONSE:\nWe agree.\nState of Oregon\nwill reply by May.\n2024-002 Agency Y\n"
    (_, runs), = inline(text)
    assert runs == ["MANAGEMENT RESPONSE:\nWe agree.\nState of Oregon\nwill reply by May."]


def test_the_schedule_running_header_group_splits_a_block_into_two_runs():
    text = (HEAD + "MANAGEMENT RESPONSE:\nWe agree and\nState of Oregon\nSchedule of Findings and "
            "Questioned Costs\n-78-\nwill reply by May.\n2024-002 Agency Y\n")
    (_, runs), = inline(text)
    assert runs == ["MANAGEMENT RESPONSE:\nWe agree and", "will reply by May."]


def test_labels_inside_the_letter_are_not_blocks():
    """Rule: the `skip` span. 2020-32 holds 21 labels inside its letter; only the all-254
    currency check used to notice them being quoted twice."""
    text = HEAD + "MANAGEMENT RESPONSE:\nWe agree.\n2024-002 Agency Y\n"
    assert inline(text, (4, 6)) == []
    parts = ing.find_response_parts(snap("2020-32"))
    assert len(parts) == 1 and parts[0][0] is None            # the letter alone
    assert inline(snap("2020-32"), (0, 0))                    # without the skip they exist


def test_the_heading_is_found_above_the_label_and_not_from_an_earlier_block():
    """Rule: `floor`. The second label has no finding id of its own; it must not borrow the
    first block's."""
    text = HEAD + "MANAGEMENT RESPONSE:\nWe agree.\nunrelated body\nMANAGEMENT RESPONSE:\nAnother.\n"
    got = inline(text)
    assert got[0][0] == "2024-001 Agency X A finding title"
    assert got[1][0] is None


def test_a_finding_title_may_wrap_over_three_lines():
    """Rule: the heading's three-line title window."""
    text = ("2024-001 Agency X\nline one of the title\nline two of the title\nline three of the "
            "title\nSignificant Deficiency\nMANAGEMENT RESPONSE:\nWe agree.\n")
    (heading, _), = inline(text)
    assert heading == ("2024-001 Agency X line one of the title line two of the title "
                       "line three of the title")


def test_a_title_stops_at_the_classification_line():
    text = ("2024-001 Agency X\nthe title\nMaterial Weakness\nMANAGEMENT RESPONSE:\nWe agree.\n")
    (heading, _), = inline(text)
    assert heading == "2024-001 Agency X the title"


def test_a_pointer_label_is_not_a_response_only_its_first_two_lines_are_read():
    """Rule: `NOT_A_RESPONSE` looks at the body's first two lines, not only the first."""
    text = HEAD + "Agency Response: See page 5 of this schedule.\n2024-002 Agency Y\n"
    assert inline(text) == []
    text = HEAD + "MANAGEMENT RESPONSE:\n• the sheet\nRead the full audit report\n2024-002 Agency Y\n"
    assert inline(text) == []


def test_an_agencys_sentence_about_a_qr_code_in_a_labelled_response_is_a_response():
    """Rule: `NOT_A_RESPONSE` has no bare `QR code` alternative (the highlights sheet's QR
    line carries "full audit report" anyway)."""
    text = HEAD + "MANAGEMENT RESPONSE:\nWe will add a QR code to every placard.\n2024-002 Agency Y\n"
    (_, runs), = inline(text)
    assert runs == ["MANAGEMENT RESPONSE:\nWe will add a QR code to every placard."]


# --- own-line heading blocks -----------------------------------------------------------------

def test_a_heading_block_ends_at_the_auditors_page_footer():
    """Rule: the footer stop in `find_heading_blocks`."""
    text = ("Management Response\nWe agree with the finding.\nOregon Secretary of State | Report "
            "2024-10 | May 2024 | page 4\nmore of the auditor's text\n")
    assert ing.find_heading_blocks(text) == ["We agree with the finding."]


def test_a_heading_block_ends_at_the_footer_companion_line():
    text = ("Management Response\nWe agree with the finding.\nAudits Division June 2025\n"
            "Page 20 Report 2025-17\nmore\n")
    assert ing.find_heading_blocks(text) == ["We agree with the finding."]


def test_a_heading_block_that_never_ends_is_not_returned():
    """Rule: "never guessed". The body runs to the end of the text with no heading, footer or
    contact line after it, so where the agency's words stop is unknown."""
    text = "Management Response\nWe agree with the finding.\nand we will act on it\n"
    assert ing.find_heading_blocks(text) == []
    assert ing.find_heading_blocks(text + "Next Heading Here\n") == [
        "We agree with the finding.\nand we will act on it"]


# --- the letter's end rule ---------------------------------------------------------------------

def test_a_letter_ends_before_the_audits_division_back_matter_pair():
    letter = ("Secretary of State, Audits Division\n255 Capitol St NE\nSalem, OR 97310\n"
              "Dear Mr. Memmott,\nThis letter provides a written response to the Audits "
              "Division's final draft.\nWe agree.\nSincerely,\nA. Director\n"
              "Secretary of State Shemia Fagan\nAudits Director Kip Memmott\n")
    assert ing.find_response_letter(letter).splitlines()[-1] == "A. Director"


def test_a_heading_label_over_a_call_to_action_on_its_second_line_is_not_a_response():
    """Rule: `NOT_A_RESPONSE` in `find_heading_blocks` reads the body's first two lines."""
    text = ("Agency Response\n\u2022 the sheet\nScan the QR code to read the full audit report, "
            "including the agency response, on our website.\nWhat we found\nsome text\n")
    assert ing.find_heading_blocks(text) == []
