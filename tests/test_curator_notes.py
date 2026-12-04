"""issue #73: a response section that reads as complete but is not needs a curator note, written
by the generator from the extracted text, never by hand.

  2026-11  the letter's first page has no text layer (the snapshot jumps to the page-2 header)
  2020-46  the letter numbers its pages 'Page N of 6'; the text ends at page 5
  2022-34  the letter says its key excerpts from another report 'are provided in italics', and
           the extracted text marks no italics

Every expectation below was read off the committed snapshots, not produced by the finder.
"""
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import check_guardrails as cg                                     # noqa: E402
import ingest_audits as ing                                       # noqa: E402

SNAP = ROOT / "_meta" / "snapshots"


def snap(rid):
    return (SNAP / f"{rid}.txt").read_text(encoding="utf-8")


def source(rid):
    return next(s for s in yaml.safe_load(ing.MANIFEST.read_text())["sources"] if s["id"] == rid)


def doc(rid):
    return ing.build_document(source(rid), snap(rid), "0" * 64, "2026-01-01")


def notes(rid):
    return ing.curator_notes(snap(rid), ing.letter_span(snap(rid)))


def section(text, name):
    return cg.sections(text).get(name)


def test_2026_11_first_page_note_states_an_inference_not_a_fact():
    (kind, glance, note), = notes("2026-11")
    assert kind == "first-page"
    assert glance == ("but INCOMPLETE: the text layer holds no text for the letter's first page")
    assert "The text layer holds no text for the letter's first page" in note
    assert "March 9, 2026 Page | 2" in note            # the running header the text begins at
    assert "probably" in note
    assert "has no text layer" not in note              # never "the PDF has no text layer"


def test_2020_46_last_page_note_names_the_page_markers_and_says_inferred():
    (kind, glance, note), = notes("2020-46")
    assert kind == "last-page"
    assert glance == ("but INCOMPLETE: the page markers in the letter stop at \"Page 5 of 6\"")
    assert "the page markers stop at \"Page 5 of 6\"" in note
    assert "holds nothing for the remaining 1 page(s)" in note and "probably" in note
    assert "have no text layer" not in note


def test_2022_34_note_quotes_the_letters_own_words_about_the_actuarial_review():
    (kind, glance, note), = notes("2022-34")
    assert kind == "italics"
    assert "Key excerpts from the report are provided in italics" in note
    assert ("\"The following is from the executive summary of the actuarial review which "
            "describes both the high-level findings as well as suggested items for "
            "consideration.\"") in note
    assert "not marked" in note
    assert "executive summary of the actuarial review" in glance


# --- the first-page note depends on the letter's first page being absent, not on the path ---

def _with_synthetic_first_page():
    """2026-11's snapshot with a first page inserted above the page-2 header: date, address,
    a salutation and a sentence. The lead-in is still the only anchor (no opener sentence, no
    recipient block the finder knows), but the letter's first page IS in the text."""
    ls = snap("2026-11").split("\n")
    at = next(i for i, l in enumerate(ls) if l.strip().endswith("Page | 2"))
    first = ["March 1, 2026", "Secretary Tobias Read",
             "Audits Division, 255 Capitol St NE, Salem, OR 97310",
             "Dear Director Memmott:",
             "Thank you for the opportunity to respond to the review of your department."]
    return "\n".join(ls[:at] + first + ls[at:])


def test_a_leadin_letter_whose_first_page_is_present_starts_at_its_salutation_and_has_no_note():
    text = _with_synthetic_first_page()
    span = ing.letter_span(text)
    assert span and span[2] == "leadin"
    assert span[3].splitlines()[0] == "Dear Director Memmott:"
    assert ing.curator_notes(text, span) == []


# --- a letter whose page markers reach the last page has no note ---------------------------

def test_a_letter_with_every_page_marker_through_page_n_of_n_gets_no_note():
    body = "Dear X,\nPage 1 of 3\nbody\nPage 2 of 3\nbody\nPage 3 of 3\nSincerely"
    assert ing.curator_notes(body, (0, 7, "opener", body)) == []
    short = body.replace("Page 3 of 3", "Page 2 of 3")
    (kind, _, note), = ing.curator_notes(short, (0, 7, "opener", short))
    assert kind == "last-page" and "\"Page 2 of 3\"" in note


@pytest.mark.parametrize("rid", ["2020-01", "2024-27", "2026-28", "2021-09", "2023-24"])
def test_a_complete_letter_gets_no_note(rid):
    """2020-01 answers all five recommendations (RECOMMENDATION 1..5 in the snapshot) and
    carries no page markers: nothing in its text shows a missing page."""
    assert notes(rid) == []
    assert "## Curator notes" not in doc(rid)


@pytest.mark.parametrize("rid", ["2026-11", "2020-46", "2022-34"])
def test_the_report_carries_the_note_after_full_text_and_qualifies_the_at_a_glance_line(rid):
    d = doc(rid)
    assert d.index("\n## Full text\n") < d.index("\n## Curator notes\n")
    cn = section(d, "Curator notes")
    assert cn and (source(rid).get("source_url") or source(rid)["url"]) in cn
    line = next(l for l in d.splitlines() if l.startswith("- Agency response:"))
    assert line != "- Agency response: included below, quoted from the report"
    assert "Curator notes" in line
    # the Full text stays verbatim: the note is not inside it
    assert "Curator notes" not in section(d, "Full text")


def test_2026_11_still_says_included_only_with_the_qualification():
    line = next(l for l in doc("2026-11").splitlines() if l.startswith("- Agency response:"))
    assert line.startswith("- Agency response: included below, quoted from the report, but ")


def test_the_guardrails_accept_a_curator_notes_section():
    d = doc("2020-46")
    fm = yaml.safe_load(d.split("---", 2)[1])
    assert cg.check_response(fm, cg.sections(d)) == []


def test_report_date_is_computed_by_one_function_for_both_paths():
    import inspect
    assert "report_month" not in inspect.getsource(ing.main)
    assert ing.report_date_for({"report_year": 2020, "report_month": "12 - December"}, "2020-46") \
        == "2020-12-01"
    assert ing.report_date_for({}, "2020-46") == "2020-01-01"
