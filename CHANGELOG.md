# Changelog — Oregon Audits — Secretary of State Audits Division

Keep a Changelog format; ISO dates. Change types: Added, Source-Updated,
Superseded, Repealed, Removed, Verified, Fixed, Security.
Repo-curation dates only — official effective dates live in frontmatter.

## [Unreleased]

### Fixed
- 2026-12-03 — Agency-response follow-ups to #70/#71 (issues #72, #73, #74 and the #71 re-review).
  **Counts by `agency_response` now: `present_in_text` 65, `present_not_extracted` 7,
  `none_indicated` 182** (was 56 / 9 / 189). 26 reports changed against `main`; for each, only the
  response section, the `agency_response` field, the At a glance response line, the new curator
  notes and (19 reports) the stale slug line differ, checked by script.
  - **2025-17** quoted 29 lines of the auditor's second finding (page footer `Page 20 Report
    2025-17` included) as DEQ's response and omitted DEQ's second response; both responses are now
    quoted, each ending where DEQ's words end. **2023-10** no longer ends on ODVA's annual-report
    cover line. The merged test that locked the wrong 2025-17 section in is replaced.
    `src/check_guardrails.py` fails any `## Agency response` section that holds the highlights
    sheet's call to action or an Audits Division page footer (254/254 clean after the fix).
  - **Inline per-finding responses (#72)**: eight reports give the response under each finding and
    have no letter. Measured: **2020-14** 54 blocks (24 `MANAGEMENT RESPONSE:` and 30 prior-year
    `Agency response:`), **2021-13** 40, **2022-18** 37, **2023-21** 67, **2024-14** 45,
    **2025-10** 43, **2026-10** 31, **2023-33** 1 (`View of Responsible Officials:`). Each is quoted
    verbatim in report order under the finding heading as printed; the At a glance line says
    "given per finding". The false "scanned letter" label is gone from 2020-14 and 2021-13.
    **2021-09** is a letter ("this response letter") quoted whole, not nine loose blocks. Not
    captured: 2026-12's "Agency Response: See page 5 of this schedule." (a pointer; its text layer
    is also garbled).
  - **Curator notes (#73)**, written by the generator: **2026-11** (first page of the letter has no
    text layer; the section now starts after the page-2 header, keeping two verbatim lines
    that were dropped), **2020-46** (letter pages run to "Page 5 of 6"; page 6 missing) and
    **2022-34** (the letter's excerpts "are provided in italics", which the text layer loses). The
    At a glance line no longer says only "included below" for these.
  - **Stale slugs (#74)**: `link_agency_registry.py --check` fails when a document whose
    `audited_agency` is recorded as absent carries an `agency_registry_*` key; the 19 stale
    `agency_registry_slug` lines are removed by re-rendering.
  - `ingest_audits.py --from-snapshots --check` and a `generated`-job step: all 254 reports must be
    byte-identical to what the generator renders from the committed snapshots.
  - Dead code deleted (salutation fallback, `Dear` search, sentence walk); two false comments in
    `src/ingest_audits.py` corrected (54 of 254 reports have a letter in the text layer, 49 found by
    the opener; 36 close with the "Secretary of State / Audits Director" pair). Seven reports stay
    `present_not_extracted` on the text alone (2020-05, 2020-11, 2020-17, 2020-25, 2021-14,
    2021-21, 2022-21); none was checked against its PDF.
- 2026-12-03 — `## Agency response` no longer quotes the highlights sheet's footer (#70).
  Measured across all 254 reports: five held the footer line "Read the full audit report at
  sos.oregon.gov/audits" (**2026-19**, **2026-20**, **2026-26**, **2026-27**, **2026-28**), one
  held only a pointer ("See agency response on page 18.", **2020-25**), and **49** more
  (46 labelled "scanned letter, no text layer", 3 -- **2022-29**, **2022-34**, **2023-17** --
  "none indicated") although the response letter is in the snapshot text. Cause confirmed in `src/ingest_audits.py`:
  `RESPONSE_HEAD` matched the label on the highlights sheet (its body is a call to action, sometimes the QR-code line, which the
  Title-Case stop rule turned into an empty section), and no finder looked for the letter
  itself. `find_response()` now takes the appended letter, located by its own opener ("written
  response to the Audits Division"), from the salutation to the division's back matter, and a
  heading label only when its body is not the footer or a bare pointer. A letter without
  that sentence (**2022-11**, **2022-29**, **2023-17**) is found by its recipient block, and
  the letter ends at the division's back cover whatever the names on it: four 2024 reports
  (**2024-27**, **-28**, **-29**, **-34**) had quoted "Secretary of State ... / Audits Director
  ..." as the agency's words. 55 reports regenerated
  from their committed snapshots with the new `--from-snapshots` mode (no fetching): the
  section and the `agency_response` field changed (plus the one `At a glance` line that
  restates the field); every other byte is as before. `agency_response` moved
  `present_not_extracted`/`none_indicated` to `present_in_text` in 49 reports and
  `present_in_text` to `present_not_extracted` in **2020-25**. Still labelled
  "scanned letter" although responses are inline "MANAGEMENT RESPONSE:" text, left for a
  follow-up: **2020-14**, **2021-13**. The 60-line cap on the quoted
  response is removed, since a truncated letter under that heading read as the whole response.

### Added
- 2026-12-02 — five reports ingested verbatim with `src/ingest_audits.py`, bringing the corpus
  level with its manifest (254 of 254): **2026-28** (Department of Administrative Services,
  "Enterprise Information Systems, EIS Should Strengthen IT Governance and Risk Oversight",
  listed since 2026-11-18), **2026-29** (Housing and Community Services Department, Enterprise
  Funds annual financial report), **2026-30** (Department of State Lands, Common School Fund
  annual financial report, contract audit), **2026-31** (Oregon State Lottery Commission, annual
  comprehensive financial report, contract audit) and **2026-33** (Department of Veterans'
  Affairs, Veterans' Loan Program annual financial report). Full text verified against
  snapshots; each linked to the agency registry. `_meta/graph.json`, `viz/audit-mix.html` and
  `STATUS.md` regenerated to match.

### Source-Updated
- 2026-12-02 — `_meta/source-manifest.yml` regenerated with `src/enumerate_audits.py`: four
  reports added, **2026-29**, **2026-30**, **2026-31** and **2026-33**, all financial audits
  dated November 2026 and served as plain PDFs from `sos.oregon.gov/audits/Documents/`. One
  numbering gap is new: **2026-32** is not present in the Audit Search list (four gaps now; the
  earlier three and all six anomalies are unchanged). No existing source was removed or changed
  and every recorded `sha256` baseline was carried across; the four new sources start unseeded.
  This clears the weekly `manifest-complete` job, which has failed on every scheduled run since
  2026-10-26.

### Source-Updated
- 2026-11-18 — `_meta/source-manifest.yml` regenerated with `src/enumerate_audits.py`: one report
  added, **2026-28** (Enterprise Information Systems, "EIS Should Strengthen IT Governance and
  Risk Oversight", Department of Administrative Services, information technology audit, October
  2026), not yet ingested. The manifest now declares 250 sources against 249 ingested reports.
  Nothing was removed or renamed; the three numbering gaps and six anomalies are unchanged.
  This clears the weekly `manifest-complete` job, red since 2026-10-26. `STATUS.md` regenerated
  to match.

### Added
- 2026-09-29 — seven reports ingested verbatim, bringing the corpus level with its manifest
  (249 of 249): **2026-21** and **2026-22** (SAIF Corporation), **2026-23**, **2026-24** and
  **2026-25** (State Treasury investment pools: Short Term Fund, Local Government
  Intermediate Fund, Intermediate Term Pool), **2026-26** (Oregon Health Authority,
  Medicaid duplicate IDs) and **2026-27** (Department of Education, high school success
  oversight). Full text verified against snapshots; each linked to the agency registry.

### Fixed
- 2026-09-28 — `src/enumerate_audits.py` now writes the manifest #53 wrote by hand, so the
  documented refresh no longer reverts it (#59). Every ORMS link (`Recordhtml`, `Record`,
  `RecordViewer.aspx`) is fetched as the same record's `DocumentStream.ashx`, `format: pdf`;
  the list's own link is kept as `source_url`, which is what `ingest_audits.py` now writes
  into a document; recorded `sha256` baselines are carried across a re-run by `url`, never
  computed. The regenerated manifest matches #53's on every field of all 244 sources, and
  its `source_url` matches the citation in all 242 ingested reports. The weekly
  `manifest-complete` job had been red since 2026-09-03.

### Source-Updated
- 2026-09-28 — five reports added to `_meta/source-manifest.yml`, not yet ingested:
  2026-23, 2026-24 and 2026-25 (Treasury investment pools: Short Term Fund, Local
  Government Intermediate Fund, Intermediate Term Pool), 2026-26 (Medicaid duplicate IDs),
  2026-27 (high school success oversight). 2026-21 and 2026-22 were already listed and are
  also still to ingest.

### Fixed
- 2026-09-10 — `link_agency_registry.py --stamp` (and `ingest_audits.py`'s equivalent
  for newly ingested reports) wrote `agency_registry_slug`/`agency_registry_corpus`
  onto a document but dropped the crosswalk's `basis` — so a document joined by
  mechanical name match (`exact`) was indistinguishable in frontmatter from one joined
  on a human-asserted `alias` or `successor`, though the crosswalk itself carries and
  requires that distinction. Now stamps `agency_registry_basis` alongside the slug,
  plus `agency_registry_reviewed_by`/`agency_registry_reviewed_on` where the crosswalk
  entry has them (6 of 37 entries are non-`exact`; one of those six carries no reviewer
  and gets no fabricated one). `--check` now fails a document whose stamped basis (or
  review metadata) has drifted from the crosswalk, exactly as it already did for the
  slug. All 223 mapped documents re-stamped; 0 changed on a second run (issue #23).

- 2026-08-02 — Self-description caught up with reality: the README still opened
  with "bootstrapped, no documents yet … the corpus is empty" while the corpus
  serves 242 audit reports (2020–present). Rewritten to state the real coverage
  and defer live numbers to the generated STATUS.md. `llms.txt` `## Contents`
  was still the template's empty stub — an advertised agent entry point serving
  an empty index (corpus-template#16); filled with annotated entries for
  `reports/`, the source manifest, the agency crosswalk, and the authority
  graph.
