# AGENTS.md — Oregon Audits — Secretary of State Audits Division

Corpus of the OregonAI civic corpus platform. Archetype: document.
Read `_meta/corpus.yml` for configuration; the platform rules live in
OregonAI/corpus-toolkit `docs/`.

## Purpose
Non-authoritative, AI-friendly mirror of the performance, financial, IT and hotline
audits published by the Oregon Secretary of State Audits Division — the constitutional
auditor of Oregon state government — together with their findings, recommendations, and
the audited agency's response.

Never a source of truth. Every answer must cite and link the authoritative source.

This is the only corpus on the platform that reports on whether the rest of it worked: a
bill authorizes, a statute directs, a rule implements, a policy operationalizes, dollars
are spent — an audit says whether that produced the intended result.

## A FINDING IS NOT A FACT

The single rule that matters most here, and the reason this corpus needs care that a
statute corpus does not.

An audit finding is a **finding** — one auditor's conclusion, about one agency, during one
audited period, on the evidence available then. It is not a fact about the world, and the
distinction is legally meaningful. Three consequences, each enforced rather than trusted:

1. **The audited period is mandatory, not decorative.** Every document carries
   `audited_period_start`, `audited_period_end` and `audited_period_text`. A 2019 finding
   about an agency's controls says nothing about that agency today, and an agent that
   cannot see the period will state it as current. Note that this is NOT the report date:
   a report published in 2021 routinely examines fiscal 2019.
2. **Where the agency disputed a finding, the dispute is part of the record.** Agency
   responses are usually appended to the report PDF rather than published separately.
   They are extracted into their own `## Agency response` section. Dropping one does not
   make the corpus incomplete — it makes it *wrong*, because silence reads as agreement.
3. **Never summarize a finding into a conclusion the report did not state.** `## At a
   glance` carries metadata and text **quoted** from the report. Nothing else. If the
   report hedged, the corpus hedges.

**All three are enforced by `src/check_guardrails.py`, on every PR** — they are not
honour-system rules. Specifically:

| rule | what fails the build |
|---|---|
| period visible | `audited_period_start`/`_end`/`_text` missing, or the text empty |
| response honest | the field contradicts the body in either direction, or is not one of the three states |
| no invented prose | a non-quoted sentence in `## At a glance`, or a `>` quotation absent from the snapshot |
| response is the agency's | in `## Agency response`: the highlights sheet's call to action, an Audits Division page footer, the auditor's own text (finding-structure labels such as `Criteria:`, the prior-year schedule's headings, `We recommend` outside a letter), a quoted line absent from the snapshot, or a non-quoted line that is not one of the generator's marked lines |

Two things worth knowing about how that check is written. Values **may be null** — the keys
must be present, because an agent that cannot distinguish "not stated" from "nobody
recorded it" will read a finding as current, and a guessed date is the harm the field
exists to prevent. And `>` is reserved for **text quoted from the report**: our own
disclaimer is italic rather than a blockquote, because rendering it the same way made it
read as the auditor's words — the check caught exactly that on its first run.

## Scope

**In:** state audits and reviews published by the Audits Division, report date 2019-01-01
onward, matching `oregon-budget`'s FY2019–FY2025 window so the two join.

**Out:** municipal and local-government filings
(`sos.oregon.gov/audits/Pages/muniaudits.aspx`). Different publisher relationship, and
they would dwarf the state-audit set. `jurisdiction` in `_meta/corpus.yml` is kept a real
field rather than a hardcoded constant, so adding county or city audits later is a data
change and not a schema change.

## Two upstream facts that will bite you

1. **Report URLs move.** Reports before 2020 are no longer served at
   `sos.oregon.gov/audits/Documents/<number>.pdf` — `2019-01` and `2019-14` both 404
   today, while `2026-20` resolves fine from the same path. Search engines still index the
   dead URLs, so a link that appears in a search result is not evidence the file is there.
   Pre-2020 reports live in the Oregon Records Management Solution instead.
2. **Report numbers are not dense, and the path casing varies.** A missing `2024-07` may
   be unpublished, withdrawn, or hosted elsewhere — every gap gets a recorded reason in
   `_meta/source-manifest.yml`, never a silent skip. Both `/audits/Documents/` and
   `/audits/documents/` appear upstream.

## Hard rules (anti-fabrication)
1. Never write content that does not exist in the pinned source. Source
   unreachable or unparseable → insert
   `<!-- TODO: human verification required -->` and stop. Never
   reconstruct from model knowledge.
2. `## Full text` sections are verbatim only. Curator content is confined
   to `## At a glance`, `## Curator notes`, `## Cross-references`.
3. Third-party copyrighted material: summary + official link only.
4. Never invent or infer a citation. Unresolvable → say so.
5. Live-data answers (api/hybrid) must carry the executed query and
   timestamp.
6. All changes via PR. Do not set `last_verified`/`verified_by` to a real
   value — the human reviewer does that at approval. The schema REQUIRES both
   keys, so ingestion writes them as empty strings: schema-valid, and read
   downstream as "never verified", which is exactly true. Never write a date or
   a handle you did not earn; a fabricated verification stamp is worse than an
   obviously-empty one.
7. Update this knowledge body's CHANGELOG.md in the same PR as content
   changes.

## Found a defect? Fix it. Filing an issue is the exception, and it has a cost.

**The default is to fix it in the change you are already making.** You are in the file with
the context loaded, which is the cheapest this fix will ever be. Filing an issue converts a
ten-minute fix into a future session that has to rebuild everything you currently know.

**Open an issue only when one of these is true:**

1. **It needs a decision you are not allowed to make** — a judgement about what the corpus
   means, a trade-off with a real cost, anything a grilling session would have put to the
   operator. Label it `ready-for-human`.
2. **It is large enough to need its own review** — if fixing it would make this change's diff
   hard for a reviewer to follow, it is separate work.
3. **It is in a file this change does not touch**, and reaching into it would widen the change
   beyond what its own review covers.

**If none of those is true, fix it now.** "I noticed it while doing something else" is not a
reason to defer; it is the reason it is cheap.

### An issue must name its trigger

Every issue states **what would make this matter** — the condition under which it stops being
latent. "Nothing currently escapes this" with no trigger is not a ticket. It is a comment at
the site, where the next person who can act on it will actually be standing.

**A comment in the code beats a ticket in a queue** whenever the person who would fix it is
the next person reading that code. Reserve the queue for work that has to be found by someone
who is *not* already in that file.

### Review findings are not issues

A code-review finding applied in the same change is already tracked by that review. Do not
also file it. An issue opened and closed within the hour adds a row to the backlog and tells
nobody anything.

### At most two issues per task

If you found more than two things worth another person's attention, the finding is that this
module needs work — and that is **one** issue naming the pattern, not five naming instances.
Ranking is the point: the third-most-important thing you noticed is usually a comment.

### Why this replaced "open an issue, period"

Measured in `executive-regulatory-frameworks` on 2026-08-29: **49 issues opened in two days,
20 closed, the backlog 19 → 48.** Of the 20 closures, 8 were review findings filed and fixed
inside the same hour — tracked already, and pure ceremony. Of the 29 left open, 3 needed a
human decision and roughly 12 were things the agent could have fixed while it was already in
the file.

The old rule's justification was that "nobody greps closed PRs six months later." True — and
nobody greps a 48-issue backlog either. A backlog nobody works is not a record; it is where a
defect goes to be forgotten with a clear conscience, and it buries the few issues that
genuinely need a person.

These all count as a defect, not just crashes:

- a check that passes without checking anything
- a documented command, flag, or path that does not exist or does not work
- a claim in a README, docstring, or catalog note that is no longer true
- data known to be wrong, stale, or incomplete
- a guard that cannot fire, or fires on the wrong condition
- something you worked around instead of fixing

**File it in the repo that owns the fix, which may not be the repo you are in.** A parser
defect here, a registry gap in a sibling corpus, and a validator gap in `corpus-toolkit`
are three different issues in three different repos. Say plainly in each which repo the
work belongs to.

An issue must answer four things, because an issue that only says "X is broken" costs the
next person the whole investigation again:

1. **What is wrong** — the specific behaviour, not a category
2. **How it was found** — the command, the data, the failing case
3. **What it breaks** — who or what gets a wrong answer, and how silently
4. **What would fix it**, or what still needs measuring before anyone can know

Prefer counts and reproductions over adjectives. "126 appropriations unjoined, of which 59
are an extraction gap and 41 are correct" is actionable; "agency matching needs work" is
not, and will be re-derived by someone else.

If you genuinely cannot open one — no network, no permission — say so explicitly in your
final message to the user and hand them the text to file. Silently dropping it is the one
outcome that is never acceptable.

## Workflow
Discovery → human-approved source manifest → ingestion → human-reviewed
PR. See toolkit `docs/replication-guide.md`.

## Generated files — never hand-edit

| file | generated by | gate |
|---|---|---|
| `_meta/graph.json` | `src/build_graph.py` | `generated` job, every PR |
| `STATUS.md` | `corpus-generate-status` | `generated` job, every PR (plus a weekly repair in the `drift` job) |
| `reports/*.md` | `src/ingest_audits.py` (`--from-snapshots` re-renders offline) | `generated` job, every PR (`--from-snapshots --check`) |
| `_meta/source-manifest.yml` | `src/enumerate_audits.py` | `manifest-complete` job, **weekly, not per-PR** |

`reports/*.md` currency check (`--from-snapshots --check`) compares every report with what the
generator renders from its committed snapshot, and fails a `reports/<id>.md` that no manifest
entry owns. **It does not cover** a hand edit of a `retrieved:` line (carried over from the
committed file; nothing is fetched offline to compare it with), nor whether a snapshot still
matches the live PDF (the weekly drift job's work).

`source-manifest.yml` is checked weekly rather than on every PR, and that is deliberate. The
other two derive from **repo content** — deterministic, offline, and a PR is exactly what
invalidates them. The manifest derives from **upstream**: the Audits Division publishes on its
own schedule, so it goes stale for reasons no PR caused and no PR can fix. Gating merges on it
would fail unrelated PRs whenever an audit was published, and put a network call on the critical
path of every merge. Both train an operator to ignore a red check.

Regenerate at the source and commit the result.

`_meta/corpus-index.json` is generated too but is **not committed**: `publish-index.yml`
builds it at deploy time. A committed copy can silently fall behind its own corpus, and
the damage lands in a SIBLING repo whose citation resolution reads it. Publish it; do
not commit it.

**Every generated file you commit needs a step in the `generated` job.** One without a
step is exactly the failure that job exists to prevent, and it is silent by construction
— the toolkit only READS these artifacts, so nothing anywhere notices when one goes
stale. A corpus that ships `joins:` owes itself the same treatment: the toolkit resolves
each `joins[].document_id`, but only this corpus can check that a `{dataset, key}` pair
selects any rows at all.

## OCR — the default stack is tesseract + PaddleOCR

When a source PDF has no text layer (`0 chars extracted`), this is the stack. Do not
hand-roll a renderer, and do not substitute a hosted or generative model.

**Primary: `ocrmypdf` (tesseract).** Writes a text layer into a COPY beside the
original — never over it, so `source_sha256` keeps hashing the bytes upstream served.

```
ocrmypdf -l eng --optimize 0 --output-type pdf --rotate-pages --deskew in.pdf out.pdf
```

**Cross-check: PaddleOCR (PP-OCRv6).** Reads the ORIGINAL scan, so the two engines
share nothing but the pixels — corroborating against the other engine's output is an
echo, not evidence. Measured word-sequence agreement across the six oregon-kpm scans:
**0.82–0.93**, every one clearing the 0.80 bar.

**Tiebreaker: docTR (DBNet + CRNN).** Not the default — it agrees with tesseract less
than Paddle does on every document (0.75–0.86), so it would lower every score. Reach
for it when the primary pair disagrees, and when orientation is in doubt: it straightens
pages itself and was the only engine that read a 180°-rotated scan correctly with no
document-specific retry.

**Every engine needs its orientation handling verified separately**, or the
corroboration check quietly becomes an orientation check. Measured: with Paddle's
`use_doc_orientation_classify=False`, a rotated scan scored **0.050** against tesseract;
with it on, **0.929**. Same page, same engines. Tesseract needs
`--rotate-pages-threshold 0` on that document — at default OSD confidence it leaves page
1 upside down and emits `:Peusiiqnd` for `Published:`, thousands of characters of
confident garbage that passes every length check.

**`pdftotext -layout` (poppler) is for a different fault** — a text layer that extracts
letter-spaced (`A c t u a l 9 3 %`) or in column rather than reading order. That is not
a scan; OCR is the wrong tool, and re-extracting with another engine recovers the real
spacing instead of guessing it back.

### Promotion into `## Full text`

Governed by the **two-engine rule** in `oregon-policy-repo/AGENTS.md`. A single
engine's output is never promotable. Reference implementations:
`oregon-policy-repo/src/ocr_fallback_eo.py` and `oregon-kpm/src/ocr_corroborate.py`.

Two traps worth inheriting, both found by measurement:

* **Never build the dictionary from a corpus that already contains OCR output.** The
  errors enter the vocabulary that judges them — `pernitted` becomes a recognised word —
  and every OCR'd document scores 100% dictionary-recognizable however badly it was
  read. A gate that cannot fail is worse than no gate, because it looks like evidence.
  Exclude `text_source: ocr` documents when building the vocabulary.
* **Score the figures separately from the words.** The reference metric counts
  `[a-z]{2,}` and so excludes every digit. On the oregon-kpm scans, word agreement ran
  88–98% while agreement on the FIGURES ran **69–85%** — digits are exactly where two
  engines diverge, and the headline number hides it. In any corpus whose payload is
  numbers, report both; a low figure score means human review, not rejection.

**OCR text is a machine reading of an image, not the source's own text.** Agreement is
evidence the words are on the page. It is NOT evidence they were read correctly, and two
engines can misread the same smudged digit identically. Record the engines, both
agreement rates and the dictionary ratio in `conversion_notes`, end with
`NOT human-verified`, and warn the reader in the document body.

## Agent skills

### Issue tracker

GitHub Issues on `OregonAI/oregon-audits`, via the `gh` CLI. See
`docs/agents/issue-tracker.md`.

### Triage labels

The five canonical roles, each label string equal to its name. See
`docs/agents/triage-labels.md`.

### Domain docs

Single-context — `CONTEXT.md` and `docs/adr/` at the repo root. See
`docs/agents/domain.md`.
