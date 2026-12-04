"""issue #70: `## Agency response` quoted a page footer ("Read the full audit report at
sos.oregon.gov/audits") in five 2026 reports, because RESPONSE_HEAD matched the label on the
one-page highlights sheet and find_section() stopped at the next heading-like line.

Every text here is read from the committed snapshot in `_meta/snapshots/`, never typed:

  affected    2026-28, 2026-19 (three footer lines in the section), 2026-20 (two response
              letters), 2025-14 and 2026-06 (same highlights-sheet label with a QR-code
              footer, section silently empty)
  layouts     2020-01 (2020 letter, 'Audit Team' back matter), 2024-02 (letter that "serves
              as" the response), 2026-11 (letter first page lost in extraction)
  heading     2023-10, 2025-17 (a real 'Management Response' heading; reviewed again in #71's
              re-review: 2025-17 had two blocks and the section ran into the auditor's finding)
  unaffected  2021-01 (no response at all)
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


def test_2025_17_both_management_responses_and_nothing_of_the_auditor():
    """2025-17 has two own-line 'Management Response' labels. Each block ends where DEQ's words
    end -- before the auditor's next finding title, and never at a later page footer. The
    merged test (#71) asserted a section that ran 29 lines into the auditor's second finding
    ('Page 20 Report 2025-17' included) and omitted DEQ's second response."""
    text = snap("2025-17")
    blocks = ing.find_heading_blocks(text)
    assert len(blocks) == 2
    first, second = (b.splitlines() for b in blocks)
    assert first[0].startswith("The Oregon Department of Environmental Quality (DEQ) agrees with "
                               "the audit finding")
    assert first[-1] == "Contact Person Responsible for Corrective Actions: Anne Marie Murphy"
    assert second[0].startswith("The Oregon Department of Environmental Quality (DEQ) agrees with "
                                "the finding. During the last three")
    assert second[-1] == "Contact Person Responsible for Corrective Actions: Anne Marie Murphy"
    joined = "\n".join(blocks)
    assert "Page 20 Report 2025-17" not in joined
    assert "Knowledge, skills, and abilities" not in joined
    assert "We recommend department management dedicate" not in joined
    for b in blocks:                       # each block is a contiguous run of the snapshot
        assert b in text


def test_2023_10_response_ends_before_the_appended_annual_report_cover():
    """Review of #71, finding 9: the last line used to be 'VETERANS'  LOAN PROGRAM', the first
    line of ODVA's appended annual-report cover."""
    blocks = ing.find_heading_blocks(snap("2023-10"))
    assert len(blocks) == 1
    assert blocks[0].splitlines()[0].startswith("Management agrees with the audit findings")
    assert blocks[0].splitlines()[-1] == "Procedure Documentation:  Derek Simmons, Controller"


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


# --- review of #71, finding 5: rules whose mutation no test caught but which change real
# reports. Each row is the exact first and last line today, on the real snapshot ------------

@pytest.mark.parametrize("rid,first,last", [
    # opener found, but the letter starts after the recipient block's Salem address
    # (a start anchored on the opener's own line, or an address look-back of 2 lines, moves it)
    ("2022-20", "Re", "Eli Ritchie, ODOC Internal Audits Administrator"),
    ("2023-03", "<Sent via email: kip.r.memmott@sos.oregon.gov>", "Yoni Kahn, OHA Chief of Staff"),
    ("2025-25", "Email: steve.bergmann@sos.oregon.gov", "Level 3 - Restricted"),
    # a letter whose own signature block says "Secretary of State ..." must not end there:
    # the back cover is the PAIR "Secretary of State <Name>" + "Audits Director <Name>"
    ("2021-32", "Dear Mr. Memmott,", "Sandee Hawkins, Director of Application Development"),
    # opener found by looking back up to 10 lines for 'Audits Division' in the recipient block
    ("2021-31", "Director Memmott:", "Department of Consumer and Business Services"),
    ("2022-02", "Mr. Memmott,", "Oregon State Police"),
    ("2023-02", "D", "Matthew Owens, Audit Division, Secretary of State"),
])
def test_letter_endpoints_pinned_on_the_reports_that_depend_on_each_rule(rid, first, last):
    lines = ing.find_response(snap(rid)).splitlines()
    assert lines[0] == first
    assert lines[-1] == last


def test_2026_28_highlights_label_alone_yields_no_heading_block():
    """The finding-5 mutants 'drop the footer filter' and 'heading before letter' masked each
    other: the heading path was never run alone on the sheet that has a letter AND a label."""
    assert ing.find_heading_blocks(snap("2026-28")) == []
    assert ing.find_response_heading(snap("2026-28")) is None


@pytest.mark.parametrize("body", [
    "Read the full audit report at sos.oregon.gov/audits",
    "• Read the full audit report\nScan the QR code to read the full audit report",
    "Scan the QR code to read the full audit report, including the agency response, on our website.",
])
def test_call_to_action_in_any_form_is_not_a_response(body):
    """Review of #71, finding 3: a bullet glyph or the QR line in front hid the footer from a
    match anchored at the body's first characters."""
    text = "Highlights\nAgency Response\n" + body + "\nWhat we found\nsome text\n"
    assert ing.find_heading_blocks(text) == []


def test_2026_11_letter_starts_after_the_page_2_header_and_keeps_the_two_lines_above_the_leadin():
    lines = ing.find_response(snap("2026-11")).splitlines()
    assert lines[0] == "practices. We appreciate the Audit Division’s work and look forward " \
                       "to ongoing collaboration as"
    assert lines[1] == "we follow through on these commitments."
    assert lines[2] == "Below is our detailed response to each recommendation in the audit."


# Rules with no instance in any of the 254 snapshots, kept because each guards a layout the
# division's own template could produce tomorrow and each has a synthetic fixture here.

def test_opener_without_the_divisions_name_in_a_recipient_block_is_not_a_letter():
    """A report quoting 'written response to the Audits Division' in prose (no address block
    naming the division above it) is not a response letter."""
    text = "intro line\nsome finding text that mentions\nthis letter provides a written response " \
           "to the Audits Division in passing.\nmore text\n"
    assert ing.find_response_letter(text) is None


@pytest.mark.parametrize("stop", [
    "ABOUT THE SECRETARY OF STATE AUDITS DIVISION",
    "Copies may be obtained from:",
    "Oregon Audits Division",
])
def test_each_back_matter_line_ends_a_letter_on_its_own(stop):
    letter = ("Secretary of State, Audits Division\n255 Capitol St NE\nSalem, OR 97310\n"
              "Dear Mr. Memmott,\nThis letter provides a written response to the Audits "
              "Division's final draft.\nWe agree.\nSincerely,\nA. Director\n")
    resp = ing.find_response_letter(letter + stop + "\nthe division's own words\n")
    assert resp.splitlines()[-1] == "A. Director"
    assert stop not in resp


# --- review of #71, finding 4: every generated file needs a currency check -----------------

def test_from_snapshots_check_writes_nothing_and_passes_on_a_current_report(tmp_path, monkeypatch):
    rid = "2024-27"
    out = tmp_path / "reports"
    out.mkdir()
    committed = (ROOT / "reports" / f"{rid}.md").read_text(encoding="utf-8")
    (out / f"{rid}.md").write_text(committed, encoding="utf-8")
    monkeypatch.setattr(ing, "OUT_DIR", out)
    assert ing.rerender_from_snapshots(_only(rid), check=True) == 0


def test_from_snapshots_check_fails_on_a_report_edited_by_hand_and_leaves_it(tmp_path, monkeypatch,
                                                                              capsys):
    rid = "2022-18"
    out = tmp_path / "reports"
    out.mkdir()
    committed = (ROOT / "reports" / f"{rid}.md").read_text(encoding="utf-8")
    edited = committed.replace("- Agency response: included below, quoted from the report; "
                               "given per finding", "- Agency response: none indicated", 1)
    assert edited != committed
    (out / f"{rid}.md").write_text(edited, encoding="utf-8")
    monkeypatch.setattr(ing, "OUT_DIR", out)
    assert ing.rerender_from_snapshots(_only(rid), check=True) == 1
    assert (out / f"{rid}.md").read_text(encoding="utf-8") == edited          # nothing written
    err = capsys.readouterr()
    assert rid in err.err and "--from-snapshots" in err.err


def test_from_snapshots_check_fails_on_a_finder_change_not_yet_rendered(tmp_path, monkeypatch):
    """The failure the check exists for: the finder changes, the reports are not re-rendered."""
    rid = "2025-17"
    out = tmp_path / "reports"
    out.mkdir()
    (out / f"{rid}.md").write_text((ROOT / "reports" / f"{rid}.md").read_text(encoding="utf-8"),
                                   encoding="utf-8")
    monkeypatch.setattr(ing, "OUT_DIR", out)
    monkeypatch.setattr(ing, "find_heading_blocks", lambda text: [])
    assert ing.rerender_from_snapshots(_only(rid), check=True) == 1


def test_every_committed_report_is_what_the_generator_renders():
    """All 254, byte for byte (a normal ingest and the re-render are the same function)."""
    import yaml
    sources = yaml.safe_load(ing.MANIFEST.read_text())["sources"]
    assert len(sources) == 254
    assert ing.rerender_from_snapshots(sources, check=True, complete=True) == 0


def test_check_fails_on_a_report_file_with_no_manifest_entry(tmp_path, monkeypatch, capsys):
    """The walk is over the manifest, so a stray reports/<id>.md was never looked at (review of
    #72-#74: a copy of 2023-10 as 9999-99 passed). With `complete=True` (no --only/--limit) it
    fails and names the file; a partial run (--only) must not fail on the files it skips."""
    out = tmp_path / "reports"
    out.mkdir()
    for rid in ("2024-27", "2023-10"):
        (out / f"{rid}.md").write_text(
            (ROOT / "reports" / f"{rid}.md").read_text(encoding="utf-8"), encoding="utf-8")
    (out / "9999-99.md").write_text(
        (ROOT / "reports" / "2023-10.md").read_text(encoding="utf-8"), encoding="utf-8")
    monkeypatch.setattr(ing, "OUT_DIR", out)
    both = _only("2024-27") + _only("2023-10")
    assert ing.rerender_from_snapshots(both, check=True, complete=True) == 1
    assert "9999-99" in capsys.readouterr().err
    assert ing.rerender_from_snapshots(both, check=True) == 0          # a partial run ignores it
    (out / "9999-99.md").unlink()
    assert ing.rerender_from_snapshots(both, check=True, complete=True) == 0
