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


def test_2026_11_first_page_note():
    (kind, glance, note), = notes("2026-11")
    assert kind == "first-page"
    assert "first page" in note and "no text layer" in note


def test_2020_46_last_page_note_names_the_page_markers():
    (kind, glance, note), = notes("2020-46")
    assert kind == "last-page"
    assert "Page 5 of 6" in note and "no text layer" in note


def test_2022_34_italics_note_quotes_the_letters_own_sentence():
    (kind, glance, note), = notes("2022-34")
    assert kind == "italics"
    assert "Key excerpts from the report" in note and "are provided in italics" in note
    assert "not marked" in note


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
