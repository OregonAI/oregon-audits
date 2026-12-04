#!/usr/bin/env python3
"""Enforce the corpus rules that AGENTS.md states but nothing else can check.

  python3 src/check_guardrails.py            # exit 1 on any violation

WHY THIS IS A SCRIPT AND NOT SCHEMA CONFIG. `plugins.extra_schema_checks` looked like the
right home and is not: it json/yaml-parses whole FILES and validates them against a JSON
schema, which suits `_meta/catalog/*.yml` and cannot see markdown frontmatter at all. These
rules are also cross-cutting -- two of the three compare frontmatter against the body -- so
no per-file schema could express them regardless.

THE RULE ALL THREE SERVE, from AGENTS.md: an audit finding is a FINDING, not a fact about
the world. It describes one agency, during one audited period, on the evidence available
then. Everything below exists to stop this corpus quietly asserting more than the auditor
did.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "reports"
SNAPSHOTS = ROOT / "_meta" / "snapshots"

RESPONSE_STATES = {"none_indicated", "present_not_extracted", "present_in_text"}

# Lines `## At a glance` is allowed to contain. Anything else is curator prose -- see
# check_at_a_glance.
ALLOWED_GLANCE = (
    re.compile(r"^\s*$"),                          # blank
    re.compile(r"^\*\*Report No\..*"),             # the citation/title line we generate
    re.compile(r"^- [A-Z][A-Za-z ]+:"),            # a metadata bullet we generate
    re.compile(r"^> "),                            # a quotation from the report
    re.compile(r"^### "),                          # a sub-heading we generate
    # The one sentence of our own prose allowed here, matched LITERALLY so this exemption
    # cannot become a hole. It is italic rather than a blockquote precisely so it is not
    # mistaken for the auditor's words.
    re.compile(r"^_NON-AUTHORITATIVE copy\. An audit finding is a finding, not a fact "
               r"about the world: it describes one agency during the period above, on the "
               r"evidence available then\. Verify at the source URL\._$"),
)


def sections(body: str) -> dict[str, str]:
    out, cur, buf = {}, None, []
    for line in body.splitlines():
        m = re.match(r"^## (.+?)\s*$", line)
        if m:
            if cur:
                out[cur] = "\n".join(buf)
            cur, buf = m.group(1), []
        elif cur:
            buf.append(line)
    if cur:
        out[cur] = "\n".join(buf)
    return out


def check_period(fm: dict) -> list[str]:
    """The audited period must be VISIBLE. Not necessarily known -- visible.

    Keys are required; values may be null. That distinction is the whole point. Measured
    during ingest: 8 of 8 financial audits state a period and 0 of 7 performance/IT/hotline
    audits do, because a performance audit is scoped to a topic rather than a fiscal period.
    Requiring a non-null value would therefore force either a guessed date or a failed
    ingest for a whole class of report, and a guessed date is the exact harm this field
    exists to prevent.

    What must never happen is the key being ABSENT, because then an agent cannot tell
    "not stated" from "nobody recorded it" -- and will read the finding as current.
    """
    out = []
    for key in ("audited_period_start", "audited_period_end", "audited_period_text"):
        if key not in fm:
            out.append(f"missing {key} -- an agent cannot tell an unknown period from an "
                       f"unrecorded one, and will read the finding as current")
    if "audited_period_text" in fm and not str(fm.get("audited_period_text") or "").strip():
        out.append("audited_period_text is empty; it must say something true, "
                   "e.g. 'not stated in the report'")
    return out


def check_response(fm: dict, secs: dict, snapshot: str | None = None) -> list[str]:
    """The agency's response, where it exists, is part of the record.

    Three states, because absence of extractable TEXT is not absence of a RESPONSE. Some
    responses are appended as scanned letters with no text layer -- measured on all 254
    reports (2026-12-03, re-measured with #72): 73 say a response exists, 65 have it in the text
    and 8 do not (7 inferred scanned letters, 1 pointer to a page the text layer lacks).
    Collapsing that to a boolean would have this corpus reporting that those agencies stayed
    silent, which is not a gap but a wrong answer.
    """
    out = []
    state = fm.get("agency_response")
    if state not in RESPONSE_STATES:
        out.append(f"agency_response={state!r} is not one of {sorted(RESPONSE_STATES)}")
        return out
    has_section = "Agency response" in secs
    if state == "present_in_text" and not has_section:
        out.append("agency_response=present_in_text but there is no '## Agency response' "
                   "section -- the response is claimed and not shown")
    if state != "present_in_text" and has_section:
        out.append(f"agency_response={state} but an '## Agency response' section exists -- "
                   "the section asserts what the field denies")
    if has_section:
        out += check_response_text(secs["Agency response"], snapshot)
    return out


# What can never be the agency's words. Written separately from ingest_audits.py's finder
# patterns ON PURPOSE: a check that shares its regexes with the thing it checks passes by
# construction. Forms measured on all 254 snapshots (2026-12-03):
#   Page 20 Report 2025-17                               Audits Division June 2025 (above it)
#   Report 2025-17 page 16                               Oregon Secretary of State June 2025 (above it)
#   Oregon Secretary of State | Report 2022-18 | July 2022 | page 12
# The month-year companion line is NOT a rule of its own: it never occurs without its page
# line, which is flagged by itself, and "Oregon Secretary of State December 2022" alone could be
# an agency's own sentence.
#
# The highlights sheet's call to action, in its three measured forms (7 + 5 + 5 snapshots):
#   Scan the QR code to read the full audit report, including the agency response, on our website.
#   Read the full audit report at sos.oregon.gov/audits       Read the full audit report
# An agency saying "we added a QR code" or "read the full audit report in the binder" is not it.
CALL_TO_ACTION = re.compile(
    r"^(?:Scan\s+the\s+QR\s+code\s+to\s+read\s+the\s+full\s+audit\s+report\b"
    r"|Read\s+the\s+full\s+audit\s+report(?:\s+at\s+\S+)?\.?$)", re.I)
AUDITOR_FOOTER = re.compile(
    r"^(?:Page\s+\d+\s+Report\s+\d{4}-\d{2}"
    r"|Report\s+\d{4}-\d{2}\s+page\s+\d+"
    r"|Oregon\s+Secretary\s+of\s+State\s*\|\s*Report\s+\d{4}-\d{2}\b.*)$",
    re.I)

# THE AUDITOR'S VOICE, which page-furniture rules cannot see: the finder removes footers before
# it renders, so a block that runs on into the auditor's findings carries none. Derived from the
# snapshots, not from the finder: the finding-structure labels the auditor prints (each occurs
# on 3-17 snapshots, 3-493 times) and the single-audit schedule headings. Measured over every
# quoted line of the 65 committed `## Agency response` sections (2026-12-03): 0 hits for every
# pattern below, except `We recommend` (1 hit, 2022-34, see below).
AUDITOR_LABEL = re.compile(
    r"^(?:Criteria|Condition|Cause|Effect|Recommendation|Questioned\s+Costs"
    r"|Prior\s+Year\s+Finding|Federal\s+Awarding\s+Agency|Status)\s*:")
AUDITOR_SCHEDULE = re.compile(
    r"^(?:Prior\s+Year\s+(?:Financial\s+Statement|Federal\s+Award)\s+Findings\b"
    r"|This\s+section\s+includes\s+the\s+current\s+status"
    r"|Schedule\s+of\s+(?:Prior\s+Year\s+)?Findings\b"
    r"|Office\s+of\s+the\s+Secretary\s+of\s+State,\s+Audits\s+Division"
    r"|Section\s+[IVX]+\s*[\u2014\u2013-])")
# "We recommend ..." opens the auditor's recommendation paragraph, but a LETTER may quote the
# auditor's or a third party's recommendation back (2022-34 reproduces an actuarial review's
# summary: "We recommend that the retained actuary ..."). So it is flagged only in a section
# that is not a letter, a letter being a section that holds a salutation line.
AUDITOR_RECOMMENDS = re.compile(r"^We\s+recommend\b")
SALUTATION = re.compile(r"^Dear\b")

# Lines the generator itself writes inside `## Agency response` (ingest_audits.render_response):
# the owner's italic line, the page-break marker, the label between unheaded blocks, and a
# `####` finding heading. Anything else that is not a `>` quotation is unsourced prose.
GENERATOR_LINES = (
    re.compile(r"^_Quoted from the report\. Where an agency disputed a finding, that dispute "
               r"is part of the record\._$"),
    re.compile(r"^\*\[page break in the report; the page header and footer are omitted here "
               r"and are in the Full text\]\*$"),
    re.compile(r"^\*\[response block \d+ of \d+; the report prints each under its own "
               r"response heading\]\*$"),
    re.compile(r"^#### \S"),
)


def check_response_text(section: str, snapshot: str | None = None) -> list[str]:
    """A `## Agency response` section may hold only the report's quoted words and the
    generator's own marked lines. It must not hold the highlights sheet's call to action, the
    Audits Division's page footer, or the auditor's voice (finding-structure labels, the
    prior-year schedule's headings, "We recommend" outside a letter). Any of those means the
    finder took the auditor's text for the agency's (issue #70; 2025-17, where 29 lines of the
    auditor's second finding sat under that heading and nothing noticed).

    With `snapshot` given, every quoted line is also looked up in it (as `## At a glance`
    quotations are), so a line that is not the report's cannot be quoted."""
    out = []
    quoted_lines = [" ".join(l[2:].split()) for l in section.splitlines() if l.startswith("> ")]
    is_letter = any(SALUTATION.match(q) for q in quoted_lines)
    norm = " ".join(snapshot.split()) if snapshot else ""
    for line in section.splitlines():
        if not line.startswith("> "):
            if line.strip() and not any(rx.match(line) for rx in GENERATOR_LINES):
                out.append(f"unsourced prose in '## Agency response': {line.strip()[:70]!r}")
            continue
        quoted = " ".join(line[2:].split())
        if not quoted:
            continue
        if CALL_TO_ACTION.match(quoted):
            out.append(f"'## Agency response' holds the highlights sheet's call to action: "
                       f"{quoted[:70]!r}")
        elif AUDITOR_FOOTER.match(quoted):
            out.append(f"'## Agency response' holds an Audits Division page footer, so it "
                       f"quotes the auditor as the agency: {quoted[:70]!r}")
        elif (AUDITOR_LABEL.match(quoted) or AUDITOR_SCHEDULE.match(quoted)
              or (AUDITOR_RECOMMENDS.match(quoted) and not is_letter)):
            out.append(f"'## Agency response' holds the auditor's own text, so it quotes the "
                       f"auditor as the agency: {quoted[:70]!r}")
        if norm and len(quoted) > 24 and quoted not in norm:
            out.append(f"quoted line in '## Agency response' is not in the snapshot: "
                       f"{quoted[:70]!r}")
    return out


def check_at_a_glance(rel: str, secs: dict) -> list[str]:
    """`## At a glance` may state metadata and QUOTE the report. It may not summarise it.

    This is the mechanical form of "never summarize a finding into a conclusion the report
    did not state". A free-prose sentence here is exactly where a plausible-sounding
    conclusion would be written, and once written nothing distinguishes it from the
    auditor's own words.

    Quotations are checked against the committed snapshot, so a `>` line cannot smuggle in
    invented text either.
    """
    out = []
    glance = secs.get("At a glance")
    if glance is None:
        return ["no '## At a glance' section"]
    snap = SNAPSHOTS / f"{rel}.txt"
    body = snap.read_text(encoding="utf-8", errors="replace") if snap.is_file() else ""
    norm = " ".join(body.split())
    for line in glance.splitlines():
        if any(rx.match(line) for rx in ALLOWED_GLANCE):
            if line.startswith("> ") and norm:
                quote = " ".join(line[2:].split())
                if len(quote) > 24 and quote not in norm:
                    out.append(f"quoted line is not in the snapshot: {quote[:70]!r}")
            continue
        out.append(f"unsourced prose in At a glance: {line.strip()[:80]!r}")
    return out


def _snapshot(rid: str) -> str | None:
    p = SNAPSHOTS / f"{rid}.txt"
    return p.read_text(encoding="utf-8", errors="replace") if p.is_file() else None


def main() -> int:
    docs = sorted(REPORTS.glob("*.md"))
    if not docs:
        print("no documents found -- refusing to pass vacuously", file=sys.stderr)
        return 1
    failures = 0
    for p in docs:
        text = p.read_text(encoding="utf-8")
        try:
            fm = yaml.safe_load(text.split("---", 2)[1])
        except Exception as e:                      # noqa: BLE001
            print(f"ERROR {p.name}: unparseable frontmatter: {e}", file=sys.stderr)
            failures += 1
            continue
        secs = sections(text)
        problems = (check_period(fm)
                    + check_response(fm, secs, _snapshot(p.stem))
                    + check_at_a_glance(p.stem, secs))
        for msg in problems:
            print(f"ERROR {p.name}: {msg}", file=sys.stderr)
        failures += bool(problems)

    print(f"guardrails: {len(docs) - failures}/{len(docs)} documents clean")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
