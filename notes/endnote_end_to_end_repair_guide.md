# End-to-End EndNote Repair Guide

## Scope

This guide is the operational playbook for repairing a damaged or low-quality EndNote library on macOS.

It covers the full lifecycle:

- diagnosing bad EndNote desktop behavior
- auditing a copied `.enl`
- repairing DOI-backed metadata in batches
- rescuing non-DOI records conservatively
- validating structural health
- refreshing stale EndNote UI cache data
- safely replacing the original library while preserving attachments

This guide is intentionally biased toward safety and repeatability, not maximum automation at any cost.

## When to Use This Guide

Use this method when one or more of these are true:

- EndNote desktop feels much worse than the library size would suggest
- imported records have missing or polluted `Year`, `Volume`, `Issue`, `Pages`, journal, or author fields
- Word is not the primary problem and the library itself needs repair
- EndNote still shows old metadata after the `.enl` has been repaired
- the user wants a recoverable working copy before touching the original library

## Core Model

Treat an EndNote library as a pair:

- `My Library.enl`
- `My Library.Data/`

Important distinction:

- `.enl` is the primary bibliographic database
- `.Data/` contains attachments and sidecar state, including `sdb/sdb.eni`

For repair work, the `.enl` is the main database to audit and update.
For replacement and full recovery, the `.Data/` folder matters too.

## What Makes EndNote Repair Tricky

### The `.enl` file is SQLite, but not plain SQLite

Safe write behavior depends on EndNote-specific internals:

- custom collations such as `ENCI_Base` and `ENCIN_Base`
- custom SQLite function `EN_MAKE_SORT_KEY`
- triggers that maintain helper sort state

Consequence:

- read-only inspection with stock `sqlite3` is fine
- direct bulk writes with plain `sqlite3` are unsafe

### The GUI can be wrong even when the `.enl` is right

EndNote desktop may continue reading stale metadata from:

- `My Library.Data/sdb/sdb.eni`

That means:

- the repaired `.enl` may already be correct
- the EndNote UI may still look unchanged

Always verify the same record in both places when GUI behavior does not match expectations.

### Bad metadata and structural instability can coexist

A library may have two different problems at once:

- low-quality imported metadata
- unhealthy internal helper indexes such as `refs_ord_keys_index`

Do not assume the desktop lag is only because fields are messy.

## Safety Rules

1. Never begin on the original library.
2. Close EndNote before database work.
3. Work on a copied `.enl` first.
4. Keep SQLite writes single-threaded.
5. Parallelize metadata fetches only.
6. Re-audit after each major repair pass.
7. Skip uncertain non-DOI matches instead of guessing.
8. Treat the `.enl` and `.Data/` folder as a pair when replacing a production library.

## Recommended End-to-End Workflow

### Phase 1. Stabilize the task

Collect these facts first:

- exact path to the original `.enl`
- whether EndNote is open
- whether the original must remain untouched
- whether `.Data/` attachments matter
- whether Word should be ignored

In most repair cases, Word should be ignored initially and the library should be treated as the primary problem.

### Phase 2. Make a working copy

Create a copied `.enl` in a dedicated workspace.

Do not overwrite the original first.

If the goal is metadata repair only, the copied `.enl` is enough to start.
If the goal is eventual full library replacement, keep track of the original `.Data/` folder as well.

### Phase 3. Audit the copied library

Run:

```bash
zsh scripts/01_audit_endnote.sh "My EndNote Library copy.enl" audit_run
```

Inspect:

- missing-field summary
- malformed year list
- malformed bibliography-field list
- DOI-backed broken records
- non-DOI leftovers

This stage answers:

- how much of the problem is metadata debt
- how many records are likely recoverable automatically
- whether obvious local normalization is worthwhile before network fetches

### Phase 4. Check structural health

The important checks are:

- `pragma quick_check`
- `pragma integrity_check(refs)`
- `pragma integrity_check(refs_ord)`

Interpretation:

- if `quick_check` is OK but `refs_ord` integrity is bad, the core database may still be readable while EndNote desktop remains unstable

This is a key reason not to stop at “SQLite opens fine”.

### Phase 5. Apply high-confidence local cleanup

Fix deterministic junk before using external metadata:

- normalize `Year` values like `2024-03-15` to `2024`
- clear polluted `Issue` values like `Volume 46, 2017`
- clear obviously junk `Pages` values such as `NA-NA`

These are low-risk repairs and reduce noise in later reconciliation.

### Phase 6. Repair DOI-backed records in batches

Run:

```bash
ENDNOTE_FIX_MODE=full_doi \
ENDNOTE_FIX_MIN_ID=1 \
ENDNOTE_FIX_LIMIT=150 \
ENDNOTE_FIX_FETCH_WORKERS=4 \
ENDNOTE_FIX_JITTER_MIN=0.3 \
ENDNOTE_FIX_JITTER_MAX=1.1 \
ENDNOTE_REBUILD_REFS_ORD_INDEX=1 \
python3 scripts/02_sync_endnote_doi.py "My EndNote Library copy.enl" audit_batch
```

What this stage should update when authoritative data exists:

- authors
- year
- title
- journal or container title
- DOI URL
- volume
- issue
- pages

Implementation rule that matters:

- fetch in parallel
- write sequentially

Why:

- network fetches benefit from bounded concurrency
- SQLite writes and EndNote trigger behavior do not

### Phase 7. Protect against helper-index drift

If bulk writes produce errors such as:

- `database disk image is malformed`

but the main database still looks mostly healthy, suspect `refs_ord_keys_index`.

The practical protection is:

1. drop `refs_ord_keys_index`
2. apply updates
3. recreate `refs_ord_keys_index`
4. re-run `integrity_check(refs_ord)`

This was a major reliability improvement in the real repair case behind this repository.

### Phase 8. Rescue non-DOI records conservatively

Run only after DOI-backed recovery is largely complete:

```bash
python3 scripts/03_rescue_non_doi_by_title.py \
  "My EndNote Library copy.enl" \
  "audit_final_fullsync/fix_harder_without_doi.csv" \
  audit_non_doi_rescue
```

Match policy:

- accept exact normalized title matches only
- reject ambiguous, partial, or only semantically similar results

This is the right place to be conservative.
Wrong overwrites are worse than unresolved leftovers.

### Phase 9. Re-audit the repaired copy

After each major repair stage, re-run the audit.

You want:

- updated missing-field counts
- applied-change logs
- unresolved-record lists

This creates an evidence trail and makes manual follow-up much easier.

### Phase 10. Refresh stale EndNote UI cache if needed

If EndNote still shows old metadata after the `.enl` is repaired, compare a specific record in:

- repaired `.enl`
- `My Library.Data/sdb/sdb.eni`

If they disagree, refresh the sidecar cache while EndNote is closed:

```bash
zsh scripts/04_refresh_endnote_ui_cache.sh \
  "My EndNote Library copy.enl" \
  "My EndNote Library copy.Data"
```

This is the fix when the GUI appears unchanged even though direct inspection of the `.enl` says otherwise.

### Phase 11. Replace the original library safely

If the repaired copy is good enough to become the production library, replace carefully.

Two common cases exist.

#### Case A. Repaired `.enl`, original `.Data/` kept for attachments

Use this when you only copied and repaired the database and want to preserve the original attachment store.

Safe sequence:

1. close EndNote
2. rename the original `.enl`
3. rename the original `.Data/`
4. copy the repaired `.enl` into the original location with the original base name
5. copy back the original `.Data/`
6. refresh `My Library.Data/sdb/sdb.eni` from the repaired `.enl`

This is often the right recovery path when the working repair copy never contained the authoritative attachments.

#### Case B. Repaired `.enl` and repaired `.Data/` replace together

Use this only if the working copy’s `.Data/` folder is intentionally part of the repaired production state.

Then replace the original pair as a matched pair:

- `My Library.enl`
- `My Library.Data/`

### Phase 12. Validate in EndNote desktop

After reopening the library, check:

- a few known repaired record ids
- a few PDFs or attachments
- search behavior
- group visibility

When possible, verify one previously wrong GUI case against the repaired database on the same record id.

## Script Order

Use the scripts in this order:

1. [scripts/01_audit_endnote.sh](/Users/yyy/Documents/protein_design/EndnoteTweak/scripts/01_audit_endnote.sh)
2. [scripts/02_sync_endnote_doi.py](/Users/yyy/Documents/protein_design/EndnoteTweak/scripts/02_sync_endnote_doi.py)
3. [scripts/03_rescue_non_doi_by_title.py](/Users/yyy/Documents/protein_design/EndnoteTweak/scripts/03_rescue_non_doi_by_title.py)
4. [scripts/04_refresh_endnote_ui_cache.sh](/Users/yyy/Documents/protein_design/EndnoteTweak/scripts/04_refresh_endnote_ui_cache.sh)
5. [scripts/05_make_test_fixture.py](/Users/yyy/Documents/protein_design/EndnoteTweak/scripts/05_make_test_fixture.py)

Shared logic lives in:

- [scripts/endnote_rescue/common.py](/Users/yyy/Documents/protein_design/EndnoteTweak/scripts/endnote_rescue/common.py)

## Verification Strategy

Good verification is layered.

### Database-level checks

- `quick_check`
- `integrity_check(refs_ord)`
- record-level spot checks in the `.enl`

### Cache/UI checks

- compare the same record in `.enl` and `sdb.eni`
- reopen EndNote and inspect the previously wrong record

### User-facing checks

- a few repaired records display correctly
- attachments still open
- bibliography-critical fields are sane

## Troubleshooting

### `database is locked`

Meaning:

- EndNote is still open

Action:

- close EndNote and rerun

### `no such collation sequence` or `no such function`

Meaning:

- the SQLite client is missing EndNote-specific behavior

Action:

- use the repair scripts in this repository, not plain write commands through stock `sqlite3`

### `database disk image is malformed` during writes

Meaning:

- the core database may not be fully broken
- helper sort/index state may be broken instead

Action:

- inspect and rebuild `refs_ord_keys_index`
- verify `integrity_check(refs_ord)`

### EndNote desktop still shows old journal, volume, issue, or pages

Meaning:

- stale `sdb.eni`

Action:

- compare `.enl` and `sdb.eni` on the same record id
- refresh `sdb.eni` while EndNote is closed

### Many `Issue` or `Pages` fields remain blank after repair

Meaning:

- some items legitimately lack those fields
- some modern articles use article numbers
- some records are preprints or non-journal items

Action:

- do not assume every blank is wrong

### Attachment links fail after replacing the library

Meaning:

- the wrong `.Data/` folder was paired with the repaired `.enl`

Action:

- restore the original `.Data/` folder
- refresh `sdb.eni`
- reopen and test again

## Operational Heuristics

### DOI-first wins

DOI-backed repair gives the highest return for the lowest risk.

### Exact-title rescue only

For non-DOI records, disciplined skipping is better than creative guessing.

### Parallelize fetches, not writes

This is the stable performance pattern.

### GUI truth is not database truth

If the UI looks unchanged, verify the cache layer before concluding the repair failed.

## Researcher-to-AI Handoff Checklist

When asking an AI to run this workflow, provide:

- exact `.enl` path
- whether EndNote is open
- whether the original must remain untouched
- whether attachments matter
- whether Word should be ignored
- whether DOI-first repair is the priority

Good request shape:

```text
The library is at /path/to/My EndNote Library.enl.
Work on a copied .enl in the current workspace and leave the original untouched.
EndNote is closed.
Focus on the library, not Word.
Repair DOI-backed metadata first, then exact-title rescue only for non-DOI leftovers.
```

## Recommended Reading

- AI-focused background:
  - [endnote_library_rescue_for_ai.md](/Users/yyy/Documents/protein_design/EndnoteTweak/notes/endnote_library_rescue_for_ai.md)
- Researcher collaboration notes:
  - [endnote_library_rescue_for_researchers.md](/Users/yyy/Documents/protein_design/EndnoteTweak/notes/endnote_library_rescue_for_researchers.md)
- Troubleshooting catalog:
  - [endnote_rescue_troubleshooting.md](/Users/yyy/Documents/protein_design/EndnoteTweak/notes/endnote_rescue_troubleshooting.md)
- Heuristics and key lessons:
  - [endnote_rescue_secret_sauce.md](/Users/yyy/Documents/protein_design/EndnoteTweak/notes/endnote_rescue_secret_sauce.md)
