"""issue #70: `## Agency response` quoted a page footer ("Read the full audit report at
sos.oregon.gov/audits") in five 2026 reports, because RESPONSE_HEAD matched the label on the
one-page highlights sheet and find_section() stopped at the next heading-like line.

Every text here is read from the committed snapshot in `_meta/snapshots/`, never typed:

  affected    2026-28, 2026-19 (three footer lines in the section), 2026-20 (two response
              letters), 2025-14 and 2026-06 (same highlights-sheet label with a QR-code
              footer, section silently empty)
  layouts     2020-01 (2020 letter, 'Audit Team' back matter), 2024-02 (letter that "serves
              as" the response), 2026-11 (letter first page lost in extraction)
  unaffected  2023-10, 2025-17 (a real 'Management Response' heading -- must still be
              found, unchanged), 2021-01 (no response at all)
"""
import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

import ingest_audits as ing                                      # noqa: E402

SNAP = ROOT / "_meta" / "snapshots"
FOOTER = re.compile(r"read the full audit report", re.I)


def snap(rid: str) -> str:
    return (SNAP / f"{rid}.txt").read_text(encoding="utf-8")


def squash(s: str) -> str:
    return " ".join(s.split())


AFFECTED = ["2026-28", "2026-19", "2026-20", "2026-26", "2026-27", "2025-14", "2026-06"]
LAYOUTS = ["2020-01", "2024-02", "2026-11"]


@pytest.mark.parametrize("rid", AFFECTED + LAYOUTS)
def test_response_is_a_letter_not_the_footer(rid):
    text = snap(rid)
    resp = ing.find_response(text)
    assert resp, f"{rid}: the report has a response letter in its text layer"
    assert not FOOTER.search(resp), f"{rid}: highlights-sheet footer taken for the response"
    # verbatim: the whole section is a contiguous run of the snapshot's own lines
    assert squash(resp) in squash(text)
    # a letter, not a stub
    assert len(resp.splitlines()) > 30


@pytest.mark.parametrize("rid", ["2026-28", "2026-19", "2025-14", "2026-06", "2020-01"])
def test_letter_starts_at_salutation_and_stops_before_back_matter(rid):
    resp = ing.find_response(snap(rid))
    first = resp.splitlines()[0]
    assert re.match(r"(D\s*$|Dear\b)", first), first
    # nothing of the Audits Division's own back matter is claimed as the agency's words
    assert "About the Secretary of State Audits Division" not in resp
    assert "This report is intended to promote" not in resp
    assert "Copies may be obtained from" not in resp
    assert not re.search(r"^Audit [Tt]eam\s*$", resp, re.M)


def test_2026_28_exact_endpoints():
    resp = ing.find_response(snap("2026-28"))
    lines = resp.splitlines()
    assert lines[0] == "Dear Mr. Bergmann,"
    assert lines[1].startswith("This letter provides a written response to the Audits Division")
    assert lines[-1] == "Director Enterprise Information Services"


def test_2026_20_keeps_both_letters():
    """2026-20 carries two agencies' letters; the section runs from the first to the end of
    the second, never stopping at the first."""
    resp = ing.find_response(snap("2026-20"))
    assert len(re.findall(r"^Dear Mr\. Bergmann,", resp, re.M)) == 2


@pytest.mark.parametrize("rid", ["2023-10", "2025-17"])
def test_real_heading_section_is_unchanged(rid):
    """A genuine 'Management Response' heading keeps working, byte for byte as committed."""
    committed = (ROOT / "reports" / f"{rid}.md").read_text(encoding="utf-8")
    quoted = re.search(r"^## Agency response\n\n_Quoted[^\n]*\n\n(.*?)(?=^## )", committed,
                       re.M | re.S).group(1).strip()
    expect = "\n".join(l[2:] for l in quoted.splitlines())
    # no slice: a heading section that grew past 60 lines would show here
    assert ing.find_response(snap(rid)) == expect


def test_no_response_found_where_the_report_has_none():
    assert ing.find_response(snap("2021-01")) is None


def test_bare_pointer_is_not_a_response():
    """2020-25: 'Agency Response / See agency response on page 18.' -- a pointer to a
    letter that is not in the text layer. Not a response, and the state says so."""
    text = snap("2020-25")
    assert ing.find_response(text) is None
    assert ing.RESPONSE_POINTER.search(text)


def test_highlights_label_alone_is_not_a_response():
    text = snap("2025-14")
    label = ing.RESPONSE_HEAD.search(text)
    assert label, "fixture check: the sheet label is there"
    assert ing.find_response(text[:label.end() + 400]) is None   # the sheet, no letter


# --- review of #70: back cover, recipient-block letters, --from-snapshots -------------------

BACK_COVER_2024 = ["2024-27", "2024-28", "2024-29", "2024-34"]


@pytest.mark.parametrize("rid", BACK_COVER_2024)
def test_2024_back_cover_is_not_the_agencys_words(rid):
    """2024 back cover is 'Secretary of State LaVonne Griffin -Valade' (extraction put a
    space before the hyphen) then 'Audits Director Kip R. Memmott'. Names vary by year, so
    the rule is the pair of lines, not any one name."""
    text = snap(rid)
    resp = ing.find_response(text)
    assert resp
    assert "Audits Director" not in resp
    assert not re.search(r"^Secretary of State\b", resp, re.M)
    # the section stops exactly where the back cover starts
    after = text.split(resp, 1)[1].lstrip("\n").splitlines()
    assert after[0].startswith("Secretary of State")
    assert after[1].startswith("Audits Director")


def test_2024_27_exact_end():
    resp = ing.find_response(snap("2024-27"))
    assert resp.splitlines()[-2:] == ["Fariborz Pakseresht, Director",
                                      "Oregon Department of Human Services"]


def test_no_section_in_the_corpus_ends_in_audits_division_back_matter():
    for f in sorted(SNAP.glob("*.txt")):
        resp = ing.find_response(f.read_text(encoding="utf-8"))
        if not resp:
            continue
        tail = [l.strip() for l in resp.splitlines()[-3:]]
        assert not any(l.startswith("Audits Director") for l in tail), f.stem
        assert not any(re.match(r"Secretary of State\s+\S", l) for l in tail), f.stem
        assert not any(BACK.match(l) for l in tail), f.stem


BACK = re.compile(r"^(?:Audit [Tt]eam|This report is intended.*|Copies may be obtained.*"
                  r"|Oregon Audits Division)$")


@pytest.mark.parametrize("rid,first,last", [
    ("2022-11", "Dear Mr. Memmott:", "Director"),
    ("2022-29", "To whom it may concern,", None),
    ("2023-17", None, None),
])
def test_letter_addressed_in_a_recipient_block(rid, first, last):
    """Letters with no 'written response to the Audits Division' sentence, found by their
    recipient block: 'Secretary of State[,] Audits Division' + Salem 97xxx address."""
    text = snap(rid)
    resp = ing.find_response(text)
    assert resp, rid
    assert resp in text
    if first:
        assert resp.splitlines()[0] == first
    if last:
        assert resp.splitlines()[-1] == last
    assert not FOOTER.search(resp)


def test_2023_17_starts_after_the_address_block():
    resp = ing.find_response(snap("2023-17"))
    assert resp.splitlines()[0] == "R"


def test_recipient_block_does_not_take_an_auditors_letter():
    """A block that merely mentions the division, with no Salem address + salutation after
    it, is not a letter."""
    assert ing.find_response("Secretary of State Audits Division\nwe found that\nmore text\n") is None


def _only(rid):
    import yaml
    srcs = yaml.safe_load(ing.MANIFEST.read_text())["sources"]
    return [s for s in srcs if s["id"] == rid]


def test_from_snapshots_keeps_retrieved_and_is_idempotent(tmp_path, monkeypatch):
    rid = "2024-27"
    out = tmp_path / "reports"
    out.mkdir()
    committed = (ROOT / "reports" / f"{rid}.md").read_text(encoding="utf-8")
    (out / f"{rid}.md").write_text(committed, encoding="utf-8")
    monkeypatch.setattr(ing, "OUT_DIR", out)
    assert ing.rerender_from_snapshots(_only(rid)) == 0
    new = (out / f"{rid}.md").read_text(encoding="utf-8")
    keep = lambda t, k: re.search(rf"^{k}: .*$", t, re.M).group(0)       # noqa: E731
    assert keep(new, "retrieved") == keep(committed, "retrieved")
    assert keep(new, "source_sha256") == keep(committed, "source_sha256")
    assert new == committed          # the committed report is what the finder produces


def test_from_snapshots_raises_on_sha_mismatch(tmp_path, monkeypatch, capsys):
    rid = "2024-27"
    out = tmp_path / "reports"
    out.mkdir()
    committed = (ROOT / "reports" / f"{rid}.md").read_text(encoding="utf-8")
    bad = re.sub(r"^source_sha256: (\S+)$", "source_sha256: " + "0" * 64, committed,
                 count=1, flags=re.M)
    (out / f"{rid}.md").write_text(bad, encoding="utf-8")
    monkeypatch.setattr(ing, "OUT_DIR", out)
    assert ing.rerender_from_snapshots(_only(rid)) == 1       # failed, non-zero
    assert "does not hash to the report's source_sha256" in capsys.readouterr().err
    assert (out / f"{rid}.md").read_text(encoding="utf-8") == bad   # nothing written
