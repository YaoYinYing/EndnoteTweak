# EndNote Library Rescue Notebook for AI

## Purpose

This notebook documents a safe, repeatable method for repairing a damaged or low-quality EndNote library on macOS when the `.enl` file must be treated as the primary working database.

The target outcome is:

- preserve the original library untouched
- repair a copied `.enl`
- improve metadata quality using DOI-authoritative sources
- rescue non-DOI records only when exact title matching is strong enough
- keep the repaired copy structurally valid for EndNote desktop

## Core Observations

### 1. The `.enl` file is SQLite, but not plain SQLite

The EndNote library file is a SQLite database, but safe writes require EndNote-specific behavior:

- custom collations such as `ENCI_Base` and `ENCIN_Base`
- custom function `EN_MAKE_SORT_KEY`
- triggers that maintain internal helper tables
- trigger-managed sort state in `refs_ord`

Consequence:

- read-only inspection with `sqlite3` is fine
- bulk writes with stock `sqlite3` are unsafe and often fail

### 2. GUI pain can come from internal sort/index damage

In this recovery, the main `refs` table was healthy, but `refs_ord_keys_index` repeatedly drifted into a broken state.

Symptoms:

- EndNote felt much worse than the library size alone would predict
- writes intermittently failed with `database disk image is malformed`
- `quick_check` stayed `ok`, but `integrity_check(refs_ord)` reported missing rows from `refs_ord_keys_index`

Consequence:

- if the database looks “mostly fine” but the GUI is terrible, inspect helper tables and indexes, not only `refs`

### 3. Metadata debt and structural instability can coexist

The bad UX was not only from bad imported fields. There were two simultaneous problems:

- broad metadata damage from web capture imports
- sort-index instability inside the copied `.enl`

Repair must address both.

### 4. EndNote UI can read a stale sidecar cache instead of the repaired `.enl`

A crucial late discovery in this recovery was that EndNote desktop did not always display the live contents of the repaired `.enl`.

The GUI could instead reflect stale metadata from:

- `My Library.Data/sdb/sdb.eni`

Consequence:

- the `.enl` may be correct
- the EndNote UI may still look wrong
- verification must compare `.enl` and `sdb.eni` on the same record ids

## Safe Operating Rules

1. Never begin on the original library.
2. Copy the `.enl` to a workspace first.
3. Keep backups before each major transformation pass.
4. Use single-threaded writes to SQLite.
5. Parallelize only network fetches.
6. Re-audit after each batch.
7. Skip uncertain title matches instead of guessing.

## Working Files Used in This Recovery

- audit script: [scripts/01_audit_endnote.sh](/Users/yyy/Documents/protein_design/EndnoteTweak/scripts/01_audit_endnote.sh)
- DOI sync script: [scripts/02_sync_endnote_doi.py](/Users/yyy/Documents/protein_design/EndnoteTweak/scripts/02_sync_endnote_doi.py)
- non-DOI title rescue: [scripts/03_rescue_non_doi_by_title.py](/Users/yyy/Documents/protein_design/EndnoteTweak/scripts/03_rescue_non_doi_by_title.py)
- shared helpers: [scripts/endnote_rescue/common.py](/Users/yyy/Documents/protein_design/EndnoteTweak/scripts/endnote_rescue/common.py)

## Full Rescue Workflow

### Phase 1. Snapshot and inspect

1. Copy the original `.enl` into a workspace.
2. Confirm the original is closed, or the file will be locked.
3. Inspect schema and counts from the copy.
4. Generate CSV audits.

Useful audit outputs:

- missing-field summary
- malformed year values
- malformed bibliography fields
- DOI-backed broken records
- non-DOI broken records

### Phase 2. Validate structural health

Checks that mattered:

- `pragma quick_check`
- `pragma integrity_check(refs)`
- `pragma integrity_check(refs_ord)`

Interpretation:

- if `quick_check` is `ok` but `refs_ord` integrity fails, the library is not fully healthy even if the core table still reads cleanly

### Phase 3. Register EndNote-specific SQLite behavior

Before any write session, the SQLite client must register:

- `ENCI_Base`
- `ENCIN_Base`
- `EN_MAKE_SORT_KEY`

Without these, writes fail or produce invalid trigger behavior.

### Phase 4. Apply high-confidence local cleanup

Do these before network lookups:

- normalize `Year` from full dates to 4-digit year
- clear polluted `Issue` values like `Volume 46, 2017`
- clear junk `Pages` values like `NA-NA`

These changes are deterministic and low risk.

### Phase 5. DOI-authoritative synchronization

For records with DOI:

- fetch authoritative metadata from Crossref
- fallback and supplement with OpenAlex where useful
- sync these fields when available:
  - `author`
  - `year`
  - `title`
  - `secondary_title` (journal/container)
  - `url`
  - `volume`
  - `number`
  - `pages`

Important implementation rule:

- fetch in parallel
- write in one thread only

### Phase 6. Protect against `refs_ord` index drift

This was the key reliability trick.

Around bulk write sessions:

1. drop `refs_ord_keys_index`
2. apply updates
3. recreate `refs_ord_keys_index`
4. run `integrity_check(refs_ord)`

This prevented the recurring false-“malformed” write failures tied to the sort index.

### Phase 7. Rescue non-DOI records

Only attempt records with meaningful title and author text.

Match policy:

- exact title normalization only
- no fuzzy acceptance if ambiguity remains

Search order used:

1. Crossref exact-title candidate
2. OpenAlex exact-title candidate

If exact normalized title match fails:

- skip the record
- log as unresolved

### Phase 8. Re-audit and stop cleanly

After major batches:

- regenerate whole-library audit
- preserve logs of applied changes
- quantify remaining unresolved records

### Phase 9. Refresh the EndNote UI cache if the desktop still looks stale

When a repaired `.enl` and the EndNote GUI disagree, inspect:

- `My Library.Data/sdb/sdb.eni`

In this recovery, `sdb.eni` still contained stale journal and page values even though the main `.enl` was already corrected.

Safe repair sequence:

1. close EndNote
2. back up `sdb.eni`
3. replace `sdb.eni` with a copy of the repaired `.enl`
4. reopen the library in EndNote
5. verify the exact record ids that were previously wrong

## What Parallelized Well

Safe to parallelize:

- DOI metadata fetches
- exact-title search requests

Unsafe to parallelize:

- SQLite writes to the `.enl`
- trigger-driven index rebuild steps

Best pattern:

- prefetch metadata with a bounded thread pool
- keep a local cache keyed by DOI or title
- apply updates sequentially

## Matching Policy That Worked

### DOI-backed records

Trust DOI metadata strongly, but not blindly.

Examples of acceptable overwrites:

- journal abbreviation to full journal title
- PubMed URL to DOI URL
- partial pages to full page range
- malformed year to issued year
- incomplete author initials to full standardized initials

### Non-DOI records

Use a much stricter threshold.

Accept only if:

- normalized title matches exactly

Reject if:

- result is only semantically similar
- title is partial or generic
- item is a likely wrong genre
- authors do not roughly align

## Failure Modes and Fixes

### `database is locked`

Meaning:

- EndNote is still open on the library

Fix:

- close EndNote
- work on the copied `.enl`

### `no such collation sequence: ENCIN_Base`

Meaning:

- stock SQLite client lacks EndNote collations

Fix:

- register collations in the write client

### `no such function: EN_MAKE_SORT_KEY`

Meaning:

- trigger dependency missing

Fix:

- register `EN_MAKE_SORT_KEY` before writes

### `database disk image is malformed` during writes

Meaning in this recovery:

- not the core DB
- usually the `refs_ord_keys_index` path

Fix:

- inspect `integrity_check(refs_ord)`
- rebuild `refs_ord_keys_index`

### EndNote UI still shows old values after successful repair

Meaning:

- the GUI is likely reading stale metadata from `My Library.Data/sdb/sdb.eni`

Fix:

- close EndNote
- compare the same record ids in `.enl` and `sdb.eni`
- refresh `sdb.eni` from the repaired `.enl`

### HTTP/2 framing or SSL timeout issues during metadata fetch

Fixes that helped:

- force `curl --http1.1`
- retries
- capped connect timeout
- random jitter between requests
- smaller batches

## Secret Sauce

### Secret Sauce 1. The real instability was not just metadata

The biggest hidden issue was EndNote’s internal sort cache index, not just missing citation fields.

That explains why the desktop experience could feel disproportionately bad.

### Secret Sauce 2. Parallel fetch, single-writer commit

This delivered speed without corrupting the working copy.

### Secret Sauce 3. Drop/rebuild `refs_ord_keys_index` around bulk updates

This was the decisive trick that made large-scale scripted repair reliable.

### Secret Sauce 4. Exact-title rescue only for non-DOI records

This avoided poisoning the library with confident-sounding but wrong matches.

### Secret Sauce 5. Verify the cache layer, not just the main library

If the GUI disagrees with the database, inspect the sidecar cache before doubting the repair.

In this case, the stale `sdb.eni` file was the reason the UI still showed values like `Nature Catalysis 2018 1:11` even though the main `.enl` had already been fixed.

## Recommended Operator Checklist

1. Copy `.enl`
2. Back up the copy
3. Audit
4. Verify `refs_ord`
5. Register EndNote collations/functions
6. Normalize local junk
7. DOI sync in batches
8. Rebuild `refs_ord_keys_index`
9. Title-rescue non-DOI exact matches only
10. Re-audit
11. Stop with logs and unresolved list

## Deliverables to Preserve

- repaired `.enl` copy
- backup copies before major passes
- audit CSVs
- applied change logs
- unresolved non-DOI list
