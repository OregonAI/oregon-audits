# Changelog — Oregon Audits — Secretary of State Audits Division

Keep a Changelog format; ISO dates. Change types: Added, Source-Updated,
Superseded, Repealed, Removed, Verified, Fixed, Security.
Repo-curation dates only — official effective dates live in frontmatter.

## [Unreleased]

### Fixed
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
