# Changelog — Oregon Audits — Secretary of State Audits Division

Keep a Changelog format; ISO dates. Change types: Added, Source-Updated,
Superseded, Repealed, Removed, Verified, Fixed, Security.
Repo-curation dates only — official effective dates live in frontmatter.

## [Unreleased]

### Added
- 2026-12-13 — The `Dockerfile` builds the semantic (vector) index in the image build (#85, corpus-toolkit#256).
  Stage 1 fetches the pinned static CPU model (`corpus-fetch-semantic-model`, checked against
  `_meta/semantic-model.manifest.json`) and builds the index (`corpus-build-semantic-index`); the serving image
  copies only `/embeddings` and sets `CORPUS_EMBEDDINGS_DIR`/`CORPUS_SEMANTIC_DIR`, so it holds the index for
  exactly its own content and no model, and the build fails if the index and the corpus disagree on document count.
  `_meta/corpus.yml` names `semantic_backend` (`model2vec`), `semantic_model` (`minishlab/potion-retrieval-32M`)
  and `semantic_model_revision` (a commit). Stage 1's toolkit install is derived from `requirements.txt`, still the
  only pin site. Queries need `CORPUS_SEMANTIC_ENCODER_URL` at run time (the index is no longer built on a GPU host
  and mounted). `tests/test_image.py` pins all of it. Search quality has not been measured against the old index:
  this corpus has no retrieval eval yet (#85 step 1).

### Fixed
- 2026-12-23 — `src/enumerate_audits.py` no longer reads two things on `recent.aspx` as report numbers.
  **The page's own clock**: `"serverTime":"2026-12-23T..."` was read as report 2026-12, which passed because that report
  exists. From 1 January it would have been read as 2027-01, and every run would have stopped with "Enumeration is
  incomplete" until that report came out. **The years of an audit plan**: plans up to 2025 were titled "2025-26 Audit
  Plan" and came out in February, months before the report with that number. On archived copies of the page from 2023, 2024 and
  2025 this stops the run. The 2026 plan is written "2026-2027", which was never read as a number, so this half covers a
  return to the old form. A number that looks like two consecutive years still counts where the page labels a report with
  it; every other number counts wherever it stands, as before.
- 2026-12-03 — Agency-response follow-ups to #70/#71 (issues #72, #73, #74 and the #71 re-review),
  with the review's findings applied. **Counts by `agency_response` now: `present_in_text` 65,
  `present_not_extracted` 8, `none_indicated` 181** (was 56 / 9 / 189). 34 reports changed against
  `main`; for each, only the response section, the `agency_response` field, the At a glance
  response lines (`- Agency response:` and the new `- Prior year responses:`), the new curator
  notes and (19 reports) the stale slug line differ, checked by script; the other 220 are
  byte-identical.
  - **2025-17** quoted 29 lines of the auditor's second finding (page footer `Page 20 Report
    2025-17` included) as DEQ's response and omitted DEQ's second response; both responses are now
    quoted, each ending where DEQ's words end, and labelled `*[response block 1 of 2; ...]*`
    (generator text, no invented finding id) so they do not read as one block cut at a page break.
    **2023-10** no longer ends on ODVA's annual-report cover line.
  - **Inline per-finding responses (#72)**: eight reports give the response under each finding and
    have no letter. Measured: **288 blocks** -- **2020-14** 24 (`MANAGEMENT RESPONSE:`), **2021-13**
    40, **2022-18** 37, **2023-21** 67, **2024-14** 45, **2025-10** 43, **2026-10** 31, **2023-33** 1
    (`View of Responsible Officials:`). Each is quoted verbatim in report order under the finding
    heading as printed; the At a glance line says "given per finding". Where a block crosses a
    page break, a marked, non-quoted line (`*[page break in the report; the page header and footer
    are omitted here and are in the Full text]*`) shows the cut (107 cuts, measured, in 7 reports);
    the quoted runs stay verbatim. **2021-09** is a letter ("this response letter")
    quoted whole, not nine loose blocks.
  - **2020-14 fix (blocker found in review)**: the Audits Division's heading "Prior Year Federal
    Award Findings and Questioned Costs" and its introduction were quoted as the Oregon Liquor
    Control Commission's response, because `PRIOR_YEAR_HEAD` never matched that heading. It now
    does (checked against the real headings in all seven single audits), and the introduction line
    ends a block on its own.
  - **Prior-year status responses are no longer quoted (supervisor ruling, for the owner to
    reverse)**: `## Agency response` quotes only responses to THIS report's findings. The prior-year
    schedule's status responses (2020-14's 30 `Agency response:` blocks, which the first version
    quoted, and the "The agency response is as follows:" blocks of the other six single audits,
    which it did not) stay in the Full text, and each report's At a glance gets a line counting
    them: **2020-14 30, 2021-13 25, 2022-18 32, 2023-21 25, 2024-14 52, 2025-10 45, 2026-10 35**
    (244 in all). The earlier 318-block count was 288 plus those 30.
  - **2026-12** is now `present_not_extracted`: its schedule says "Agency Response: See page 5 of
    this schedule." twice (a rule, `SCHEDULE_POINTER`), and the text layer does not give that page
    cleanly. It was `none_indicated`, which said no response existed. The seven other
    `present_not_extracted` reports keep their state; their At a glance label now says what is
    inferred ("the text layer holds no text for it (probably an appended scanned letter)").
  - **Curator notes (#73)**, written by the generator and worded as inferences from the text layer:
    **2026-11** (the text layer holds no text for the letter's first page; the section starts after
    the page-2 header, keeping two verbatim lines that were dropped), **2020-46** (the page markers
    stop at "Page 5 of 6") and **2022-34** (the letter's excerpts "are provided in italics", and its
    own sentence "The following is from the executive summary of the actuarial review ..." is now
    quoted: part of the section is that review's text). The first-page note depends on the
    salutation being absent, not on how the letter was found: the lead-in `Dear` search is
    restored, and a lead-in letter whose first page is present gets no note.
  - **Guardrail (`src/check_guardrails.py`)** now fails a `## Agency response` section that holds
    the highlights sheet's call to action, an Audits Division page footer, **the auditor's own text**
    (the finding-structure labels `Criteria:` `Condition:` `Cause:` `Effect:` `Recommendation:`
    `Questioned Costs:` `Prior Year Finding:` `Federal Awarding Agency:` `Status:`; the
    prior-year schedule's headings and introduction; the division's running header; `Section II -`
    headings; `We recommend` outside a letter), a quoted line absent from the snapshot, or a
    non-quoted line that is not one of the generator's marked lines. Measured over the 20,012 quoted
    lines of the 65 sections: 0 hits for every pattern; one `We recommend` (2022-34, a letter that
    reproduces the actuarial review) is exempt because the section holds a salutation. Narrowed so
    an agency's own "QR code" sentence or lone "Oregon Secretary of State <Month> <Year>" line does
    not trip it. Both simulations now fail: blocks run into the auditor's findings in 2022-18, and
    main's 2025-17 section with its footer lines removed. 254/254 clean.
  - **Stale slugs (#74)**: `link_agency_registry.py --check` fails when a document whose
    `audited_agency` is recorded as absent carries an `agency_registry_*` key; the 19 stale
    `agency_registry_slug` lines are removed by re-rendering.
  - `ingest_audits.py --from-snapshots --check` and a `generated`-job step: all 254 reports must be
    byte-identical to what the generator renders from the committed snapshots, and a
    `reports/<id>.md` that no manifest entry owns fails. It cannot see a hand edit of `retrieved:`
    (documented in AGENTS.md and the docstring).
  - Tests: one synthetic fixture for each rule the review found untested (back-matter stop,
    next-label stop, trailing furniture, lone furniture line, letter skip, heading floor and
    three-line window, two-line `NOT_A_RESPONSE`, heading-block footer stop, the "never guessed"
    rule, `last < total`); the bare `QR code` alternative of `NOT_A_RESPONSE` is removed (the sheet's
    QR line already says "full audit report").
  - Dead code deleted (salutation fallback, sentence walk); false comments in `src/ingest_audits.py`
    corrected (55 of 254 reports have a letter in the text layer: 49 by opener, 4 by recipient
    block, 2021-09 by name, 2026-11 by lead-in; 36 close with the "Secretary of State / Audits
    Director" pair). Eight reports are `present_not_extracted` on the text alone (2020-05, 2020-11,
    2020-17, 2020-25, 2021-14, 2021-21, 2022-21, plus 2026-12's pointer); none was checked against
    its PDF.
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
