#!/usr/bin/env python3
"""Fetch each manifest source, snapshot it, and write reports/<report-no>.md.

  python3 src/ingest_audits.py                 # ingest everything in the manifest
  python3 src/ingest_audits.py --limit 5       # first N, for a smoke run
  python3 src/ingest_audits.py --only 2024-33  # one report
  python3 src/ingest_audits.py --refetch       # ignore cached snapshots
  python3 src/ingest_audits.py --from-snapshots --only 2026-28
                                               # re-render from the committed .txt, no network

HOW THE PDF IS OBTAINED, which is mostly not a download.

240 of 242 sources point at an ORMS WebDrawer viewer page, and ORMS exposes no direct file
endpoint — /Record/<id>/file, /PlayStream/<id>, /Download/<id> and four other spellings all
404 (probed). The document is instead base64-encoded into a <script> in the viewer:

    var myPdfBase64 = 'JVBERi0xLjYN...'      # 'JVBERi0' is '%PDF-1'

So those fetch ~6 MB of HTML to obtain ~2 MB of PDF. The other two are plain PDFs on
sos.oregon.gov, and they are the two most RECENT reports — see fetch_pdf() for all three
shapes, and for why handling only the ORMS one silently loses new publications.

WHAT GETS WRITTEN, and why `## Full text` is the whole document.

corpus-verify-provenance requires every line under `## Full text` to appear IN ORDER in the
snapshot, with >= 0.70 coverage. Quoting selected findings would satisfy that only by
accident and would silently drop the rest of the report. The whole extracted text goes in,
which makes the check exact rather than approximate, and keeps the curator out of deciding
which findings matter -- a decision this corpus must never make (see AGENTS.md).

`## At a glance` carries METADATA ONLY, plus the report's own highlights section quoted
verbatim when it has one. It never contains a sentence about the findings that the report
did not itself write.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import re
import sys
import time
import urllib.request
from pathlib import Path

import yaml
from pypdf import PdfReader

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "src"))

from corpus_toolkit.repo import hash_snapshot, normalize_ws   # noqa: E402
import link_agency_registry as _lar                     # noqa: E402

MANIFEST = REPO_ROOT / "_meta" / "source-manifest.yml"
SNAPSHOTS = REPO_ROOT / "_meta" / "snapshots"
OUT_DIR = REPO_ROOT / "reports"
UA = ("OregonAI-corpus-bot/0.1 (+https://github.com/OregonAI/oregon-audits; "
      "civic corpus ingest)")

B64 = re.compile(r"var myPdfBase64 = '([A-Za-z0-9+/=]+)'")

# Deliberately conservative. A false positive here puts a passage under a heading claiming
# the agency said it, which is worse than having no section at all.
#
# A looser pattern was tried and measured WRONG: it reported 5 of 15 reports as having a
# response, and every extra hit was incidental prose -- "management's responses to our
# inquiries" is audit methodology, not an agency response. Matching a heading on its own
# line is the version that does not invent disputes.
RESPONSE_HEAD = re.compile(
    r"^[ \t]*((?:agency|management|department|division|commission)(?:['’]s)?"
    r"[ \t]+(?:response|comments)"
    r"|response\s+(?:to|from)\s+(?:the\s+)?(?:agency|audit))[ \t]*$",
    re.I | re.M)

# THE REPORT SAYING a response exists. Load-bearing, because a response letter is
# sometimes an appended SCANNED image on agency letterhead: pypdf extracts nothing from
# those pages, and the response is therefore in the PDF but not in our text.
#
# Measured on all 254 snapshots (issue #70, 2026-12-03): 65 reports have a response in
# some form; 56 have it in the text layer (found by find_response) and 9 are
# present_not_extracted -- 7 of those look genuinely scanned (2020-05, 2020-11, 2020-17,
# 2020-25, 2021-14, 2021-21, 2022-21) and 2 (2020-14, 2021-13) carry their responses inline
# as "MANAGEMENT RESPONSE:" text that no finder reads yet. If absence of text were reported
# as absence of a response, this corpus would say disputing agencies stayed silent. That is
# not a gap, it is a wrong answer.
RESPONSE_POINTER = re.compile(
    r"(?:response|responses)\s+can\s+be\s+found"
    r"|response\s+(?:is|are)\s+(?:included|attached|appended)"
    r"|agreed\s+with\s+(?:all\s+of\s+)?(?:our|the)\s+recommendations"
    r"|see\s+(?:the\s+)?agency\s+response\s+on\s+page\s+\d+", re.I)

# THE RESPONSE LETTER, issue #70. Many reports append the agency's response as a letter
# addressed to the Audits Division (measured 2026-12-03: 54 of 254 reports have one in the
# text layer), and that letter has NO "Agency response" heading -- the heading-shaped label
# a reader sees is on the one-page highlights sheet, where it sits above a call to action
# ("Read the full audit report ...") and a QR code. Most of those letters say that they ARE
# the written response to the division:
#     This letter provides a written response to the Audits Division's final draft ...
# 49 of the 54 are found by that sentence. The other five are not: 2020-22, 2022-11, 2022-29
# and 2023-17 are found by their recipient block (RECIPIENT_LINE), and 2026-11 by its lead-in
# (LETTER_LEADIN), because its first page has no text layer.
# Text extraction breaks words across lines ("T\nhis letter", "D\near Mr. ..."), so the
# opener is matched with \s+ between words over the whole text, not line by line.
LETTER_OPENER = re.compile(
    r"written\s+response\s+to\s+(?:the\s+)?(?:Oregon\s+)?"
    r"(?:Secretary\s+of\s+State['’]s\s+)?Audits?\s+Division", re.I)
# Used only when a letter's first page is lost in extraction (2026-11): the letter's own
# lead-in to its per-recommendation responses.
LETTER_LEADIN = re.compile(
    r"Below\s+is\s+our\s+detailed\s+response\s+to\s+each\s+recommendation", re.I)
# The recipient block ends with the division's own address; the salutation follows it.
ADDRESS_END = re.compile(r"Salem,?\s+(?:OR|Oregon)\.?,?\s+97\d{3}\s*$")
# A letter page's running header, e.g. "March 9, 2026   Page | 2" (2026-11).
LETTER_PAGE_HEADER = re.compile(r"^.*\bPage\s*\|\s*\d+$")
# Where the letter stops and the Audits Division's own closing pages begin. Without an
# end, a letter would swallow the division's "About the Audits Division" page, which is
# not the agency's response.
BACK_MATTER = re.compile(
    r"^(?:ABOUT THE SECRETARY OF STATE AUDITS DIVISION"
    r"|Audit [Tt]eam"
    r"|This report is intended to promote.*"
    r"|Copies may be obtained from:?"
    r"|Oregon Audits Division)\s*$", re.I)
# The 2024-2026 reports close with "Secretary of State <Name>" then "Audits Director <Name>"
# (measured: 36 of 254 -- 2024: 10, 2025: 13, 2026: 13; the 2020-2023 reports close with
# "About the Secretary of State Audits Division" / "Copies may be obtained from:", which
# BACK_MATTER above catches). The names change by year and extraction splits tokens
# ("LaVonne Griffin -Valade"), so the rule is the pair of lines, not a name pattern.
BACK_MATTER_SOS = re.compile(r"^Secretary of State\s+\S")
BACK_MATTER_DIRECTOR = re.compile(r"^Audits Director\b")
# A letter that never says "written response to the Audits Division" is found by its
# recipient block instead: a "Secretary of State[,] Audits Division" line, the division's
# Salem 97xxx address within 4 lines, and a salutation or "RE:" line right after it.
RECIPIENT_LINE = re.compile(r"^Secretary of State,?\s+Audits Division\s*$")
RECIPIENT_OPENS = re.compile(r"(?:Dear\b.*|To whom it may concern.*|R|RE\b.*|Re\b.*)$")

# The report's own summary heading, quoted rather than paraphrased.
HIGHLIGHT_HEAD = re.compile(
    r"^[ \t]*(what we found|report highlights|summary|executive summary)[ \t]*$", re.I | re.M)

# Only patterns that state an AUDIT SCOPE period. Bare "fiscal year 2018" is excluded on
# purpose: measured, it matches incidental prose (caseload counts, cited reports) far more
# often than the audited period, and a wrong period is worse than a null one.
PERIOD = re.compile(
    r"for the (?:fiscal )?(?:year|biennium|period)s?\s+end(?:ed|ing)\s+"
    r"([A-Z][a-z]+ \d{1,2},? \d{4})"
    r"|fiscal years?\s+(20\d\d)\s*(?:and|through|-|–)\s*(20\d\d)",
    re.I)

MONTHS = {m: i for i, m in enumerate(
    ["january", "february", "march", "april", "may", "june", "july",
     "august", "september", "october", "november", "december"], 1)}


def fetch_pdf(url: str, dest: Path, refetch: bool) -> bytes:
    """THREE upstream URL shapes, and assuming one of them loses reports.

    Found the hard way: a first full run failed on exactly three sources, and each was a
    shape this function did not handle.

      .../Recordhtml/<id>   the ORMS viewer, PDF base64-encoded inside a <script>. 239/242.
      .../Record/<id>       the ORMS metadata page — 13 KB, no payload. Rewritten to
                            Recordhtml, which is the same record.
      .../Documents/*.pdf   a plain PDF on sos.oregon.gov. Only 2 of 242 sources, but they
                            are the two most RECENT reports, so a fetcher that only speaks
                            ORMS would quietly stop working as the division publishes.
    """
    if dest.is_file() and not refetch:
        return dest.read_bytes()

    if "/ORSOSWebDrawer/Record/" in url:
        url = url.replace("/ORSOSWebDrawer/Record/", "/ORSOSWebDrawer/Recordhtml/")

    req = urllib.request.Request(url, headers={"User-Agent": UA})
    body = urllib.request.urlopen(req, timeout=180).read()

    if body.startswith(b"%PDF"):
        raw = body
    else:
        m = B64.search(body.decode("utf-8", "replace"))
        if not m:
            raise ValueError("neither a PDF nor an ORMS viewer with a myPdfBase64 payload")
        raw = base64.b64decode(m.group(1))
    if not raw.startswith(b"%PDF"):
        raise ValueError(f"payload is not a PDF (starts {raw[:8]!r})")
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(raw)
    return raw


def page_furniture(pages: list[list[str]]) -> tuple[set[str], set[str]]:
    """Lines repeated at the top/bottom of most pages: letterhead, banners, footers.

    Same idea as oregon-records-retention's ingester. A line only counts as furniture if it
    appears on more than half the pages -- a threshold that keeps a genuine repeated heading
    in a short report from being stripped as chrome.
    """
    if len(pages) < 4:
        return set(), set()
    top, bot = {}, {}
    for p in pages:
        for l in [x.strip() for x in p[:3] if x.strip()]:
            top[l] = top.get(l, 0) + 1
        for l in [x.strip() for x in p[-3:] if x.strip()]:
            bot[l] = bot.get(l, 0) + 1
    half = len(pages) / 2
    return ({l for l, n in top.items() if n > half},
            {l for l, n in bot.items() if n > half})


def is_page_number(line: str, npages: int) -> bool:
    s = line.strip()
    return bool(re.fullmatch(r"(page\s+)?\d{1,3}(\s*(of|/)\s*\d{1,3})?", s, re.I)) and \
        len(s) <= 16 and npages > 1


def extract_text(pdf_path: Path) -> str:
    reader = PdfReader(str(pdf_path))
    pages = [(p.extract_text() or "").splitlines() for p in reader.pages]
    head, foot = page_furniture(pages)
    out: list[str] = []
    for lines in pages:
        for l in lines:
            s = l.strip()
            if not s or s in head or s in foot or is_page_number(s, len(pages)):
                continue
            out.append(s)
    # Collapse runs of blank lines; keep single blanks as paragraph separators.
    text = "\n".join(out)
    text = re.sub(r"\n{3,}", "\n\n", text).strip()

    # A LINE OF PDF TEXT THAT STARTS WITH '## ' TRUNCATES THE DOCUMENT.
    #
    # corpus_toolkit.repo.FULLTEXT_RE reads the section as
    #     ^## Full text\s*$(.*?)(?=^## |\Z)
    # so the FIRST line beginning '## ' at column zero ends it. Six reports contain exactly
    # that -- footnote markers extracted as '##' -- and each silently lost half its body:
    # 2021-36 shipped 58,359 of 111,606 characters while `## Full text` looked complete and
    # was byte-identical to the snapshot. It surfaced only as a coverage error.
    #
    # One leading space fixes it: the regex anchors '##' at column zero so it no longer
    # matches, and normalize_ws() erases the space before any comparison, so the verbatim
    # in-order check and source_sha256 are both unaffected. Applied HERE, in extraction, so
    # the committed .txt and the document body stay identical to each other.
    return re.sub(r"^(#{1,6}\s)", r" \1", text, flags=re.M)


def find_section(text: str, head_re: re.Pattern, pos: int = 0) -> str | None:
    """Text from a matched heading to the next all-caps/Title-Case heading, verbatim."""
    m = head_re.search(text, pos)
    if not m:
        return None
    return _section_after(text, m.end())


def _section_after(text: str, start: int) -> str | None:
    rest = text[start:]
    nxt = re.search(r"\n[ \t]*(?:[A-Z][A-Za-z ]{4,50}|[A-Z][A-Z ]{4,50})\n", rest)
    body = rest[:nxt.start()] if nxt else rest[:4000]
    body = body.strip()
    return body or None


# What follows a label that is NOT a response: the highlights sheet's call to action (with
# or without a bullet glyph, or the QR-code line first), or a bare pointer to a letter
# somewhere else. Looked for in the body's first two lines, not only at its first characters
# (review of #71, finding 3: a bullet glyph or the QR line in front hid the footer).
NOT_A_RESPONSE = re.compile(
    r"full\s+audit\s+report|QR\s+code"
    r"|^\W*see\s+(?:the\s+)?agency\s+response\s+on\s+page\s+\d+", re.I)

# Page furniture that is the AUDITOR's, never the agency's: the Audits Division's running
# footer. Forms measured on all 254 snapshots (2026-12-03):
#     Oregon Secretary of State | Report 2022-18 | July 2022 | page 12     (2022-2023 reports)
#     Oregon Secretary of State June 2025 / Report 2025-17 page 16         (two lines, 2025-26)
#     Audits Division June 2025 / Page 20 Report 2025-17                   (two lines, 2025)
# A bare "Report 2024-27" is not matched: it is also a cover line.
PAGE_FOOTER = re.compile(
    r"^(?:Oregon\s+Secretary\s+of\s+State\s*\|\s*Report\s+\d{4}-\d{2}\b.*"
    r"|Page\s+\d+\s+Report\s+\d{4}-\d{2}"
    r"|Report\s+\d{4}-\d{2}\s+page\s+\d+)\s*$", re.I)
FOOTER_COMPANION = re.compile(
    r"^(?:Audits\s+Division|Oregon\s+Secretary\s+of\s+State)\s+[A-Z][a-z]+\s+\d{4}\s*$")
# The single-audit schedules (2020-14, 2021-13) carry their own running header instead.
SCHEDULE_FURNITURE = re.compile(
    r"^(?:Office\s+of\s+the\s+Secretary\s+of\s+State,\s+Audits\s+Division"
    r"|Schedule\s+of\s+Findings\s+and\s+Questioned\s+Costs"
    r"|Schedule\s+of\s+Prior\s+Year\s+Findings"
    r"|State\s+of\s+Oregon"
    r"|For\s+the\s+Year\s+Ended\s+[A-Z][a-z]+\s+\d{1,2},\s+\d{4}"
    r"|-\s*\d+\s*-)\s*$")


def is_furniture(line: str) -> bool:
    s = " ".join(line.split())
    return bool(PAGE_FOOTER.match(s) or FOOTER_COMPANION.match(s) or SCHEDULE_FURNITURE.match(s))


# Where a heading-labelled response block stops: the next heading-shaped line (Title Case,
# or ALL CAPS including the curly apostrophe of "VETERANS' LOAN PROGRAM" -- 2023-10 took that
# cover line for the agency's words), the auditor's page footer, or the contact line that
# closes DEQ's blocks in 2025-17 (included). A finding title with commas is none of the
# first, which is why 2025-17 ran 29 lines into the auditor's second finding.
HEADING_STOP = re.compile(r"^[ \t]*(?:[A-Z][A-Za-z ]{4,50}|[A-Z][A-Z ’'.&]{4,50})$")
CONTACT_END = re.compile(r"^Contact\s+Persons?\s+Responsible\s+for\s+Corrective\s+Actions?:\s*\S")


def find_heading_blocks(text: str) -> list[str]:
    """Every own-line response label's block, in report order, each ending where the
    agency's words end. A block with no such end is not returned (never guessed)."""
    lines = text.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        if not RESPONSE_HEAD.match(lines[i]):
            i += 1
            continue
        j, kept, ended = i + 1, [], False
        while j < len(lines):
            l = lines[j]
            if HEADING_STOP.match(l) or PAGE_FOOTER.match(l.strip()) \
                    or FOOTER_COMPANION.match(l.strip()):
                ended = True
                break
            kept.append(l)
            j += 1
            if CONTACT_END.match(" ".join(l.split())):
                ended = True
                break
        body = "\n".join(kept).strip()
        first_two = " ".join(body.splitlines()[:2])
        if ended and body and not NOT_A_RESPONSE.search(first_two):
            out.append(body)
        i = max(j, i + 1)
    return out


def find_response_heading(text: str) -> str | None:
    """The own-line labelled response blocks, blank-line separated, or None.

    Issue #70: the first match is usually the label on the highlights sheet, so taking the
    first match took the footer. Its body is a call to action; that label is skipped."""
    blocks = find_heading_blocks(text)
    return "\n\n".join(blocks) if blocks else None


def _is_back_matter(line: str, nxt: str) -> bool:
    s = line.strip()
    if BACK_MATTER.match(s):
        return True
    return bool(BACK_MATTER_SOS.match(s)) and bool(BACK_MATTER_DIRECTOR.match(nxt.strip()))


def find_response_letter(text: str) -> str | None:
    """The appended response letter(s), from the salutation to the division's back matter.

    Verbatim lines of the extracted text, nothing added. Returns None when the text layer
    has no letter (a scanned letter, or a report with no response)."""
    lines = text.split("\n")
    # character offset of each line start, to map a regex hit back to a line
    offs, o = [], 0
    for l in lines:
        offs.append(o)
        o += len(l) + 1

    def line_of(pos: int) -> int:
        lo, hi = 0, len(lines) - 1
        while lo < hi:
            mid = (lo + hi + 1) // 2
            if offs[mid] <= pos:
                lo = mid
            else:
                hi = mid - 1
        return lo

    def letter_start(i: int) -> int:
        """The first line of the letter whose opener is on line i: the line after the
        recipient block's address, else the opener's own line."""
        for j in range(i - 1, max(-1, i - 11), -1):
            if ADDRESS_END.search(lines[j]):
                return j + 1
        return i

    start = None
    for m in LETTER_OPENER.finditer(text):
        i = line_of(m.start())
        # a real letter is addressed to the division: its name is in the recipient block
        # (or, in a one-line extraction like 2026-27, earlier on the opener's own line)
        before = lines[max(0, i - 10):i] + [lines[i][:m.start() - offs[i]]]
        if any("Audits Division" in " ".join(l.split()) for l in before):
            start = letter_start(i)
            break
    if start is None:
        for i, l in enumerate(lines):
            if not RECIPIENT_LINE.match(l.strip()):
                continue
            for j in range(i + 1, min(len(lines), i + 5)):
                if ADDRESS_END.search(lines[j]):
                    if j + 1 < len(lines) and any(
                            RECIPIENT_OPENS.match(x.strip())
                            for x in lines[j + 1:j + 3]):
                        start = j + 1
                    break
            if start is not None:
                break
    if start is None:
        m = LETTER_LEADIN.search(text)
        if not m:
            return None
        i = line_of(m.start())
        # The lead-in sits on a page after the first. The text layer begins at the page's
        # running header ("March 9, 2026   Page | 2" and the agency's name under it), so
        # start on the line after that pair: nothing of the letter above the lead-in is
        # dropped, and nothing of the page header is quoted. No header found: start at the
        # lead-in itself, never mid-sentence.
        start = i
        for j in range(i - 1, max(-1, i - 16), -1):
            if LETTER_PAGE_HEADER.match(lines[j].strip()):
                start = min(j + 2, i)
                break

    end = len(lines)
    for j in range(start, len(lines)):
        if _is_back_matter(lines[j], lines[j + 1] if j + 1 < len(lines) else ""):
            end = j
            break
    body = "\n".join(lines[start:end]).strip()
    return body or None


def find_response(text: str) -> str | None:
    """The agency's response as the report prints it, or None.

    Letter first: a letter is the response itself, and a label above it can be a pointer."""
    return find_response_letter(text) or find_response_heading(text)


def parse_period(text: str) -> tuple[str | None, str | None, str]:
    """(start, end, human text). Returns nulls freely -- see AGENTS.md.

    27% of a measured sample state no audit-scope period at all, so a null here is a NORMAL
    outcome and not a failure. The one thing that must never happen is a guessed date: an
    agent reading a fabricated period would date a finding wrongly, which is precisely the
    harm this field exists to prevent.
    """
    m = PERIOD.search(text)
    if not m:
        return None, None, "not stated in the report"
    if m.group(1):
        raw = m.group(1).replace(",", "")
        parts = raw.split()
        try:
            end = f"{int(parts[2]):04d}-{MONTHS[parts[0].lower()]:02d}-{int(parts[1]):02d}"
        except (KeyError, ValueError, IndexError):
            return None, None, " ".join(m.group(0).split())
        return None, end, " ".join(m.group(0).split())
    y1, y2 = m.group(2), m.group(3)
    return f"{y1}-07-01", f"{y2}-06-30", " ".join(m.group(0).split())


RESP_LABEL = {
    "present_in_text": "included below, quoted from the report",
    "present_not_extracted": "THE REPORT STATES ONE EXISTS, but it is an appended scanned "
                             "letter with no text layer — read it at the source URL",
    "none_indicated": "nothing in the report indicates one",
}

_CROSSWALK: dict | None = None


def registry_link(audited_agency: str | None) -> dict:
    """The agency-registry fields for a mapped agency, {} otherwise.

    Read from `_meta/agency-crosswalk.yml`, which is curated and validated separately by
    src/link_agency_registry.py. An unmapped agency gets NO fields, not empty ones: the
    absence is a decision recorded next door in the crosswalk's `unmapped` with a reason.
    The 242 documents that predate the crosswalk were backfilled once with
    `link_agency_registry.py --stamp`, whose --check keeps stamps and crosswalk agreeing.

    `agency_registry_basis` (oregon-audits#23) carries the SAME distinction the crosswalk
    itself is built to preserve -- `exact` (a mechanical name match) versus `alias` or
    `successor` (a human asserted an identity the names do not state). This is the other
    of the two places that stamp it: a fix confined to link_agency_registry.py --stamp
    would leave the very next newly ingested report missing it again. The field SET is
    not re-spelled here -- `link_agency_registry.registry_fields()` is the one place that
    shape is defined, so this and --stamp cannot drift apart on what "stamped" means.
    """
    global _CROSSWALK
    if _CROSSWALK is None:
        p = REPO_ROOT / "_meta" / "agency-crosswalk.yml"
        data = yaml.safe_load(p.read_text(encoding="utf-8")) if p.is_file() else {}
        _CROSSWALK = (data or {}).get("mapping") or {}
    entry = _CROSSWALK.get(audited_agency or "")
    if not isinstance(entry, dict) or not entry.get("slug"):
        return {}
    return _lar.registry_fields(entry)


def build_document(src: dict, text: str, sha: str, report_date: str) -> str:
    rid = src["id"]
    p_start, p_end, p_text = parse_period(text)
    highlights = find_section(text, HIGHLIGHT_HEAD)
    response = find_response(text)
    # Three distinct states, and conflating any two of them misleads:
    #   present_in_text        we have the response and quote it
    #   present_not_extracted  the report says there is one; it is a scanned letter
    #   none_indicated         nothing in the report indicates a response
    if response:
        resp_state = "present_in_text"
    elif RESPONSE_POINTER.search(text):
        resp_state = "present_not_extracted"
    else:
        resp_state = "none_indicated"

    fm = {
        "schema_version": 1,
        "corpus": "oregon-audits",
        "jurisdiction": "oregon",
        "id": rid,
        "title": src.get("title") or f"Audit Report {rid}",
        "doc_type": "audit_report",
        "citation": src["citation"],
        "authority_level": "audit",
        "issuing_body": "Oregon Secretary of State, Audits Division",
        "agency": src.get("audited_agency"),
        "report_number": rid,
        "audit_type": src.get("audit_type"),
        "audited_agency": src.get("audited_agency"),
        **registry_link(src.get("audited_agency")),
        "report_date": report_date,
        # Keys ALWAYS present, values may be null. See AGENTS.md: the harm this guards
        # against is an agent silently assuming a finding is current, and an explicit null
        # plus honest text prevents that. A guessed date would not.
        "audited_period_start": p_start,
        "audited_period_end": p_end,
        "audited_period_text": p_text,
        # NOT a boolean. "false" would be read as "the agency did not respond", which is a
        # claim this corpus cannot make from a text layer that omits scanned letters.
        "agency_response": resp_state,
        # The list's own link, which a reader can open; `url` is the byte stream behind it
        # (see enumerate_audits.fetch_target). Absent when the two are the same URL.
        "source_url": src.get("source_url") or src["url"],
        "source_format": "pdf",
        "retrieved": time.strftime("%Y-%m-%d"),
        "source_sha256": sha,
        "status": "current",
        "content_mode": "verbatim",
        # The raw PDFs are NOT committed, and this is the toolkit's supported way to say so
        # ("e.g. huge image-scan PDFs" -- provenance.py:86). Forced by a hard constraint:
        # the 242 source PDFs total 767 MiB, and 2022-36.pdf alone is 182 MiB, over
        # GitHub's 100 MB per-file hard limit. The push would be rejected outright.
        #
        # Nothing is weakened. With a committed .txt, hash-only still verifies
        # source_sha256 against that text AND still runs the full-text coverage check --
        # the same two guarantees a committed PDF would buy. What is lost is the archival
        # copy, which matters here because this publisher's URLs demonstrably rot (the 2019
        # reports already moved), so it is a real cost and not a free win.
        "snapshot_policy": "hash-only",
        "maintainer": "@morficflux",
        # Written EMPTY on purpose. The schema requires both keys; a human sets them at PR
        # approval. An ingester that stamps a date it did not earn is worse than a blank.
        "last_verified": "",
        "verified_by": "",
    }
    head = yaml.safe_dump(fm, sort_keys=False, allow_unicode=True, width=100).rstrip()

    parts = [f"---\n{head}\n---\n", "## At a glance\n"]
    parts.append(
        f"**{src['citation']}** — {fm['title']}\n\n"
        f"- Audited agency: {fm['audited_agency'] or 'not stated'}\n"
        f"- Audit type: {fm['audit_type'] or 'not stated'}\n"
        f"- Report date: {report_date}\n"
        f"- Period audited: {p_text}\n"
        f"- Agency response: {RESP_LABEL[resp_state]}\n\n"
        # NOT a blockquote. `>` is reserved in this corpus for text QUOTED FROM THE
        # REPORT, and rendering our own disclaimer the same way makes it read as the
        # auditor's words -- which is the precise confusion this sentence exists to
        # prevent. check_guardrails.py enforces the distinction.
        "_NON-AUTHORITATIVE copy. An audit finding is a finding, not a fact about the "
        "world: it describes one agency during the period above, on the evidence available "
        "then. Verify at the source URL._\n")
    if highlights:
        parts.append("\n### The report's own summary, quoted\n\n"
                     + "\n".join(f"> {l}" for l in highlights.splitlines()[:40]) + "\n")
    if response:
        parts.append("\n## Agency response\n\n"
                     "_Quoted from the report. Where an agency disputed a finding, that "
                     "dispute is part of the record._\n\n"
                     + "\n".join(f"> {l}" for l in response.splitlines()) + "\n")
    parts.append("\n## Full text\n\n" + text + "\n")
    return "\n".join(parts)


def report_date_for(src: dict, rid: str) -> str:
    year = str(src.get("report_year") or rid[:4])
    month = re.match(r"\s*(\d{1,2})", str(src.get("report_month") or ""))
    return f"{year}-{int(month.group(1)):02d}-01" if month else f"{year}-01-01"


def rerender_from_snapshots(sources: list[dict]) -> int:
    """Offline re-render. The PDFs are not committed (see build_document: hash-only), so the
    committed .txt IS the source here. `retrieved` and `source_sha256` are kept from the
    existing report: nothing was fetched, so neither may change, and the sha is the sha of
    this very text (checked, not assumed)."""
    ok = failed = 0
    for src in sources:
        rid = src["id"]
        try:
            out = OUT_DIR / f"{rid}.md"
            old = out.read_text(encoding="utf-8")
            text = (SNAPSHOTS / f"{rid}.txt").read_text(encoding="utf-8")
            sha = hashlib.sha256(normalize_ws(text).encode("utf-8")).hexdigest()
            m_sha = re.search(r"^source_sha256: (\S+)$", old, re.M)
            m_ret = re.search(r"^retrieved: '?([\d-]+)'?$", old, re.M)
            if not (m_sha and m_ret) or m_sha.group(1) != sha:
                raise ValueError("snapshot text does not hash to the report's source_sha256")
            new = build_document(src, text, sha, report_date_for(src, rid))
            new = re.sub(r"^retrieved: .*$", f"retrieved: '{m_ret.group(1)}'", new,
                         count=1, flags=re.M)
            if new != old:
                out.write_text(new, encoding="utf-8")
                print(f"  {rid}  rewritten")
            ok += 1
        except Exception as e:                      # noqa: BLE001
            failed += 1
            print(f"  {rid}  FAILED: {type(e).__name__}: {e}", file=sys.stderr)
    print(f"\n{ok} rendered, {failed} failed.")
    return 1 if failed else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--limit", type=int)
    ap.add_argument("--only", metavar="REPORT_NO")
    ap.add_argument("--refetch", action="store_true")
    ap.add_argument("--from-snapshots", action="store_true",
                    help="re-render reports/<id>.md from the committed _meta/snapshots/<id>.txt "
                         "and the existing report's source_sha256/retrieved; never fetches. "
                         "For when the section finders change and the PDFs are not stored.")
    args = ap.parse_args()

    sources = yaml.safe_load(MANIFEST.read_text())["sources"]
    if args.only:
        sources = [s for s in sources if s["id"] == args.only] or sys.exit(
            f"no manifest source with id {args.only!r}")
    if args.limit:
        sources = sources[:args.limit]

    if args.from_snapshots:
        return rerender_from_snapshots(sources)

    OUT_DIR.mkdir(exist_ok=True)
    SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    ok = failed = 0
    for i, src in enumerate(sources, 1):
        rid = src["id"]
        try:
            pdf = SNAPSHOTS / f"{rid}.pdf"
            fresh = not pdf.is_file() or args.refetch
            fetch_pdf(src["url"], pdf, args.refetch)
            text = extract_text(pdf)
            if len(text) < 500:
                raise ValueError(f"only {len(text)} chars extracted — scanned or broken PDF")
            (SNAPSHOTS / f"{rid}.txt").write_text(text, encoding="utf-8")
            sha = hash_snapshot(rid, "pdf", SNAPSHOTS)
            year = str(src.get("report_year") or rid[:4])
            month = re.match(r"\s*(\d{1,2})", str(src.get("report_month") or ""))
            report_date = f"{year}-{int(month.group(1)):02d}-01" if month else f"{year}-01-01"
            (OUT_DIR / f"{rid}.md").write_text(
                build_document(src, text, sha, report_date), encoding="utf-8")
            ok += 1
            print(f"  [{i}/{len(sources)}] {rid}  {len(text):>7,} chars")
            if fresh:
                time.sleep(2)          # polite: ~6 MB fetched per report
        except Exception as e:                      # noqa: BLE001 — reported, not hidden
            failed += 1
            print(f"  [{i}/{len(sources)}] {rid}  FAILED: {type(e).__name__}: {e}",
                  file=sys.stderr)

    print(f"\n{ok} ingested, {failed} failed.")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
